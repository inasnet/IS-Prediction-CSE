"""Validation chronologique des algorithmes du panel entreprise.

Ce contrôle complète la comparaison LOOCV sans la remplacer. Pour chaque
année de test, le modèle est entraîné uniquement sur les années antérieures.
Les résultats sont écrits dans un nouveau classeur afin de préserver tous les
livrables historiques du projet.
"""

from __future__ import annotations

from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet, Lasso, Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import RobustScaler
from sklearn.exceptions import ConvergenceWarning


PANEL = Path("data/output/panel_national_enrichi_v1.csv")
OUTPUT = Path("data/output/validation_chronologique_algorithmes_panel_v1.xlsx")
BASE_COLS = ["chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
GRILLE_ALPHA = [0.01, 0.1, 1, 3, 10, 30, 100, 300]
MIN_ANNEES_TRAIN = 4
SEED = 42


def signe_log(x: pd.Series) -> pd.Series:
    """Transformation stable pour les variables financières éventuellement négatives."""
    return np.sign(x) * np.log1p(np.abs(x))


def construire_paires(panel: pd.DataFrame, cible: str) -> pd.DataFrame:
    """Construit les couples consécutifs (t, t+1) sans imputation."""
    lignes: list[dict] = []
    for societe, groupe in panel.groupby("societe"):
        groupe = groupe.sort_values("annee").set_index("annee")
        for annee in groupe.index:
            if annee + 1 not in groupe.index:
                continue
            ligne = {
                "societe": societe,
                "annee_t": int(annee),
                "annee_cible": int(annee + 1),
                "impot_t": groupe.at[annee, cible],
                "impot_t_plus_1": groupe.at[annee + 1, cible],
            }
            for colonne in BASE_COLS:
                ligne[colonne] = groupe.at[annee, colonne]
            lignes.append(ligne)
    paires = pd.DataFrame(lignes)
    requis = ["impot_t", "impot_t_plus_1", *BASE_COLS]
    return paires.dropna(subset=requis).reset_index(drop=True)


def construire_features(paires: pd.DataFrame) -> pd.DataFrame:
    """Reproduit les variables de la comparaison LOOCV existante."""
    x = pd.DataFrame(index=paires.index)
    x["log_impot_t"] = signe_log(paires["impot_t"])
    for colonne in BASE_COLS:
        x[f"log_{colonne}"] = signe_log(paires[colonne])
    ca = paires["chiffre_affaires"].abs().clip(lower=1)
    x["impot_sur_ca"] = paires["impot_t"] / ca
    x["cp_sur_ca"] = paires["capitaux_propres"] / ca
    x["immo_sur_ca"] = paires["immobilisations_corporelles"] / ca
    return x


def modeles_regularises() -> dict:
    return {
        "Ridge": lambda alpha: Ridge(alpha=alpha),
        "Lasso": lambda alpha: Lasso(alpha=alpha, max_iter=20000),
        "ElasticNet": lambda alpha: ElasticNet(alpha=alpha, l1_ratio=0.5, max_iter=20000),
    }


def modeles_non_lineaires() -> dict:
    return {
        "RandomForest": lambda: RandomForestRegressor(
            n_estimators=200, max_depth=3, min_samples_leaf=8, random_state=SEED
        ),
        "GradientBoosting": lambda: GradientBoostingRegressor(
            n_estimators=50, max_depth=2, learning_rate=0.05,
            min_samples_leaf=8, random_state=SEED
        ),
        "MLP": lambda: MLPRegressor(
            hidden_layer_sizes=(8,), alpha=1.0, max_iter=3000,
            # Les premières fenêtres chronologiques sont trop petites pour
            # réserver un jeu de validation interne à early_stopping.
            early_stopping=False, random_state=SEED
        ),
    }


def choisir_alpha_temporel(
    x: pd.DataFrame, y: pd.Series, annees: pd.Series, fabrique
) -> float:
    """Choisit alpha avec des plis internes qui respectent eux aussi le temps."""
    annees_uniques = sorted(annees.unique())
    validations = annees_uniques[2:]
    scores = {alpha: [] for alpha in GRILLE_ALPHA}
    plis_valides = 0
    for annee_validation in validations:
        masque_train = annees < annee_validation
        masque_val = annees == annee_validation
        if masque_train.sum() < 10 or masque_val.sum() == 0:
            continue
        scaler = RobustScaler().fit(x.loc[masque_train])
        x_train = scaler.transform(x.loc[masque_train])
        x_val = scaler.transform(x.loc[masque_val])
        plis_valides += 1
        for alpha in GRILLE_ALPHA:
            modele = fabrique(alpha)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", ConvergenceWarning)
                    modele.fit(x_train, y.loc[masque_train])
            except ConvergenceWarning:
                # Un alpha qui ne converge pas n'est pas admissible dans ce
                # pli et ne pourra pas être sélectionné pour la fenêtre.
                continue
            prediction = modele.predict(x_val)
            scores[alpha].append(np.mean(np.abs(prediction - y.loc[masque_val].to_numpy())))
    scores_valides = {
        a: np.mean(v) for a, v in scores.items()
        if plis_valides > 0 and len(v) == plis_valides
    }
    return min(scores_valides, key=scores_valides.get) if scores_valides else 30.0


def predire_chronologiquement(paires: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """Produit une prédiction hors échantillon par année, sans année future."""
    x = construire_features(paires)
    y = np.log1p(paires["impot_t_plus_1"].clip(lower=0)) - np.log1p(
        paires["impot_t"].clip(lower=0)
    )
    lignes: list[dict] = []
    annees_test = sorted(paires["annee_t"].unique())
    regularises = modeles_regularises()
    non_lineaires = modeles_non_lineaires()

    for annee_test in annees_test:
        masque_train = paires["annee_t"] < annee_test
        masque_test = paires["annee_t"] == annee_test
        if paires.loc[masque_train, "annee_t"].nunique() < MIN_ANNEES_TRAIN:
            continue
        scaler = RobustScaler().fit(x.loc[masque_train])
        x_train = scaler.transform(x.loc[masque_train])
        x_test = scaler.transform(x.loc[masque_test])
        y_train = y.loc[masque_train]
        predictions: dict[str, np.ndarray] = {}

        for nom, fabrique in regularises.items():
            alpha = choisir_alpha_temporel(
                x.loc[masque_train].reset_index(drop=True), y_train.reset_index(drop=True),
                paires.loc[masque_train, "annee_t"].reset_index(drop=True), fabrique
            )
            modele = fabrique(alpha)
            modele.fit(x_train, y_train)
            predictions[nom] = modele.predict(x_test)

        for nom, fabrique in non_lineaires.items():
            modele = fabrique()
            modele.fit(x_train, y_train)
            predictions[nom] = modele.predict(x_test)

        test = paires.loc[masque_test].reset_index(drop=True)
        for i, observation in test.iterrows():
            courant = float(observation["impot_t"])
            observe = float(observation["impot_t_plus_1"])
            base = {
                "scenario": scenario,
                "societe": observation["societe"],
                "annee_t": int(observation["annee_t"]),
                "annee_cible": int(observation["annee_cible"]),
                "observe_mad": observe,
                "prediction_naive_mad": courant,
                "erreur_naive_mad": abs(observe - courant),
            }
            for nom, valeurs in predictions.items():
                croissance = float(np.clip(valeurs[i], -5.0, 5.0))
                predit = max(0.0, np.expm1(np.log1p(max(courant, 0.0)) + croissance))
                base[f"prediction_{nom}_mad"] = predit
                base[f"erreur_{nom}_mad"] = abs(observe - predit)
            lignes.append(base)
    return pd.DataFrame(lignes)


def resumer(detail: pd.DataFrame) -> pd.DataFrame:
    """Résume les erreurs absolues globalement et par scénario."""
    lignes = []
    for scenario, groupe in detail.groupby("scenario"):
        mae_naif = groupe["erreur_naive_mad"].mean()
        for colonne in [c for c in groupe if c.startswith("erreur_") and c != "erreur_naive_mad"]:
            nom = colonne.removeprefix("erreur_").removesuffix("_mad")
            mae = groupe[colonne].mean()
            lignes.append({
                "scenario": scenario,
                "algorithme": nom,
                "observations": len(groupe),
                "annees_test": groupe["annee_cible"].nunique(),
                "premiere_annee_test": groupe["annee_cible"].min(),
                "derniere_annee_test": groupe["annee_cible"].max(),
                "MAE_naif_mad": mae_naif,
                "MAE_modele_mad": mae,
                "gain_vs_naif_pct": 100 * (mae_naif - mae) / mae_naif,
                "annees_sans_fuite_future": True,
            })
    return pd.DataFrame(lignes).sort_values(["scenario", "gain_vs_naif_pct"], ascending=[True, False])


def resumer_par_annee(detail: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    for (scenario, annee), groupe in detail.groupby(["scenario", "annee_cible"]):
        mae_naif = groupe["erreur_naive_mad"].mean()
        for colonne in [c for c in groupe if c.startswith("erreur_") and c != "erreur_naive_mad"]:
            nom = colonne.removeprefix("erreur_").removesuffix("_mad")
            mae = groupe[colonne].mean()
            lignes.append({
                "scenario": scenario, "annee_cible": annee, "algorithme": nom,
                "observations": len(groupe), "MAE_naif_mad": mae_naif,
                "MAE_modele_mad": mae,
                "gain_vs_naif_pct": 100 * (mae_naif - mae) / mae_naif,
            })
    return pd.DataFrame(lignes)


def main() -> None:
    panel = pd.read_csv(PANEL)
    panel["cible_etendue"] = panel["is_mad"].fillna(panel["charge_impot_totale"])
    scenarios = {
        "strict_is_valide": construire_paires(panel, "is_mad"),
        "sensibilite_cible_etendue": construire_paires(panel, "cible_etendue"),
    }
    details = [predire_chronologiquement(paires, nom) for nom, paires in scenarios.items()]
    detail = pd.concat(details, ignore_index=True)
    resume = resumer(detail)
    annuel = resumer_par_annee(detail)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Synthese", index=False)
        annuel.to_excel(writer, sheet_name="Resultats par annee", index=False)
        detail.to_excel(writer, sheet_name="Predictions detaillees", index=False)
    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
