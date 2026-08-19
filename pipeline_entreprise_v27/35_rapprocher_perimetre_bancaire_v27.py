"""Contrôle le périmètre des crédits/dépôts avant leur intégration au panel."""

from pathlib import Path
import re
import sys
import unicodedata

import fitz
import pandas as pd


PNB_MODE = "--pnb-cout-risque" in sys.argv
VALIDATED = Path("data/output/pnb_cout_risque_valides_v27.xlsx" if PNB_MODE
                 else "data/output/credits_depots_bancaires_valides_v27.xlsx")
PANEL = Path("data/output/panel_financier_enrichi_v27.csv")
OUTPUT = Path("data/output/controle_perimetre_pnb_cout_risque_v27.xlsx" if PNB_MODE
              else "data/output/controle_perimetre_credits_depots_v27.xlsx")


def norm(value):
    value = unicodedata.normalize("NFKD", str(value))
    return re.sub(r"\s+", " ", "".join(c for c in value if not unicodedata.combining(c)).lower())


def classify(source, page_number):
    """Classe seulement les pages portant des marqueurs comptables explicites."""
    try:
        document = fitz.open(source)
        text = document[int(page_number)-1].get_text("text")
        document.close()
    except Exception:
        return "indetermine", "lecture impossible"
    value = norm(text + " " + str(source))
    consolidated_markers = ["etats financiers consolides", "comptes consolides",
                            "bilan consolide", "normes ifrs", "consolidated"]
    social_markers = ["etats financiers sociaux", "comptes sociaux", "bilan social",
                      "comptes individuels", "etats de synthese sociaux"]
    consolidated = sum(marker in value for marker in consolidated_markers)
    social = sum(marker in value for marker in social_markers)
    if consolidated > social and consolidated:
        return "consolides", "; ".join(m for m in consolidated_markers if m in value)
    if social > consolidated and social:
        return "sociaux", "; ".join(m for m in social_markers if m in value)
    return "indetermine", "marqueur absent ou contradictoire"


def main():
    values = pd.read_excel(VALIDATED, sheet_name="Valeurs validees")
    panel = pd.read_csv(PANEL)
    current_cache, comparative_cache = {}, {}
    current_scopes, comparative_scopes, current_proofs, comparative_proofs = [], [], [], []
    for row in values.itertuples(index=False):
        key_current = (row.source_courante, row.page_courante)
        key_comparative = (row.source_comparative, row.page_comparative)
        if key_current not in current_cache:
            current_cache[key_current] = classify(*key_current)
        if key_comparative not in comparative_cache:
            comparative_cache[key_comparative] = classify(*key_comparative)
        scope, proof = current_cache[key_current]
        current_scopes.append(scope); current_proofs.append(proof)
        scope, proof = comparative_cache[key_comparative]
        comparative_scopes.append(scope); comparative_proofs.append(proof)
    values["perimetre_source_courante"] = current_scopes
    values["preuve_perimetre_courante"] = current_proofs
    values["perimetre_source_comparative"] = comparative_scopes
    values["preuve_perimetre_comparative"] = comparative_proofs

    context = panel[["societe", "annee", "type_comptes_resolu"]].drop_duplicates()
    audit = values.merge(context, on=["societe", "annee"], how="left", validate="many_to_one")
    audit["deux_sources_meme_perimetre"] = (
        audit["perimetre_source_courante"].eq(audit["perimetre_source_comparative"])
        & audit["perimetre_source_courante"].ne("indetermine"))
    audit["compatible_avec_is"] = (
        audit["deux_sources_meme_perimetre"]
        & audit["perimetre_source_courante"].eq(audit["type_comptes_resolu"]))
    audit["statut_integration"] = "à revoir"
    audit.loc[audit["type_comptes_resolu"].isna(), "statut_integration"] = "année absente du registre"
    audit.loc[audit["compatible_avec_is"], "statut_integration"] = "intégrable"
    integrable = audit[audit["statut_integration"].eq("intégrable")].copy()
    summary = pd.DataFrame({"indicateur": ["Valeurs validées numériquement", "Valeurs avec année dans le panel",
                                            "Valeurs au périmètre explicitement compatible", "Valeurs à revoir",
                                            "Valeurs dont l'année est absente"],
                            "valeur": [len(audit), audit["type_comptes_resolu"].notna().sum(), len(integrable),
                                       (audit["statut_integration"] == "à revoir").sum(),
                                       (audit["statut_integration"] == "année absente du registre").sum()]})
    coverage = integrable.groupby(["societe", "variable", "type_comptes_resolu"]).agg(
        observations=("valeur_validee_mad", "size"), annee_min=("annee", "min"),
        annee_max=("annee", "max")).reset_index()
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        integrable.to_excel(writer, sheet_name="Valeurs integrables", index=False)
        audit.to_excel(writer, sheet_name="Tous controles", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
    print(summary.to_string(index=False))
    print("\nCouverture intégrable :")
    print(coverage.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
