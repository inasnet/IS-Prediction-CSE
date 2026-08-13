"""Robustesse du test sectoriel (75), même protocole bootstrap que 48/67/73.

Aucune nouvelle spécification testée -- bootstrap sur la différence d'erreur
(naïf - modèle) des prédictions LOOCV déjà produites par 75, plus une
sensibilité au retrait des deux plus grandes sociétés (LABEL VIE, TOTAL
MAROC), qui dominent l'échelle du secteur et pourraient à elles seules
expliquer le résultat.
"""

from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
BOOTSTRAP_REPETITIONS = 5000

PREDICTIONS = Path("data/output/resultats_secteur_distributeurs_transfert_v1.xlsx")
OUTPUT = Path("data/output/robustesse_secteur_distributeurs_transfert_v1.xlsx")


def bootstrap_ci(diff: np.ndarray) -> tuple[float, float, float]:
    means = np.empty(BOOTSTRAP_REPETITIONS)
    n = len(diff)
    for i in range(BOOTSTRAP_REPETITIONS):
        sample = RNG.choice(diff, size=n, replace=True)
        means[i] = sample.mean()
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def summarize(predictions: pd.DataFrame, label: str) -> pd.DataFrame:
    diff = (predictions["erreur_naif_mad"] - predictions["erreur_modele_mad"]).to_numpy()
    mean_diff, ci_low, ci_high = bootstrap_ci(diff)
    return pd.DataFrame(
        {
            "specification": [label],
            "observations": [len(predictions)],
            "MAE_modele_MAD": [predictions["erreur_modele_mad"].mean()],
            "MAE_naif_MAD": [predictions["erreur_naif_mad"].mean()],
            "difference_moyenne_MAD": [mean_diff],
            "IC95_bas_MAD": [ci_low],
            "IC95_haut_MAD": [ci_high],
            "IC95_exclut_zero": [bool(ci_low > 0 or ci_high < 0)],
        }
    )


def main() -> None:
    predictions = pd.read_excel(PREDICTIONS, sheet_name="Predictions LOOCV")

    complet = summarize(predictions, f"Complet ({len(predictions)} lignes)")

    sans_grandes = predictions[~predictions["societe"].isin(["LABEL VIE", "TOTAL MAROC"])]
    sans_grandes_row = summarize(sans_grandes, "Sans LABEL VIE / TOTAL MAROC")

    specifications = pd.concat([complet, sans_grandes_row], ignore_index=True)

    conclusion = (
        "L'intervalle bootstrap inclut zéro : aucune différence stable démontrée."
        if not specifications.loc[0, "IC95_exclut_zero"]
        else "L'intervalle bootstrap exclut zéro."
    )

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Spécification testée", "Observations (LOOCV)",
                "Différence moyenne (naïf - modèle), MAD",
                "IC95 bootstrap (indicatif)",
                "Conclusion", "Mise en garde",
            ],
            "valeur": [
                "Ridge growth, secteur Distributeurs + signal_transfert_pct (panel large, non ré-entraîné)",
                len(predictions),
                round(complet.loc[0, "difference_moyenne_MAD"], 0),
                f"[{complet.loc[0,'IC95_bas_MAD']:.0f} ; {complet.loc[0,'IC95_haut_MAD']:.0f}] MAD",
                conclusion,
                "15 observations, secteur unique ; le résultat sans LABEL VIE/TOTAL MAROC teste si "
                "deux grandes sociétés dominent la conclusion.",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        specifications.to_excel(writer, sheet_name="Specifications testees", index=False)
        predictions.to_excel(writer, sheet_name="Predictions", index=False)

    print(summary.to_string(index=False))
    print("\n", specifications.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
