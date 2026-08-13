"""Construit la base nationale de prévision des recettes globales d'IS (version 2).

Version corrigée après audit de 46_construire_base_is_global_v1.py. Deux
changements par rapport à la v1 :

1. La cible ne vient plus d'un fichier Excel personnel non sourcé
   (C:/Users/HP/Downloads/is .xlsx). Elle vient de
   data/input/is_tgr_mensuel_valide_v1.csv, où chaque valeur est rattachée à
   un bulletin TGR précis (URL archivée, statut de validation, mention des
   révisions). C'est la seule source utilisée dans ce script.
2. Les agrégats des sociétés cotées ne sont plus calculés sur "toutes les
   sociétés disponibles dans le panel à l'année t" (un ensemble qui grossit
   mécaniquement avec le calendrier de collecte du stage, de 27 sociétés en
   2016 à 77 en 2025), mais sur un panel à composition FIXE : les sociétés
   présentes sans interruption sur toute la période 2016-2025. Ça réduit le
   nombre de sociétés (9 au lieu de 27-77), mais élimine le biais qui aurait
   fait paraître les indicateurs plus précis simplement parce que la collecte
   avançait dans le temps.

Conséquence assumée : la base obtenue est plus petite que celle de la v1
(9 années cibles au lieu de 10-11). C'est le prix de la traçabilité et de la
stabilité de composition -- pas une régression à corriger.
"""

from pathlib import Path

import numpy as np
import pandas as pd


TARGET_SOURCE = Path("data/input/is_tgr_mensuel_valide_v1.csv")
PANEL_SOURCE = Path("data/output/panel_historique_final_v27.csv")
OUT_XLSX = Path("data/output/base_modelisation_is_global_v2.xlsx")
OUT_CSV = Path("data/output/base_modelisation_is_global_v2.csv")

# Fenêtre sur laquelle la composition du panel coté est exigée stable.
PANEL_WINDOW = range(2016, 2026)
VARIABLES = ["is_mad", "resultat_avant_impot", "chiffre_affaires"]

# Les banques et sociétés de financement publient une comptabilité différente
# (Produit Net Bancaire au lieu de chiffre d'affaires, dynamique de résultat
# avant impôt sans rapport d'échelle avec une entreprise non financière). Le
# projet les traite déjà séparément ailleurs (script 31, panels sectoriels ;
# script 42, panel non financier) : ce panel fixe suit la même séparation
# plutôt que de mélanger les deux univers dans un seul agrégat.
FINANCIAL_SECTORS = ["Banques", "Sociétés de financement"]


def load_annual_target() -> pd.DataFrame:
    """Cible annuelle = cumul de décembre, seule source : le CSV TGR sourcé."""
    monthly = pd.read_csv(TARGET_SOURCE, encoding="utf-8-sig")
    annual = monthly.loc[monthly["mois"].eq(12), ["annee", "is_cumule_brut_mdh", "source_url", "statut"]].copy()
    annual = annual.rename(columns={"is_cumule_brut_mdh": "is_global_annuel_mmdh"})
    annual["is_global_annuel_mad"] = annual["is_global_annuel_mmdh"] * 1_000_000
    annual = annual.sort_values("annee").reset_index(drop=True)
    annual["croissance_is_global_pct"] = annual["is_global_annuel_mad"].pct_change() * 100
    return annual


def fixed_company_panel(panel: pd.DataFrame) -> list[str]:
    """Sociétés non financières présentes chaque année de la fenêtre, sans interruption."""
    non_financial = panel[~panel["secteur"].isin(FINANCIAL_SECTORS)]
    yearly_sets = [
        set(non_financial.loc[non_financial["annee"].eq(year), "societe"]) for year in PANEL_WINDOW
    ]
    stable = set.intersection(*yearly_sets)
    return sorted(stable)


def main() -> None:
    annual = load_annual_target()

    panel = pd.read_csv(PANEL_SOURCE)
    panel["annee"] = pd.to_numeric(panel["annee"], errors="coerce")
    for column in VARIABLES:
        panel[column] = pd.to_numeric(panel[column], errors="coerce")

    stable_companies = fixed_company_panel(panel)
    fixed_panel = panel[panel["societe"].isin(stable_companies)].copy()

    records = []
    for year in sorted(fixed_panel["annee"].dropna().unique()):
        group = fixed_panel[fixed_panel["annee"].eq(year)]
        row = {"annee_variables": int(year), "entreprises_panel_fixe": group["societe"].nunique()}
        for column in VARIABLES:
            observed = group[column].notna()
            row[f"somme_{column}"] = group.loc[observed, column].sum(min_count=1)
            row[f"n_{column}"] = int(observed.sum())
        records.append(row)
    aggregates = pd.DataFrame(records).sort_values("annee_variables")
    for column in VARIABLES:
        aggregates[f"croissance_somme_{column}_pct"] = aggregates[f"somme_{column}"].pct_change() * 100

    modeling = aggregates.copy()
    modeling["annee_cible"] = modeling["annee_variables"] + 1
    modeling = modeling.merge(
        annual[["annee", "is_global_annuel_mad", "croissance_is_global_pct"]],
        left_on="annee_cible", right_on="annee", how="inner",
    ).drop(columns="annee")
    target_map = annual.set_index("annee")["is_global_annuel_mad"]
    modeling["is_global_t_mad"] = modeling["annee_variables"].map(target_map)
    modeling["delta_cible_mad"] = modeling["is_global_annuel_mad"] - modeling["is_global_t_mad"]
    modeling["croissance_is_global_t_pct"] = modeling["annee_variables"].map(
        annual.set_index("annee")["croissance_is_global_pct"]
    )

    audit = pd.DataFrame(
        {
            "indicateur": [
                "Sociétés dans le panel fixe (2016-2025, sans interruption)",
                "Observations annuelles cible (source TGR sourcée)",
                "Année cible minimale", "Année cible maximale",
                "Lignes candidates t -> t+1",
                "Comparaison avec v1 (base non sourcée)",
            ],
            "valeur": [
                len(stable_companies), len(annual),
                annual["annee"].min(), annual["annee"].max(), len(modeling),
                "v1 utilisait ~10-11 points et un panel a composition variable (27-77 societes) ; "
                "v2 en utilise moins (9 points, 9 societes fixes) mais sans biais de calendrier de collecte",
            ],
        }
    )

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    modeling.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        annual.to_excel(writer, sheet_name="IS global annuel (source TGR)", index=False)
        pd.DataFrame({"societe": stable_companies}).to_excel(writer, sheet_name="Panel fixe", index=False)
        aggregates.to_excel(writer, sheet_name="Agregats panel fixe", index=False)
        modeling.to_excel(writer, sheet_name="Base modelisation t+1", index=False)

    print(audit.to_string(index=False))
    print(f"\nSociétés du panel fixe : {', '.join(stable_companies)}")
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__ == "__main__":
    main()
