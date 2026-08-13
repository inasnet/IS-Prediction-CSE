"""Valide prudemment les crédits et dépôts par double publication annuelle."""

from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd


PNB_MODE = "--pnb-cout-risque" in sys.argv
SOURCE = Path("data/output/candidats_pnb_cout_risque_v27.xlsx" if PNB_MODE
              else "data/output/candidats_credits_depots_bancaires_v27.xlsx")
OUTPUT = Path("data/output/pnb_cout_risque_valides_v27.xlsx" if PNB_MODE
              else "data/output/credits_depots_bancaires_valides_v27.xlsx")
NUMBER_ONLY = re.compile(r"^\s*\(?-?\d[\d \u00a0\u202f.]*(?:,\d+)?\)?\s*$")


def parse_number(raw):
    text = str(raw).strip().replace("\u202f", " ").replace("\u00a0", " ")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1 or (text.count(".") == 1 and len(text.rsplit(".", 1)[1]) == 3):
        text = text.replace(".", "")
    try:
        value = float(text)
        return -value if negative else value
    except ValueError:
        return None


def values_after_label(context, label):
    """Prend seulement les deux colonnes numériques immédiatement après le libellé."""
    parts = [x.strip() for x in str(context).split("|")]
    label_clean = " ".join(str(label).lower().split())
    for index, part in enumerate(parts):
        if " ".join(part.lower().split()) != label_clean:
            continue
        values = []
        for following in parts[index + 1:]:
            if not NUMBER_ONLY.match(following):
                break
            value = parse_number(following)
            if value is not None:
                values.append(value)
            if len(values) == 2:
                break
        return values
    return []


def main():
    raw = pd.read_excel(SOURCE, sheet_name="Candidats")
    occurrences = raw.drop_duplicates(
        ["societe", "variable", "annee_rapport", "source_pdf", "page_pdf", "libelle", "contexte"]
    ).copy()
    reconstructed = []
    for row in occurrences.itertuples(index=False):
        multiplier = 1_000 if row.unite == "milliers MAD" else 1_000_000 if row.unite == "millions MAD" else None
        if multiplier is None or pd.isna(row.annee_rapport):
            continue
        values = values_after_label(row.contexte, row.libelle)
        for offset, value in enumerate(values):
            amount = value * multiplier
            if not 10_000_000 <= amount <= 2_000_000_000_000:
                continue
            reconstructed.append({
                "societe": row.societe, "variable": row.variable,
                "annee": int(row.annee_rapport)-offset, "annee_rapport": int(row.annee_rapport),
                "origine": "courante" if offset == 0 else "comparative",
                "valeur_mad": amount, "page_pdf": row.page_pdf, "libelle": row.libelle,
                "unite": row.unite, "source_pdf": row.source_pdf, "contexte": row.contexte})
    evidence = pd.DataFrame(reconstructed).drop_duplicates()

    validations = []
    for (company, variable, year), group in evidence.groupby(["societe", "variable", "annee"]):
        current = group[group["origine"].eq("courante")]
        comparative = group[group["origine"].eq("comparative")]
        matches = []
        for cur in current.itertuples(index=False):
            for comp in comparative.itertuples(index=False):
                if cur.source_pdf == comp.source_pdf:
                    continue
                gap = abs(cur.valeur_mad-comp.valeur_mad)/max(abs(cur.valeur_mad), abs(comp.valeur_mad), 1)
                if gap <= .02:
                    matches.append((gap, cur, comp))
        if matches:
            gap, cur, comp = min(matches, key=lambda x: x[0])
            validations.append({"societe": company, "variable": variable, "annee": year,
                                "valeur_courante_mad": cur.valeur_mad,
                                "valeur_comparative_mad": comp.valeur_mad,
                                "valeur_validee_mad": np.median([cur.valeur_mad, comp.valeur_mad]),
                                "ecart_relatif": gap, "statut": "valide_deux_publications",
                                "source_courante": cur.source_pdf, "page_courante": cur.page_pdf,
                                "source_comparative": comp.source_pdf, "page_comparative": comp.page_pdf,
                                "perimetre": "à rapprocher du périmètre IS"})
        elif len(current) or len(comparative):
            validations.append({"societe": company, "variable": variable, "annee": year,
                                "valeur_courante_mad": current["valeur_mad"].median() if len(current) else np.nan,
                                "valeur_comparative_mad": comparative["valeur_mad"].median() if len(comparative) else np.nan,
                                "valeur_validee_mad": np.nan, "ecart_relatif": np.nan,
                                "statut": "non_valide_automatiquement", "source_courante": "",
                                "page_courante": np.nan, "source_comparative": "",
                                "page_comparative": np.nan, "perimetre": "à contrôler"})
    validation = pd.DataFrame(validations)
    validated = validation[validation["statut"].eq("valide_deux_publications")].copy()
    coverage = validated.groupby(["societe", "variable"]).agg(
        observations=("valeur_validee_mad", "size"), annee_min=("annee", "min"),
        annee_max=("annee", "max")).reset_index()
    summary = pd.DataFrame({"indicateur": ["Occurrences uniques", "Valeurs reconstruites",
                                            "Valeurs validées par deux publications", "Entreprises couvertes",
                                            "Tolérance maximale"],
                            "valeur": [len(occurrences), len(evidence), len(validated),
                                       validated["societe"].nunique(), "2 %"]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        validated.to_excel(writer, sheet_name="Valeurs validees", index=False)
        validation.to_excel(writer, sheet_name="Toutes validations", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
        evidence.to_excel(writer, sheet_name="Preuves reconstruites", index=False)
    print(summary.to_string(index=False))
    print("\nCouverture validée :")
    print(coverage.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
