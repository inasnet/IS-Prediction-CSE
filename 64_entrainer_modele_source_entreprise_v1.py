"""Modèle source (Transfer Learning) : signal macro dérivé du niveau entreprise.

Principe du transfert : le modèle national (46-50_v2) n'utilise que les
agrégats des 7 sociétés du panel fixe. Ce script entraîne un modèle sur
l'échantillon structurel entreprise complet (122 obs, 41 sociétés,
2006-2025) -- domaine source riche en données -- puis agrège ses
prédictions en un signal annuel, transférable vers le domaine cible
(national, 7-9 observations).

Discipline anti-fuite et anti-data-snooping (héritée de 47_v2/48_v2) :
- Une seule spécification pré-enregistrée : Ridge, alpha fixé a priori,
  aucune comparaison de modèles ni de grille d'hyperparamètres.
- Walk-forward strict : pour prédire l'année cible Y, le modèle n'est
  entraîné que sur les observations dont l'année cible est < Y (fenêtre
  expansive, jamais d'information future).
- Le signal produit ici n'est PAS évalué contre la cible nationale dans ce
  script -- seulement construit. L'évaluation honnête a lieu dans 66, avec
  le protocole LOOCV déjà utilisé pour le modèle national.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

SOURCE = Path("data/output/echantillon_t_plus_1_structurel_v27.csv")
OUTPUT = Path("data/output/signal_transfert_entreprise_v1.xlsx")

FEATURES = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
TARGET = "is_cible_t_plus_1"
RIDGE_ALPHA = 1.0  # fixé a priori, identique à la famille de modèle nationale (47_v2/50_v2).
MIN_TRAIN_OBS = 20  # en dessous, le modèle source n'est pas jugé assez stable pour produire un signal.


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
                "Validation anti-fuite", "Usage prévu du signal",
            ],
            "description": [
                f"Échantillon structurel entreprise ({data['societe'].nunique()} sociétés, "
                f"{len(data)} observations, {int(data['annee'].min())}-{int(data['annee'].max())})",
                "Modèle national IS global (7 sociétés du panel fixe, 9 observations)",
                f"Ridge, alpha={RIDGE_ALPHA} fixé a priori, variables : {', '.join(FEATURES)}",
                "Fenêtre expansive stricte : entraînement uniquement sur les années "
                "cibles antérieures à l'année prédite",
                "Fusionné dans la base nationale (65) comme variable supplémentaire, "
                "évalué honnêtement dans le modèle national (66) -- pas jugé ici",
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
