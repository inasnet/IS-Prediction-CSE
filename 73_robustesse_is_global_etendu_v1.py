"""Robustesse du modèle national étendu (72), même protocole que 48_v2.

Aucune nouvelle spécification testée : bootstrap sur la différence d'erreur
(naïf - modèle) des prédictions LOOCV déjà produites par 72, plus la
sensibilité au retrait 2020-2021.
"""

from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
BOOTSTRAP_REPETITIONS = 5000

PREDICTIONS = Path("data/output/resultats_is_global_etendu_v1.xlsx")
OUTPUT = Path("data/output/robustesse_is_global_etendu_v1.xlsx")


def bootstrap_ci(diff: np.ndarray) -> tuple[float, float, float]:
    means = np.empty(BOOTSTRAP_REPETITIONS)
    n = len(diff)
    for i in range(BOOTSTRAP_REPETITIONS):
        sample = RNG.choice(diff, size=n, replace=True)
        means[i] = sample.mean()
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def main() -> None:
    predictions = pd.read_excel(PREDICTIONS, sheet_name="Predictions LOOCV")
    predictions["diff_mad"] = predictions["erreur_naif_mad"] - predictions["erreur_modele_mad"]

    mean_diff, ci_low, ci_high = bootstrap_ci(predictions["diff_mad"].to_numpy())

    complet = pd.DataFrame(
        {
            "specification": [f"Complet ({len(predictions)} années)"],
            "observations": [len(predictions)],
            "MAE_modele_MMDH": [predictions["erreur_modele_mad"].mean() / 1e9],
            "MAE_naif_MMDH": [predictions["erreur_naif_mad"].mean() / 1e9],
            "difference_moyenne_MMDH": [mean_diff / 1e9],
            "IC95_bas_MMDH": [ci_low / 1e9],
            "IC95_haut_MMDH": [ci_high / 1e9],
            "IC95_exclut_zero": [bool(ci_low > 0 or ci_high < 0)],
        }
    )

    sans_covid = predictions[~predictions["annee_cible"].isin([2020, 2021])]
    if len(sans_covid) >= 3:
        diff_sc = sans_covid["diff_mad"].to_numpy()
        mean_sc, lo_sc, hi_sc = bootstrap_ci(diff_sc)
        sans_covid_row = pd.DataFrame(
            {
                "specification": ["Sans 2020-2021"],
                "observations": [len(sans_covid)],
                "MAE_modele_MMDH": [sans_covid["erreur_modele_mad"].mean() / 1e9],
                "MAE_naif_MMDH": [sans_covid["erreur_naif_mad"].mean() / 1e9],
                "difference_moyenne_MMDH": [mean_sc / 1e9],
                "IC95_bas_MMDH": [lo_sc / 1e9],
                "IC95_haut_MMDH": [hi_sc / 1e9],
                "IC95_exclut_zero": [bool(lo_sc > 0 or hi_sc < 0)],
            }
        )
        specifications = pd.concat([complet, sans_covid_row], ignore_index=True)
    else:
        specifications = complet

    conclusion = (
        "L'intervalle bootstrap inclut zéro : aucune différence stable entre le "
        "modèle et le naïf n'est démontrée."
        if not specifications.loc[0, "IC95_exclut_zero"]
        else "L'intervalle bootstrap exclut zéro sur cette spécification."
    )

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Spécification testée",
                "Observations (LOOCV)",
                "Différence moyenne (naïf - modèle), MMDH",
                "IC95 bootstrap (indicatif, dépendance temporelle non garantie)",
                "Conclusion",
                "Mise en garde",
            ],
            "valeur": [
                "Ridge, croissance IS global + RCAI cotées + CA cotées (panel fixe 3 sociétés, 2006-2025)",
                len(predictions),
                round(mean_diff / 1e9, 3),
                f"[{ci_low/1e9:.3f} ; {ci_high/1e9:.3f}] MMDH",
                conclusion,
                "Panel réduit à 3 sociétés pour couvrir la période longue ; une seule spécification "
                "testée (pas de recherche parmi plusieurs modèles).",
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
