"""Revalide le nowcast juin->décembre sur la série longue v2 (bulletins primaires).

Identique à 70_v1 dans sa logique, mais utilise la série consolidée v2
(69_v2), où 2007-2016 sont désormais des valeurs directement extraites des
bulletins TGR primaires fournis par l'utilisatrice, pas de la collecte
manuelle sans archive. Seul 2006 reste au niveau "collecte manuelle".
"""

from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT = Path("data/output/revalidation_nowcast_serie_longue_v2.xlsx")

RATIO_WINDOW = 3


def evaluer(annees_a_valider: list[int], june: pd.Series, december: pd.Series) -> pd.DataFrame:
    rows = []
    for year in annees_a_valider:
        prior_years = [y for y in june.index if y < year and y in december.index]
        if len(prior_years) < RATIO_WINDOW:
            continue
        prior_ratio = pd.Series(
            {y: june[y] / december[y] for y in sorted(prior_years)[-RATIO_WINDOW:]}
        )
        predicted_ratio = prior_ratio.mean()
        nowcast = june[year] / predicted_ratio
        persistence = december[year - 1] if (year - 1) in december.index else np.nan
        rows.append(
            {
                "annee": year,
                "ratio_predit": predicted_ratio,
                "nowcast_mdh": nowcast,
                "persistance_mdh": persistence,
                "reel_mdh": december[year],
                "erreur_nowcast_mdh": abs(nowcast - december[year]),
                "erreur_persistance_mdh": abs(persistence - december[year]) if pd.notna(persistence) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    serie = pd.read_excel(SOURCE, sheet_name="Serie consolidee")
    serie = serie.loc[serie["mois"].isin([6, 12])].copy()

    june_all = serie.loc[serie["mois"].eq(6)].set_index("annee")["is_cumule_mdh"]
    december_all = serie.loc[serie["mois"].eq(12)].set_index("annee")["is_cumule_mdh"]

    non_archive = set(
        serie.loc[serie["niveau_confiance"].eq("4_collecte_manuelle"), "annee"]
    )

    toutes_annees = sorted(set(june_all.index) & set(december_all.index) - {2026})

    validation_complete = evaluer(toutes_annees, june_all, december_all)
    validation_complete["annee_non_archivee"] = validation_complete["annee"].isin(non_archive)

    annees_fiables = [a for a in toutes_annees if a not in non_archive]
    validation_fiable = evaluer(annees_fiables, june_all, december_all)

    def resumer(validation: pd.DataFrame, label: str) -> dict:
        return {
            "specification": label,
            "annees_evaluees": len(validation),
            "MAE_nowcast_MMDH": round(validation["erreur_nowcast_mdh"].mean() / 1000, 3),
            "MAE_persistance_MMDH": round(validation["erreur_persistance_mdh"].mean() / 1000, 3),
            "reduction_erreur_pct": round(
                100
                * (validation["erreur_persistance_mdh"].mean() - validation["erreur_nowcast_mdh"].mean())
                / validation["erreur_persistance_mdh"].mean(),
                1,
            ),
        }

    comparaison = pd.DataFrame(
        [
            resumer(validation_fiable, "Sources fiables uniquement (URL + bulletins PDF fournis)"),
            resumer(validation_complete, "Série complète (incl. 2006 collecte manuelle)"),
        ]
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        validation_complete.to_excel(writer, sheet_name="Validation complete", index=False)
        validation_fiable.to_excel(writer, sheet_name="Validation fiable", index=False)

    print(comparaison.to_string(index=False))
    print("\nDétail par année (série fiable) :")
    print(validation_fiable.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
