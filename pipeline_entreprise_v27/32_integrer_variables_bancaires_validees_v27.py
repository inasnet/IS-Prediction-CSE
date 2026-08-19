"""Intègre au registre financier V27 les variables bancaires déjà validées."""

from pathlib import Path

import pandas as pd


REGISTER = Path("data/output/panel_preparation_financier_v27.csv")
VALIDATED = Path("data/output/variables_bancaires_validees.xlsx")
OUTPUT_CSV = Path("data/output/panel_financier_enrichi_v27.csv")
OUTPUT_XLSX = Path("data/output/controle_integration_bancaire_v27.xlsx")
KEY = ["societe", "annee", "type_comptes_resolu"]


def main():
    panel = pd.read_csv(REGISTER)
    evidence = pd.read_excel(VALIDATED, sheet_name="Valeurs validees")
    evidence = evidence[evidence["statut_validation"].eq("valide_deux_publications")].copy()
    # Une ligne par clé et variable; les éventuels doublons concordants sont
    # synthétisés par leur médiane sans perdre le registre de preuves.
    values = evidence.pivot_table(index=KEY, columns="variable", values="valeur_finale_mad",
                                  aggfunc="median").reset_index()
    sources = evidence.groupby(KEY + ["variable"])["statut_validation"].first().unstack().reset_index()
    sources = sources.rename(columns={c: f"statut_{c}" for c in sources.columns if c not in KEY})
    enriched = panel.merge(values, on=KEY, how="left", validate="many_to_one")
    enriched = enriched.merge(sources, on=KEY, how="left", validate="many_to_one")
    for col in ["credits_clientele", "depots_clientele"]:
        enriched[col] = pd.NA
        enriched[f"statut_{col}"] = "à extraire"
    enriched["complet_pnb_resultats"] = enriched[
        ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire", "resultat_net"]
    ].notna().all(axis=1)
    enriched["complet_modele_bancaire_cible"] = enriched[
        ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire", "credits_clientele",
         "depots_clientele", "cout_du_risque"]
    ].notna().all(axis=1)
    coverage = pd.DataFrame({
        "variable": ["produit_net_bancaire", "cout_du_risque", "credits_clientele", "depots_clientele"],
        "valeurs_validees": [int(enriched[c].notna().sum()) for c in
                              ["produit_net_bancaire", "cout_du_risque", "credits_clientele", "depots_clientele"]],
        "entreprises": [int(enriched.loc[enriched[c].notna(), "societe"].nunique()) for c in
                        ["produit_net_bancaire", "cout_du_risque", "credits_clientele", "depots_clientele"]],
    })
    summary = pd.DataFrame({"indicateur": [
        "Paires financières avec cible", "Valeurs bancaires validées intégrées",
        "Paires avec PNB et résultat net", "Paires complètes sur les quatre variables sectorielles",
        "Règle de validation"],
        "valeur": [len(enriched), len(evidence), int(enriched["complet_pnb_resultats"].sum()),
                   int(enriched["complet_modele_bancaire_cible"].sum()),
                   "Deux publications concordantes à 2 % près"]})
    enriched.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
        enriched.to_excel(writer, sheet_name="Panel enrichi", index=False)
        evidence.to_excel(writer, sheet_name="Preuves validees", index=False)
    print(summary.to_string(index=False))
    print("\nCouverture :")
    print(coverage.to_string(index=False))
    print(f"\nCréés : {OUTPUT_CSV} et {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
