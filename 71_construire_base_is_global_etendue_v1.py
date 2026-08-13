"""Construit la base nationale de prévision de l'IS global sur la série étendue 2006-2025.

Reprend exactement la logique de 46_construire_base_is_global_v2.py (cible =
cumul décembre sourcé, panel de sociétés cotées à composition FIXE, exclusion
des secteurs financiers), avec deux changements :

1. La cible vient de la série longue consolidée (69_v2 /
   is_semestriel_consolide_2006_2025_v2.xlsx), qui couvre 2006-2025 au lieu
   de 2017-2025 seulement -- 20 observations annuelles au lieu de 9.

2. La fenêtre du panel fixe est étendue de 2016-2025 à 2010-2025. Ce choix
   est pré-enregistré (décidé avant de lancer le moindre modèle), sur un
   critère fixé à l'avance : la fenêtre la PLUS LONGUE telle que le panel
   fixe conserve au moins 3 sociétés non financières sans interruption --
   en dessous de 3, l'agrégat cesse d'être un signal de marché diversifié et
   devient la simple série d'une ou deux entreprises. Le test empirique
   (voir commentaire ci-dessous) donne :
     2006-2025 -> 1 société   | 2010-2025 -> 3 sociétés  | 2016-2025 -> 7 sociétés
     2008-2025 -> 2 sociétés  | 2012-2025 -> 4 sociétés
   2010 est le premier seuil >= 3 sociétés en partant du passé, donc la
   fenêtre retenue. Les 3 sociétés sont Brasseries du Maroc, Managem et
   PROMOPHARM (secteurs différents : agroalimentaire, mines, pharma).

Conséquence assumée : l'agrégat cesse de refléter 9 sociétés de 2016-2025
(base v2) pour n'en refléter que 3, mais sur 15 paires t->t+1 au lieu de 9 --
soit près de deux fois plus d'observations pour la validation LOOCV.
"""

from pathlib import Path

import numpy as np
import pandas as pd

TARGET_SOURCE = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
PANEL_SOURCE = Path("data/output/panel_historique_final_v27.csv")
OUT_XLSX = Path("data/output/base_modelisation_is_global_etendue_v1.xlsx")
OUT_CSV = Path("data/output/base_modelisation_is_global_etendue_v1.csv")

# Fenêtre pré-enregistrée (voir docstring) : la plus longue telle que le
# panel fixe conserve >= 3 sociétés non financières sans interruption.
PANEL_WINDOW = range(2010, 2026)
VARIABLES = ["is_mad", "resultat_avant_impot", "chiffre_affaires"]

FINANCIAL_SECTORS = ["Banques", "Sociétés de financement"]


def load_annual_target() -> pd.DataFrame:
    """Cible annuelle = cumul de décembre, série longue consolidée (69_v2)."""
    monthly = pd.read_excel(TARGET_SOURCE, sheet_name="Serie consolidee")
    annual = monthly.loc[
        monthly["mois"].eq(12), ["annee", "is_cumule_mdh", "source", "statut", "niveau_confiance"]
    ].copy()
    annual = annual.rename(columns={"is_cumule_mdh": "is_global_annuel_mmdh"})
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
                "Sociétés dans le panel fixe (2010-2025, sans interruption)",
                "Observations annuelles cible (série longue consolidée 2006-2025)",
                "Année cible minimale", "Année cible maximale",
                "Lignes candidates t -> t+1",
                "Comparaison avec v2 (base 2016-2025)",
            ],
            "valeur": [
                len(stable_companies), len(annual),
                annual["annee"].min(), annual["annee"].max(), len(modeling),
                "v2 utilisait 9 points (panel 2016-2025, 9 sociétés) ; cette version en utilise "
                f"{len(modeling)} (panel 2010-2025, {len(stable_companies)} sociétés) -- fenêtre "
                "choisie avant tout résultat, seuil pré-enregistré >= 3 sociétés.",
            ],
        }
    )

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    modeling.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        annual.to_excel(writer, sheet_name="IS global annuel (serie longue)", index=False)
        pd.DataFrame({"societe": stable_companies}).to_excel(writer, sheet_name="Panel fixe", index=False)
        aggregates.to_excel(writer, sheet_name="Agregats panel fixe", index=False)
        modeling.to_excel(writer, sheet_name="Base modelisation t+1", index=False)

    print(audit.to_string(index=False))
    print(f"\nSociétés du panel fixe : {', '.join(stable_companies)}")
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__ == "__main__":
    main()
