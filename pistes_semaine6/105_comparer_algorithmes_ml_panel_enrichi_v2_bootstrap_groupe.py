"""Reprend la comparaison d'algorithmes (105_v1, archivee) avec un bootstrap
groupe par entreprise, en plus du bootstrap individuel deja calcule.

Memes predictions LOOCV que la v1 (rien ne change dans la modelisation) --
seule la methode de calcul de l'intervalle change, pour repondre a la
critique methodologique : le bootstrap individuel suppose l'independance
entre observations, ce qui ignore la dependance intra-entreprise (plusieurs
annees de la meme societe). Le bootstrap groupe rééchantillonne des
entreprises entieres.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet, Lasso, Ridge
from sklearn.model_selection import KFold
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import RobustScaler

PANEL = Path("data/output/panel_national_enrichi_v1.csv")
OUTPUT = Path("data/output/comparaison_algorithmes_ml_v2_bootstrap_groupe.xlsx")

BASE_COLS = ["chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
GRILLE_ALPHA = [0.01, 0.1, 1, 3, 10, 30, 100, 300]
SEED = 42


def construire_paires(df: pd.DataFrame, colonne_cible: str) -> pd.DataFrame:
    lignes = []
    for soc, g in df.groupby("societe"):
        g = g.sort_values("annee").set_index("annee")
        for an in g.index:
            if (an + 1) not in g.index:
                continue
            ligne = {"societe": soc, "annee_t": int(an)}
            ligne["impot_t"] = g.at[an, colonne_cible]
            for c in BASE_COLS:
                ligne[c] = g.at[an, c]
            ligne["impot_t_plus_1"] = g.at[an + 1, colonne_cible]
            lignes.append(ligne)
    paires = pd.DataFrame(lignes)
    return paires.dropna(subset=["impot_t", "impot_t_plus_1"] + BASE_COLS).reset_index(drop=True)


def signe_log(x: pd.Series) -> pd.Series:
    return np.sign(x) * np.log1p(np.abs(x))


def construire_features(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    x["log_impot_t"] = signe_log(df["impot_t"])
    for c in BASE_COLS:
        x[f"log_{c}"] = signe_log(df[c])
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["impot_sur_ca"] = df["impot_t"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    return x


def alpha_par_cv_imbriquee(x_train: np.ndarray, y_train: np.ndarray, fabrique_modele, grille) -> float:
    n = len(y_train)
    n_folds = min(5, n)
    if n_folds < 2:
        return grille[len(grille) // 2]
    kf = KFold(n_splits=n_folds, shuffle=True, random_state=SEED)
    scores = {a: [] for a in grille}
    for tr_idx, va_idx in kf.split(x_train):
        for a in grille:
            modele = fabrique_modele(a)
            modele.fit(x_train[tr_idx], y_train[tr_idx])
            pred = modele.predict(x_train[va_idx])
            scores[a].append(np.mean(np.abs(pred - y_train[va_idx])))
    moyennes = {a: np.mean(v) for a, v in scores.items()}
    return min(moyennes, key=moyennes.get)


def modeles_regularises() -> dict:
    return {
        "Ridge": lambda a: Ridge(alpha=a),
        "Lasso": lambda a: Lasso(alpha=a, max_iter=20000),
        "ElasticNet": lambda a: ElasticNet(alpha=a, l1_ratio=0.5, max_iter=20000),
    }


def modeles_non_lineaires() -> dict:
    return {
        "RandomForest": lambda: RandomForestRegressor(
            n_estimators=200, max_depth=3, min_samples_leaf=8, random_state=SEED
        ),
        "GradientBoosting": lambda: GradientBoostingRegressor(
            n_estimators=50, max_depth=2, learning_rate=0.05, min_samples_leaf=8, random_state=SEED
        ),
        "MLP": lambda: MLPRegressor(
            hidden_layer_sizes=(8,), alpha=1.0, max_iter=3000, early_stopping=True,
            random_state=SEED,
        ),
    }


def loocv_tous_modeles(paires: pd.DataFrame) -> pd.DataFrame:
    x_all = construire_features(paires).to_numpy()
    y_all = (np.log1p(paires["impot_t_plus_1"].clip(lower=0)) - np.log1p(paires["impot_t"].clip(lower=0))).to_numpy()
    n = len(paires)

    regularises = modeles_regularises()
    non_lineaires = modeles_non_lineaires()
    noms = list(regularises) + list(non_lineaires)
    erreurs = {nom: np.empty(n) for nom in noms}
    erreurs["naif"] = np.empty(n)

    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        scaler = RobustScaler().fit(x_all[mask])
        x_train, x_test = scaler.transform(x_all[mask]), scaler.transform(x_all[[i]])
        y_train = y_all[mask]

        courant = paires["impot_t"].iloc[i]
        observe = paires["impot_t_plus_1"].iloc[i]
        erreurs["naif"][i] = abs(observe - courant)

        borne_log = 5.0

        for nom, fabrique in regularises.items():
            a = alpha_par_cv_imbriquee(x_train, y_train, fabrique, GRILLE_ALPHA)
            modele = fabrique(a)
            modele.fit(x_train, y_train)
            pred_log = float(np.clip(modele.predict(x_test)[0], -borne_log, borne_log))
            predit = max(0.0, np.expm1(np.log1p(max(courant, 0)) + pred_log))
            erreurs[nom][i] = abs(observe - predit)

        for nom, fabrique in non_lineaires.items():
            modele = fabrique()
            modele.fit(x_train, y_train)
            pred_log = float(np.clip(modele.predict(x_test)[0], -borne_log, borne_log))
            predit = max(0.0, np.expm1(np.log1p(max(courant, 0)) + pred_log))
            erreurs[nom][i] = abs(observe - predit)

    df = pd.DataFrame(erreurs)
    df.insert(0, "societe", paires["societe"].to_numpy())
    return df


def bootstrap_ci_individuel(diff: np.ndarray, reps: int = 5000, seed: int = SEED) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def bootstrap_ci_groupe(erreurs: pd.DataFrame, colonne_modele: str, reps: int = 5000, seed: int = SEED) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    societes = erreurs["societe"].unique()
    diff_totale = (erreurs["naif"] - erreurs[colonne_modele]).to_numpy()
    moyenne_observee = float(diff_totale.mean())

    par_societe = {s: erreurs.loc[erreurs["societe"].eq(s)] for s in societes}
    means = []
    for _ in range(reps):
        tirage = rng.choice(societes, size=len(societes), replace=True)
        lignes = pd.concat([par_societe[s] for s in tirage], ignore_index=True)
        diff = (lignes["naif"] - lignes[colonne_modele]).to_numpy()
        means.append(diff.mean())
    means = np.array(means)
    return moyenne_observee, float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def resumer(erreurs: pd.DataFrame, echantillon: str) -> pd.DataFrame:
    mae_naif = erreurs["naif"].mean()
    rows = []
    for nom in erreurs.columns:
        if nom in ("naif", "societe"):
            continue
        mae = erreurs[nom].mean()
        diff = erreurs["naif"].to_numpy() - erreurs[nom].to_numpy()
        _, lo_i, hi_i = bootstrap_ci_individuel(diff)
        _, lo_g, hi_g = bootstrap_ci_groupe(erreurs, nom)
        rows.append({
            "echantillon": echantillon, "algorithme": nom,
            "observations": len(erreurs),
            "MAE_naif": round(mae_naif, 2), "MAE_modele": round(mae, 2),
            "gain_vs_naif_pct": round(100 * (mae_naif - mae) / mae_naif, 1),
            "IC95_individuel": f"[{lo_i:.2f} ; {hi_i:.2f}]",
            "IC95_individuel_exclut_zero": bool(lo_i > 0 or hi_i < 0),
            "IC95_groupe_entreprise": f"[{lo_g:.2f} ; {hi_g:.2f}]",
            "IC95_groupe_exclut_zero": bool(lo_g > 0 or hi_g < 0),
        })
    return pd.DataFrame(rows).sort_values("gain_vs_naif_pct", ascending=False)


def main() -> None:
    panel = pd.read_csv(PANEL)
    panel["impot_coalesce"] = panel["is_mad"].fillna(panel["charge_impot_totale"])

    paires_principal = construire_paires(panel, "impot_coalesce")
    paires_verif = construire_paires(panel, "is_mad")

    print(f"Echantillon principal (is_mad + charge_impot_totale) : {len(paires_principal)} paires, {paires_principal['societe'].nunique()} societes")
    print(f"Echantillon verification (is_mad strict) : {len(paires_verif)} paires, {paires_verif['societe'].nunique()} societes")

    erreurs_principal = loocv_tous_modeles(paires_principal)
    erreurs_verif = loocv_tous_modeles(paires_verif)

    resume_principal = resumer(erreurs_principal, f"principal_{len(paires_principal)}")
    resume_verif = resumer(erreurs_verif, f"verification_{len(paires_verif)}")
    resume = pd.concat([resume_principal, resume_verif], ignore_index=True)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Comparaison", index=False)

    pd.set_option("display.width", 200)
    print("\n=== Resultats (avec bootstrap individuel et groupe) ===")
    print(resume.to_string(index=False))
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
