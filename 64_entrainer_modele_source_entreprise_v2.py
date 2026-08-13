"""Modèle source (Transfer Learning), version 2 : domaine source enrichi.

Différence avec 64_entrainer_modele_source_entreprise_v1.py : le domaine
source utilise l'échantillon "étendu" (99 obs, 35 sociétés) au lieu du
"structurel" (122 obs, 41 sociétés), avec deux variables supplémentaires :
résultat avant impôt et résultat net. Ce choix n'est PAS une recherche de la
meilleure combinaison de variables parmi plusieurs essayées -- l'échantillon
étendu et ses deux variables existent déjà dans le projet depuis
18_modeles_prediction.py, comme deuxième scénario de modélisation entreprise
pré-existant. On réutilise donc une spécification déjà définie ailleurs dans
le projet, décidée avant de voir le moindre résultat de ce script.

Les deux versions (v1, structurel ; v2, étendu) sont conservées et rapportées
ensemble, pas comparées pour n'en retenir qu'une -- exactement le même
principe que la comparaison classement fair_comparison de 18_modeles_prediction.py.

Même discipline anti-fuite que v1 : Ridge, alpha fixé a priori, fenêtre
expansive stricte (walk-forward), aucune comparaison de modèles ni de
grille d'hyperparamètres.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

SOURCE = Path("data/output/echantillon_t_plus_1_etendu_v27.csv")
OUTPUT = Path("data/output/signal_transfert_entreprise_v2.xlsx")

FEATURES = [
    "is_mad",
    "chiffre_affaires",
    "capitaux_propres",
    "immobilisations_corporelles",
    "resultat_avant_impot",
    "resultat_net",
]
TARGET = "is_cible_t_plus_1"
RIDGE_ALPHA = 1.0  # fixé a priori, identique à v1 et à la famille de modèle nationale.
MIN_TRAIN_OBS = 20  # identique à v1.


def source_pipeline() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputation", SimpleImputer(strategy="median")),
            ("scaling", RobustScaler()),
            ("model", Ridge(alpha=RIDGE_ALPHA)),
        ]
    )


def main() -> None:
    data = pd.read_csv(SOURCE, encoding="utf-8-sig")
    data = data.dropna(subset=[TARGET]).copy()

    target_years = sorted(data["annee_cible"].unique())
    rows = []

    for year in target_years:
        train = data.loc[data["annee_cible"] < year]
        predict = data.loc[data["annee_cible"].eq(year)]

        if len(train) < MIN_TRAIN_OBS or predict.empty:
            rows.append(
                {
                    "annee_cible": year,
                    "n_train": len(train),
                    "n_entreprises_predites": len(predict),
                    "statut": "signal non produit (historique insuffisant)",
                    "somme_is_reel_annee_precedente_mad": np.nan,
                    "somme_is_predit_mad": np.nan,
                    "signal_transfert_pct": np.nan,
                }
            )
            continue

        model = source_pipeline()
        model.fit(train[FEATURES], train[TARGET])
        predicted = np.maximum(model.predict(predict[FEATURES]), 0.0)

        somme_reel_precedente = predict["is_mad"].sum()
        somme_predite = float(predicted.sum())
        signal_pct = (
            100 * (somme_predite - somme_reel_precedente) / somme_reel_precedente
            if somme_reel_precedente > 0
            else np.nan
        )

        rows.append(
            {
                "annee_cible": year,
                "n_train": len(train),
                "n_entreprises_predites": len(predict),
                "statut": "ok",
                "somme_is_reel_annee_precedente_mad": somme_reel_precedente,
                "somme_is_predit_mad": somme_predite,
                "signal_transfert_pct": signal_pct,
            }
        )

    signal = pd.DataFrame(rows)

    methodologie = pd.DataFrame(
        {
            "element": [
                "Domaine source", "Domaine cible", "Spécification",
                "Différence avec v1", "Validation anti-fuite",
            ],
            "description": [
                f"Échantillon étendu entreprise ({data['societe'].nunique()} sociétés, "
                f"{len(data)} observations, {int(data['annee'].min())}-{int(data['annee'].max())})",
                "Modèle national IS global (7 sociétés du panel fixe, 9 observations)",
                f"Ridge, alpha={RIDGE_ALPHA} fixé a priori, variables : {', '.join(FEATURES)}",
                "Ajoute résultat avant impôt et résultat net -- scénario 'étendu' déjà "
                "défini dans 18_modeles_prediction.py, pas une nouvelle recherche de variables",
                "Fenêtre expansive stricte, identique à v1",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        methodologie.to_excel(writer, sheet_name="Methodologie", index=False)
        signal.to_excel(writer, sheet_name="Signal transfert", index=False)

    print(methodologie.to_string(index=False))
    print("\nSignal transfert par année :")
    print(signal.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
