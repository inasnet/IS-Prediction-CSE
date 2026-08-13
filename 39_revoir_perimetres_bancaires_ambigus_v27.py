"""Réexamine les périmètres ambigus à partir des pages précédant chaque preuve."""

from pathlib import Path
import re
import unicodedata

import fitz
import pandas as pd


FILES = {
    "credits_depots": Path("data/output/controle_perimetre_credits_depots_v27.xlsx"),
    "pnb_cout": Path("data/output/controle_perimetre_pnb_cout_risque_v27.xlsx"),
}
OUTPUT = Path("data/output/revue_perimetres_bancaires_ambigus_v27.xlsx")
CONSOLIDATED = ["etats financiers consolides", "comptes consolides", "bilan consolide",
                "normes ifrs", "consolidated financial statements"]
SOCIAL = ["etats financiers sociaux", "comptes sociaux", "bilan social",
          "comptes individuels", "etats de synthese sociaux"]


def norm(value):
    value = unicodedata.normalize("NFKD", str(value))
    return re.sub(r"\s+", " ", "".join(c for c in value if not unicodedata.combining(c)).lower())


def preceding_scope(source, page_number):
    """Retient le marqueur explicite le plus proche situé avant le tableau."""
    try:
        doc = fitz.open(source); page_index = int(page_number)-1
        hits = []
        for idx in range(max(0, page_index-4), page_index+1):
            text = norm(doc[idx].get_text("text"))
            for marker in CONSOLIDATED:
                position = text.rfind(marker)
                if position >= 0: hits.append((idx, position, "consolides", marker))
            for marker in SOCIAL:
                position = text.rfind(marker)
                if position >= 0: hits.append((idx, position, "sociaux", marker))
        doc.close()
    except Exception:
        return "indetermine", "lecture impossible"
    if not hits: return "indetermine", "aucun titre explicite dans les cinq pages"
    hit = max(hits, key=lambda x: (x[0], x[1]))
    return hit[2], f"{hit[3]} (page {hit[0]+1})"


def main():
    all_rows = []
    cache = {}
    for family, path in FILES.items():
        frame = pd.read_excel(path, sheet_name="Tous controles")
        frame["famille"] = family
        all_rows.append(frame)
    audit = pd.concat(all_rows, ignore_index=True)
    review = audit[audit["statut_integration"].eq("à revoir")].copy()
    new_current, new_comparative, proof_current, proof_comparative = [], [], [], []
    for row in review.itertuples(index=False):
        for source, page, scopes, proofs in [
            (row.source_courante, row.page_courante, new_current, proof_current),
            (row.source_comparative, row.page_comparative, new_comparative, proof_comparative)]:
            key = (source, page)
            if key not in cache: cache[key] = preceding_scope(source, page)
            scope, proof = cache[key]; scopes.append(scope); proofs.append(proof)
    review["perimetre_revu_courant"] = new_current
    review["preuve_revue_courante"] = proof_current
    review["perimetre_revu_comparatif"] = new_comparative
    review["preuve_revue_comparative"] = proof_comparative
    review["compatible_apres_revue"] = (
        review["perimetre_revu_courant"].eq(review["perimetre_revu_comparatif"])
        & review["perimetre_revu_courant"].ne("indetermine")
        & review["perimetre_revu_courant"].eq(review["type_comptes_resolu"]))
    newly = review[review["compatible_apres_revue"]].copy()
    already = audit[audit["statut_integration"].eq("intégrable")].copy()
    already["origine_validation_perimetre"] = "page de preuve"
    newly["origine_validation_perimetre"] = "titre explicite dans les pages précédentes"
    combined = pd.concat([already, newly], ignore_index=True, sort=False)
    combined = combined.drop_duplicates(["famille", "societe", "annee", "variable"])
    summary = pd.DataFrame({"indicateur": ["Cas ambigus réexaminés", "Nouveaux cas compatibles",
                                            "Cas sûrs précédents", "Total de valeurs intégrables",
                                            "Cas restant ambigus"],
                            "valeur": [len(review), len(newly), len(already), len(combined),
                                       len(review)-len(newly)]})
    coverage = combined.groupby(["famille", "societe", "variable", "type_comptes_resolu"]).size().reset_index(name="observations")
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        newly.to_excel(writer, sheet_name="Nouveaux compatibles", index=False)
        combined.to_excel(writer, sheet_name="Toutes valeurs sures", index=False)
        review.to_excel(writer, sheet_name="Tous cas revus", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
    print(summary.to_string(index=False)); print("\nNouveaux compatibles :")
    print(coverage.to_string(index=False)); print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__": main()
