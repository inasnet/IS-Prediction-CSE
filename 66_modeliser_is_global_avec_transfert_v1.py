"""Prévoit l'IS global avec le signal de transfert entreprise (65) en plus.

Reproduit exactement le protocole de 47_modeliser_is_global_indicateurs_cotes_v2.py
(spécification unique pré-enregistrée, LOOCV, test des signes + Wilcoxon à
titre indicatif) sur les MÊMES 7 années évaluables (2019-2025), en ajoutant
une seule variable : signal_transfert_pct (64-65). Comparaison directe et
équitable avec 47_v2 -- mêmes années, mêmes folds, seule différence : la
présence du signal transféré depuis le modèle entreprise.

Ceci n'est pas une recherche de spécification : la variable ajoutée a été
décidée avant de lancer ce script (c'est tout l'objet du Transfer Learning
dans ce projet), et aucune alternative n'est comparée ici.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

DATA = Path("data/output/base_modelisation_is_global_avec_transfert_v1.xlsx")
OUTPUT = Path("data/output/resultats_is_global_avec_transfert_v1.xlsx")

# Spécification unique : la spécification de 47_v2 + le signal de transfert.
FEATURES = [
    "croissance_is_global_t_pct",
    "croissance_somme_resultat_avant_impot_pct",
    "croissance_somme_chiffre_affaires_pct",
    "signal_transfert_pct",
]
RIDGE_ALPHA = 1.0  # identique à 47_v2, non ajustée sur les données.


def loocv_predictions(data: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    rows = []
    for holdout_idx in data.index:
        train = data.drop(index=holdout_idx)
        test = data.loc[[holdout_idx]]

        lo, hi = np.quantile(train["delta_cible_mad"], [0.05, 0.95])

        model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
        model.fit(train[features], train["delta_cible_mad"] / 1e9)
        correction = model.predict(test[features])[0] * 1e9
        correction = float(np.clip(correction, lo, hi))

        predicted = max(0.0, test["is_global_t_mad"].iloc[0] + correction)
        naive = test["is_global_t_mad"].iloc[0]
        observed = test["is_global_annuel_mad"].iloc[0]

        rows.append(
            {
                "annee_cible": int(test["annee_cible"].iloc[0]),
                "observe_mad": observed,
                "predit_modele_mad": predicted,
                "predit_naif_mad": naive,
                "erreur_modele_mad": abs(observed - predicted),
                "erreur_naif_mad": abs(observed - naive),
            }
        )
    return pd.DataFrame(rows).sort_values("annee_cible")


def main() -> None:
    data = pd.read_excel(DATA, sheet_name="Base modelisation t+1")
    usable = data.dropna(subset=FEATURES + ["delta_cible_mad", "is_global_t_mad"]).copy()

    predictions = loocv_predictions(usable, FEATURES)
    predictions["gain_annuel_mad"] = predictions["erreur_naif_mad"] - predictions["erreur_modele_mad"]

    mae_modele = predictions["erreur_modele_mad"].mean()
    mae_naif = predictions["erreur_naif_mad"].mean()
    gain_pct = 100 * (mae_naif - mae_modele) / mae_naif

    n_gagnantes = int((predictions["gain_annuel_mad"] > 0).sum())
    n_perdantes = int((predictions["gain_annuel_mad"] < 0).sum())
    sign_test = stats.binomtest(n_gagnantes, n_gagnantes + n_perdantes, p=0.5)
    try:
        wilcoxon_stat, wilcoxon_p = stats.wilcoxon(
            predictions["erreur_modele_mad"], predictions["erreur_naif_mad"]
        )
    except ValueError:
        wilcoxon_stat, wilcoxon_p = np.nan, np.nan

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Observations (LOOCV, une prévision par année)",
                "MAE naïf (MMDH)",
                "MAE modèle avec transfert (MMDH)",
                "Gain vs naïf (%)",
                "Années où le modèle bat le naïf",
                "Test des signes, p-value",
                "Wilcoxon, p-value (indicatif)",
                "Comparaison directe",
                "Mise en garde",
            ],
            "valeur": [
                len(predictions),
                round(mae_naif / 1e9, 3),
                round(mae_modele / 1e9, 3),
                round(gain_pct, 2),
                f"{n_gagnantes} / {len(predictions)}",
                round(sign_test.pvalue, 4),
                round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else "n/a",
                "47_v2 (sans transfert), mêmes 7 années : MAE modèle 12.07 MMDH, "
                "MAE naïf 7.94 MMDH, gain -51.97 %",
                "7 observations ; résultat exploratoire, non conclusif au sens "
                "statistique usuel.",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        predictions.to_excel(writer, sheet_name="Predictions LOOCV", index=False)
        pd.DataFrame({"variable_retenue": FEATURES}).to_excel(
            writer, sheet_name="Specification pre-enregistree", index=False
        )

    print(summary.to_string(index=False))
    print("\nPrédictions LOOCV :")
    print(predictions.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
