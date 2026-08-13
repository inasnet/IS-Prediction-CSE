"""Extrait les candidats PNB et coût du risque dans tous les PDF bancaires locaux."""

from pathlib import Path
import re
import unicodedata

import fitz
import pandas as pd


REPORTS = Path("reports/downloaded")
OUTPUT = Path("data/output/candidats_pnb_cout_risque_v27.xlsx")
BANKS = {"attijari_wafa_bank": "Attijari wafa bank", "bcp": "BCP", "bmce_bank": "BMCE BANK",
         "bmci": "BMCI", "cih": "CIH", "credit_du_maroc": "Crédit du Maroc"}
LABELS = {"produit_net_bancaire": ["produit net bancaire"],
          "cout_du_risque": ["cout du risque", "cout net du risque"]}
NUMBER = re.compile(r"\(?-?\d[\d \u00a0\u202f.]*(?:,\d+)?\)?")
ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def norm(value):
    value = unicodedata.normalize("NFKD", str(value))
    return re.sub(r"\s+", " ", "".join(c for c in value if not unicodedata.combining(c)).lower()).strip()


def parse(raw):
    text = str(raw).strip().replace("\u202f", " ").replace("\u00a0", " ")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(" ", "")
    if "," in text: text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1 or (text.count(".") == 1 and len(text.rsplit(".", 1)[1]) == 3):
        text = text.replace(".", "")
    try:
        value = float(text); return -value if negative else value
    except ValueError: return None


def unit(text):
    value = norm(text)
    if re.search(r"\b(mmad|millions? de (mad|dh|dirhams?))\b", value): return 1_000_000, "millions MAD"
    if re.search(r"\b(kmad|milliers? de (mad|dh|dirhams?))\b", value): return 1_000, "milliers MAD"
    return None, "non détectée"


def year(path):
    for part in reversed(path.parts):
        if re.fullmatch(r"20\d{2}", part): return int(part)
    found = re.findall(r"20\d{2}", path.name)
    return int(found[-1]) if found else None


def main():
    pdfs = [(folder, pdf) for folder in BANKS for pdf in (REPORTS/folder).rglob("*.pdf")]
    rows = []
    for position, (folder, path) in enumerate(pdfs, 1):
        if position == 1 or position % 25 == 0 or position == len(pdfs):
            print(f"[{position}/{len(pdfs)}] {path.name}", flush=True)
        try: document = fitz.open(path)
        except Exception: continue
        try:
            for page_no, page in enumerate(document, 1):
                text = page.get_text("text"); lines = [x.strip() for x in text.splitlines() if x.strip()]
                multiplier, unit_name = unit(text)
                for index, line in enumerate(lines):
                    normalized = norm(line)
                    for variable, labels in LABELS.items():
                        if not any(label in normalized for label in labels): continue
                        context = " | ".join(lines[max(0,index-2):min(len(lines),index+6)])
                        for rank, raw in enumerate(NUMBER.findall(context)[:6], 1):
                            value = parse(raw)
                            if value is None or abs(value) < 10 or 1900 <= abs(value) <= 2100: continue
                            rows.append({"societe": BANKS[folder], "variable": variable,
                                         "annee_rapport": year(path), "page_pdf": page_no,
                                         "libelle": line, "rang_nombre": rank, "valeur_brute": raw,
                                         "valeur_candidate_mad": value*multiplier if multiplier else pd.NA,
                                         "unite": unit_name, "contexte": context, "source_pdf": str(path)})
        finally: document.close()
    candidates = pd.DataFrame(rows).drop_duplicates()
    for column in candidates.select_dtypes(include=["object", "str"]).columns:
        candidates[column] = candidates[column].map(lambda x: ILLEGAL.sub("", x) if isinstance(x, str) else x)
    coverage = candidates.groupby(["societe", "variable"]).agg(
        pdf=("source_pdf", "nunique"), annees=("annee_rapport", "nunique"),
        occurrences=("page_pdf", "size"), avec_unite=("valeur_candidate_mad", "count")).reset_index()
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        candidates.to_excel(writer, sheet_name="Candidats", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
    print(f"PDF analysés : {len(pdfs)}\nCandidats : {len(candidates)}")
    print(coverage.to_string(index=False)); print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__": main()
