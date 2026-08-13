"""Revalide le nowcast juin->décembre (51_v2) sur la série longue 2006-2025.

Identique dans sa logique à 51_actualiser_prevision_2026_avec_juin_reel_v2.py
(même méthode unique pré-enregistrée : ratio juin/décembre moyenné sur les 3
années précédentes), mais la validation walk-forward porte maintenant sur la
série consolidée (69), remontant à 2006 au lieu de 2017. Ça étend la
validation de 6 années historiques (2020-2025) à autant d'années que la
série longue le permet.

Deux résultats sont rapportés côte à côte, pas pour en choisir un a
posteriori mais pour voir si la conclusion tient quand on inclut les
années moins bien sourcées :
- validation sur les 6 années déjà connues (2020-2025, sources archivées) ;
- validation étendue sur toute la série disponible (inclut des années où la
  valeur de juin ou décembre vient de la collecte manuelle non archivée).
"""

from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path("data/output/is_semestriel_consolide_2006_2025_v1.xlsx")
OUTPUT = Path("data/output/revalidation_nowcast_serie_longue_v1.xlsx")

RATIO_WINDOW = 3  # identique à 51_v2, fixé a priori.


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

    june_all = serie.loc[serie["mois"].eq(6)].set_index("annee")["is_cumule_brut_mdh"]
    december_all = serie.loc[serie["mois"].eq(12)].set_index("annee")["is_cumule_brut_mdh"]

    non_archive = set(
        serie.loc[serie["statut"].eq("collecte_manuelle_non_archivee"), "annee"]
    )

    toutes_annees = sorted(set(june_all.index) & set(december_all.index) - {2026})

    validation_etendue = evaluer(toutes_annees, june_all, december_all)
    validation_etendue["annee_non_archivee"] = validation_etendue["annee"].isin(non_archive)

    annees_archivees_seules = [a for a in toutes_annees if a not in non_archive]
    validation_archivee = evaluer(annees_archivees_seules, june_all, december_all)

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
            resumer(validation_archivee, "Sources archivées uniquement"),
            resumer(validation_etendue, "Série longue (incl. collecte manuelle 2006-2016)"),
        ]
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        validation_etendue.to_excel(writer, sheet_name="Validation serie longue", index=False)
        validation_archivee.to_excel(writer, sheet_name="Validation sources archivees", index=False)

    print(comparaison.to_string(index=False))
    print("\nValidation sur la série longue, détail par année :")
    print(validation_etendue.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
