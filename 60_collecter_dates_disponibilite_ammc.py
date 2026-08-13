"""Collecte les bornes de disponibilite HTTP des rapports AMMC 2025.

La valeur Last-Modified est une metadonnee technique du serveur. Elle constitue
une borne documentaire utile, mais ne doit pas etre presentee comme la date
juridique certaine de premiere publication sans confirmation supplementaire.
"""

from pathlib import Path
import time
import pandas as pd
import requests


CATALOG = Path("ammc_rapports_detailles.csv")
OUTPUT = Path("data/output/dates_disponibilite_ammc_2025.xlsx")
USER_AGENT = "RechercheAcademique-IS-DEPF/1.0"


def parse_http_date(value):
    """Convertit une date HTTP GMT en date naive facilement lisible dans Excel."""
    if not value:
        return pd.NaT
    parsed = pd.to_datetime(value, utc=True, errors="coerce")
    return parsed.tz_convert(None) if not pd.isna(parsed) else pd.NaT


def main():
    catalog = pd.read_csv(CATALOG)
    reports = catalog.loc[
        catalog["annee"].eq(2025) & catalog["url_pdf"].fillna("").ne("")
    ].drop_duplicates("url_pdf").copy()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    rows = []
    for index, row in enumerate(reports.itertuples(index=False), start=1):
        status, last_modified, error = None, None, ""
        try:
            response = session.head(row.url_pdf, allow_redirects=True, timeout=30)
            status = response.status_code
            last_modified = response.headers.get("Last-Modified")
            # Certains serveurs ne repondent pas correctement a HEAD.
            if status >= 400:
                response = session.get(row.url_pdf, stream=True, timeout=30)
                status = response.status_code
                last_modified = response.headers.get("Last-Modified")
                response.close()
        except requests.RequestException as exc:
            error = str(exc)

        rows.append({
            "societe": row.societe,
            "annee": row.annee,
            "type_rapport": row.type_rapport,
            "url_fiche": row.url_fiche,
            "url_pdf": row.url_pdf,
            "statut_http": status,
            "last_modified_http_brut": last_modified,
            "borne_disponibilite_http": parse_http_date(last_modified),
            "niveau_preuve": "Borne technique HTTP; date officielle a confirmer",
            "erreur": error,
        })
        print(f"[{index}/{len(reports)}] {row.societe}: {status} - {last_modified}")
        time.sleep(0.25)

    details = pd.DataFrame(rows)
    valid = details["borne_disponibilite_http"].notna()
    annual = details["type_rapport"].eq("Rapports annuels")
    semiannual = details["type_rapport"].eq("Rapports 1er semestre")
    summary = pd.DataFrame([
        ["Publications AMMC 2025 interrogees", len(details)],
        ["Rapports annuels 2025", int(annual.sum())],
        ["Rapports du premier semestre 2025", int(semiannual.sum())],
        ["Dates HTTP obtenues", int(valid.sum())],
        ["Taux de reussite (%)", 100 * valid.mean() if len(details) else 0],
        ["Premiere borne HTTP - rapports annuels", details.loc[valid & annual, "borne_disponibilite_http"].min()],
        ["Derniere borne HTTP - rapports annuels", details.loc[valid & annual, "borne_disponibilite_http"].max()],
        ["Premiere borne HTTP - rapports semestriels", details.loc[valid & semiannual, "borne_disponibilite_http"].min()],
        ["Derniere borne HTTP - rapports semestriels", details.loc[valid & semiannual, "borne_disponibilite_http"].max()],
        ["Interpretation", "Last-Modified est une borne technique, pas une preuve juridique de premiere publication."],
    ], columns=["indicateur", "valeur"])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        details.to_excel(writer, sheet_name="Dates AMMC 2025", index=False)
    print("\n" + summary.to_string(index=False))
    print(f"\nFichier cree : {OUTPUT}")


if __name__ == "__main__":
    main()
