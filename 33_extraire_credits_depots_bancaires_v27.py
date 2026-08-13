"""Extrait des candidats auditables de crédits et dépôts clientèle des PDF locaux."""

from pathlib import Path
import re
import unicodedata

import fitz
import pandas as pd


REPORTS = Path("reports/downloaded")
OUTPUT = Path("data/output/candidats_credits_depots_bancaires_v27.xlsx")
BANK_FOLDERS = {
    "attijari_wafa_bank": "Attijari wafa bank", "bcp": "BCP", "bmce_bank": "BMCE BANK",
    "bmci": "BMCI", "cih": "CIH", "credit_du_maroc": "Crédit du Maroc",
}
LABELS = {
    "credits_clientele": ["creances sur la clientele", "credits a la clientele",
                           "credits et creances sur la clientele"],
    "depots_clientele": ["dettes envers la clientele", "depots de la clientele",
                          "depots clientele", "depots de clientele"],
}
NUMBER = re.compile(r"\(?-?\d[\d \u00a0\u202f.]*(?:,\d+)?\)?")
ILLEGAL_EXCEL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def norm(value):
    value = unicodedata.normalize("NFKD", str(value))
    return re.sub(r"\s+", " ", "".join(c for c in value if not unicodedata.combining(c)).lower()).strip()


def number(raw):
    text = str(raw).strip().replace("\u202f", " ").replace("\u00a0", " ")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1 or (text.count(".") == 1 and len(text.rsplit(".", 1)[1]) == 3):
        text = text.replace(".", "")
    try:
        result = float(text)
        return -result if negative else result
    except ValueError:
        return None


def unit(page_text):
    text = norm(page_text)
    if re.search(r"\b(mmad|millions? de (mad|dh|dirhams?))\b", text):
        return 1_000_000, "millions MAD"
    if re.search(r"\b(kmad|milliers? de (mad|dh|dirhams?))\b", text):
        return 1_000, "milliers MAD"
    return None, "non détectée"


def report_year(path):
    for part in reversed(path.parts):
        if re.fullmatch(r"20\d{2}", part):
            return int(part)
    years = re.findall(r"20\d{2}", path.name)
    return int(years[-1]) if years else None


def main():
    pdfs = [(folder, path) for folder in BANK_FOLDERS
            for path in (REPORTS/folder).rglob("*.pdf")]
    rows = []
    for position, (folder, path) in enumerate(pdfs, 1):
        if position == 1 or position % 25 == 0 or position == len(pdfs):
            print(f"[{position}/{len(pdfs)}] {path.name}", flush=True)
        year = report_year(path)
        try:
            document = fitz.open(path)
        except Exception:
            continue
        try:
            for page_no, page in enumerate(document, 1):
                text = page.get_text("text")
                lines = [line.strip() for line in text.splitlines() if line.strip()]
                multiplier, unit_name = unit(text)
                for i, line in enumerate(lines):
                    normalized = norm(line)
                    for variable, labels in LABELS.items():
                        if not any(label in normalized for label in labels):
                            continue
                        context_lines = lines[max(0, i-2):min(len(lines), i+6)]
                        context = " | ".join(context_lines)
                        values = []
                        for raw in NUMBER.findall(context):
                            value = number(raw)
                            if value is not None and abs(value) >= 10 and not 1900 <= abs(value) <= 2100:
                                values.append((raw, value))
                        for rank, (raw, value) in enumerate(values[:6], 1):
                            rows.append({"societe": BANK_FOLDERS[folder], "variable": variable,
                                         "annee_rapport": year, "page_pdf": page_no, "libelle": line,
                                         "rang_nombre": rank, "valeur_brute": raw,
                                         "valeur_candidate_mad": value*multiplier if multiplier else pd.NA,
                                         "unite": unit_name, "contexte": context, "source_pdf": str(path)})
        finally:
            document.close()
    candidates = pd.DataFrame(rows).drop_duplicates()
    if candidates.empty:
        raise RuntimeError("Aucun candidat trouvé dans les PDF bancaires locaux.")
    # Certains PDF contiennent des caractères de contrôle invisibles qu'Excel
    # refuse. Leur suppression ne change ni les libellés lisibles ni les valeurs.
    for column in candidates.select_dtypes(include="object").columns:
        candidates[column] = candidates[column].map(
            lambda value: ILLEGAL_EXCEL.sub("", value) if isinstance(value, str) else value)
    coverage = candidates.groupby(["societe", "variable"]).agg(
        pdf=("source_pdf", "nunique"), annees=("annee_rapport", "nunique"),
        occurrences=("page_pdf", "size"), candidats_avec_unite=("valeur_candidate_mad", "count")
    ).reset_index()
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        candidates.to_excel(writer, sheet_name="Candidats", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
    print(f"PDF analysés : {len(pdfs)}")
    print(f"Candidats extraits : {len(candidates)}")
    print(coverage.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
