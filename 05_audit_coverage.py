"""Audit de couverture du catalogue AMMC pour les sociétés de l'étude."""

from __future__ import annotations

import runpy
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
COMPANIES_FILE = BASE_DIR / "data" / "input" / "societes.xlsx"
CATALOG_FILE = BASE_DIR / "data" / "intermediate" / "ammc_catalog.xlsx"
OUTPUT_FILE = BASE_DIR / "data" / "output" / "audit_couverture_ammc.xlsx"

# La correspondance société <-> émetteur AMMC (alias, règles de sous-chaîne)
# est importée depuis 02_download_reports.py, comme le fait déjà
# 06_clean_manifest.py. Une copie locale avait fini par diverger de celle
# réellement utilisée au téléchargement : cet audit rapprochait des sociétés
# (ex. Centrale laitière -> Centrale Danone) que 02 ne rapprochait pas,
# donnant une couverture apparente supérieure à la couverture réellement
# téléchargée.
_downloader = runpy.run_path(str(BASE_DIR / "02_download_reports.py"))
normalize = _downloader["normalize_text"]
matches = _downloader["issuer_matches"]


def main() -> None:
    """Mesurer la couverture annuelle et exporter les années manquantes."""
    companies = pd.read_excel(COMPANIES_FILE, sheet_name="Societes")
    catalog = pd.read_excel(CATALOG_FILE, sheet_name="Catalogue AMMC")
    catalog = catalog[
        catalog["report_type"].map(normalize).str.contains("annuel", na=False)
    ].copy()
    catalog["year"] = pd.to_numeric(catalog["year"], errors="coerce")

    detail_rows: list[dict] = []
    summary_rows: list[dict] = []
    # L'audit est effectué séparément pour la fenêtre de cotation de chaque société.
    for _, company_row in companies.iterrows():
        company = str(company_row["Société"]).strip()
        start = max(2000, int(company_row.get("Année début", 2000)))
        end = min(2025, int(company_row.get("Année fin", 2025)))
        target_years = set(range(start, end + 1))
        selected = catalog[catalog["issuer"].map(lambda issuer: matches(company, issuer))]
        available = {
            int(year)
            for year in selected["year"].dropna()
            if start <= int(year) <= end
        }
        missing = sorted(target_years - available)
        summary_rows.append(
            {
                "societe": company,
                "secteur": company_row.get("Secteur", ""),
                "annee_debut": start,
                "annee_fin": end,
                "annees_attendues": len(target_years),
                "annees_disponibles_ammc": len(available),
                "taux_couverture": len(available) / len(target_years) if target_years else 0,
                "annees_disponibles": ", ".join(map(str, sorted(available))),
                "annees_manquantes": ", ".join(map(str, missing)),
                "nombre_fiches_ammc": len(selected),
            }
        )
        for _, report in selected.iterrows():
            detail_rows.append(
                {
                    "societe_cible": company,
                    "emetteur_ammc": report["issuer"],
                    "annee": report["year"],
                    "type_rapport": report["report_type"],
                    "url_fiche": report["detail_url"],
                }
            )

    summary = pd.DataFrame(summary_rows).sort_values(
        ["taux_couverture", "societe"], ascending=[False, True]
    )
    details = pd.DataFrame(detail_rows)
    missing_rows = []
    for row in summary_rows:
        for year in filter(None, str(row["annees_manquantes"]).split(", ")):
            missing_rows.append(
                {
                    "societe": row["societe"],
                    "secteur": row["secteur"],
                    "annee_manquante": int(year),
                    "source_a_rechercher": "rapport société / archive CDVM / autre",
                }
            )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Le classeur sépare la synthèse, les rapprochements et les lacunes à traiter.
    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Résumé", index=False)
        details.to_excel(writer, sheet_name="Fiches rapprochées", index=False)
        pd.DataFrame(missing_rows).to_excel(writer, sheet_name="Années manquantes", index=False)
    print(f"Sociétés auditées : {len(summary)}")
    print(f"Fiches annuelles rapprochées : {len(details)}")
    print(f"Sortie : {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
