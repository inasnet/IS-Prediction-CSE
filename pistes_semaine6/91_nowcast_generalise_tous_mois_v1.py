"""Généralise le nowcast (validé pour juin) à tous les mois de l'année.

Le nowcast juin->décembre (69/70) est le seul résultat du projet qui bat
nettement la persistance, parce qu'il utilise une information déjà réalisée
plutôt que d'extrapoler depuis l'année précédente. Ce script applique
exactement la même logique -- ratio moyen (mois M / décembre) sur les 3
années précédentes, appliqué à la valeur réelle du mois M de l'année en
cours -- à CHAQUE mois de janvier à novembre, pas seulement juin.

Objectif : montrer comment la précision de la prévision s'améliore à mesure
que l'année avance, avec de l'information réellement disponible à chaque
mois -- un outil de suivi budgétaire continu pour la DEPF, pas un nouveau
modèle concurrent.

Contrainte de données : la série mensuelle n'est disponible que sur 2018-2025
(8 ans, contre 2006-2025 pour la série semestrielle) -- la fenêtre
d'entraînement minimale de 3 ans limite donc l'évaluation à 5 années
(2021-2025), comme pour le test SARIMAX (89). Spécification identique à
celle déjà validée pour juin (RATIO_WINDOW=3), simplement appliquée à
d'autres mois -- aucun paramètre choisi après résultat.
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data/output/is_tgr_flux_mensuels_2018_2025.csv")
OUTPUT = Path("data/output/resultats_nowcast_generalise_tous_mois_v1.xlsx")

RATIO_WINDOW = 3
MOIS_TESTES = list(range(1, 12))  # janvier a novembre ; decembre = cible


def main() -> None:
    df = pd.read_csv(DATA)
    cumule = df.pivot(index="annee", columns="mois", values="is_cumule_brut_mdh")

    annees = sorted(cumule.index)
    rows = []
    for mois in MOIS_TESTES:
        for annee in annees:
            annees_anterieures = [a for a in annees if a < annee]
            if len(annees_anterieures) < RATIO_WINDOW:
                continue
            fenetre = sorted(annees_anterieures)[-RATIO_WINDOW:]
            ratios = cumule.loc[fenetre, mois] / cumule.loc[fenetre, 12]
            ratio_moyen = ratios.mean()

            valeur_mois = cumule.at[annee, mois] if annee in cumule.index and mois in cumule.columns else np.nan
            observe = cumule.at[annee, 12] if annee in cumule.index and 12 in cumule.columns else np.nan
            persistance = cumule.at[annee - 1, 12] if (annee - 1) in cumule.index else np.nan

            if pd.isna(valeur_mois) or pd.isna(observe) or pd.isna(persistance) or ratio_moyen == 0:
                continue

            nowcast = valeur_mois / ratio_moyen
            rows.append(
                {
                    "mois": mois, "annee": annee,
                    "ratio_moyen_mois_decembre": ratio_moyen,
                    "nowcast_mdh": nowcast, "persistance_mdh": persistance, "reel_mdh": observe,
                    "erreur_nowcast_mdh": abs(nowcast - observe),
                    "erreur_persistance_mdh": abs(persistance - observe),
                }
            )

    detail = pd.DataFrame(rows)

    resume = (
        detail.groupby("mois")
        .apply(
            lambda g: pd.Series(
                {
                    "annees_evaluees": len(g),
                    "MAE_nowcast_MMDH": round(g["erreur_nowcast_mdh"].mean() / 1000, 3),
                    "MAE_persistance_MMDH": round(g["erreur_persistance_mdh"].mean() / 1000, 3),
                    "reduction_erreur_pct": round(
                        100 * (g["erreur_persistance_mdh"].mean() - g["erreur_nowcast_mdh"].mean())
                        / g["erreur_persistance_mdh"].mean(), 1,
                    ),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume par mois", index=False)
        detail.to_excel(writer, sheet_name="Detail", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
