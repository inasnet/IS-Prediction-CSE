"""Robustesse du modèle IS global corrigé (version 2).

Contrairement à 48_robustesse_is_global_indicateurs_cotes_v1.py, ce script ne
teste PAS de nouvelles spécifications (pas d'ablation de variable one-by-one
suivie d'un nouveau classement) : la spécification est celle, unique et
pré-enregistrée, de 47_modeliser_is_global_indicateurs_cotes_v2.py. L'objectif
ici est de vérifier si le résultat (pas d'avantage démontrable sur le naïf)
est stable, pas de chercher une présentation plus favorable.

Deux contrôles :
1. Intervalle bootstrap sur la différence moyenne d'erreur (naïf - modèle),
   ré-échantillonnage des 7 années avec remise -- indicatif seulement, la
   dépendance temporelle entre années proches n'est pas neutralisée par un
   bootstrap i.i.d. classique, ce qui est signalé explicitement.
2. Sensibilité au retrait du bloc 2020-2021 (choc Covid), sur le même modèle,
   sans réajuster la spécification.
"""

from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
BOOTSTRAP_REPETITIONS = 5000

PREDICTIONS = Path("data/output/resultats_is_global_indicateurs_cotes_v2.xlsx")
OUTPUT = Path("data/output/robustesse_is_global_indicateurs_cotes_v2.xlsx")


def bootstrap_ci(diff: np.ndarray) -> tuple[float, float, float]:
    """Intervalle bootstrap à 95 % sur la différence moyenne (naïf - modèle)."""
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
                "Ridge, croissance IS global + RCAI cotées + CA cotées (panel non financier fixe)",
                len(predictions),
                round(mean_diff / 1e9, 3),
                f"[{ci_low/1e9:.3f} ; {ci_high/1e9:.3f}] MMDH",
                conclusion,
                "Une seule spécification testée (pas de recherche parmi plusieurs modèles) ; "
                "7 observations ; le bootstrap suppose l'indépendance des années, non garantie ici.",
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
