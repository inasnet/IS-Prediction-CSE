"""Robustesse du modèle IS global avec signal de transfert (66).

Même protocole que 48_robustesse_is_global_indicateurs_cotes_v2.py, appliqué
au modèle avec transfert : aucune nouvelle spécification testée, seulement
la stabilité de celle déjà choisie (47_v2 + signal_transfert_pct).
"""

from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
BOOTSTRAP_REPETITIONS = 5000

PREDICTIONS = Path("data/output/resultats_is_global_avec_transfert_v1.xlsx")
OUTPUT = Path("data/output/robustesse_is_global_avec_transfert_v1.xlsx")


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
            "specification": ["Complet (7 années)"],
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
        "modèle avec transfert et le naïf n'est démontrée."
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
                "Comparaison avec 48_v2 (sans transfert)",
                "Mise en garde",
            ],
            "valeur": [
                "Ridge, croissance IS global + RCAI cotées + CA cotées + signal de "
                "transfert entreprise (panel non financier fixe)",
                len(predictions),
                round(mean_diff / 1e9, 3),
                f"[{ci_low/1e9:.3f} ; {ci_high/1e9:.3f}] MMDH",
                conclusion,
                "48_v2 : différence moyenne -4.128 MMDH, IC95 [-11.06 ; 2.91] MMDH "
                "(incluait zéro, désavantage moyen pour le modèle)",
                "Une seule spécification testée ; 7 observations ; le bootstrap "
                "suppose l'indépendance des années, non garantie ici.",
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
