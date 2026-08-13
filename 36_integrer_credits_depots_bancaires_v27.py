"""Intègre uniquement les crédits/dépôts au périmètre explicitement compatible."""

from pathlib import Path

import pandas as pd


PANEL = Path("data/output/panel_financier_enrichi_v27.csv")
CONTROL = Path("data/output/controle_perimetre_credits_depots_v27.xlsx")
OUTPUT_CSV = Path("data/output/panel_financier_enrichi_v28.csv")
OUTPUT_XLSX = Path("data/output/controle_panel_financier_v28.xlsx")
KEY = ["societe", "annee", "type_comptes_resolu"]


def main():
    panel = pd.read_csv(PANEL)
    values = pd.read_excel(CONTROL, sheet_name="Valeurs integrables")
    inserted = []
    for row in values.itertuples(index=False):
        mask = (panel["societe"].eq(row.societe) & panel["annee"].eq(row.annee)
                & panel["type_comptes_resolu"].eq(row.type_comptes_resolu))
        if mask.sum() != 1:
            continue
        variable = row.variable
        panel.loc[mask, variable] = row.valeur_validee_mad
        panel.loc[mask, f"statut_{variable}"] = "validé_deux_publications_et_périmètre"
        inserted.append({"societe": row.societe, "annee": row.annee,
                         "type_comptes_resolu": row.type_comptes_resolu,
                         "variable": variable, "valeur_mad": row.valeur_validee_mad,
                         "source_courante": row.source_courante,
                         "source_comparative": row.source_comparative})
    panel["complet_pnb_resultats"] = panel[
        ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire", "resultat_net"]].notna().all(axis=1)
    panel["complet_modele_bancaire_cible"] = panel[
        ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire", "credits_clientele",
         "depots_clientele", "cout_du_risque"]].notna().all(axis=1)
    inserted = pd.DataFrame(inserted)
    coverage = pd.DataFrame({"variable": ["produit_net_bancaire", "credits_clientele",
                                            "depots_clientele", "cout_du_risque"],
                             "valeurs": [int(panel[c].notna().sum()) for c in
                                         ["produit_net_bancaire", "credits_clientele",
                                          "depots_clientele", "cout_du_risque"]],
                             "entreprises": [int(panel.loc[panel[c].notna(), "societe"].nunique()) for c in
                                             ["produit_net_bancaire", "credits_clientele",
                                              "depots_clientele", "cout_du_risque"]]})
    summary = pd.DataFrame({"indicateur": ["Valeurs sûres intégrées", "Paires PNB + résultat net",
                                            "Paires complètes avec quatre variables sectorielles",
                                            "Lignes du registre financier"],
                            "valeur": [len(inserted), panel["complet_pnb_resultats"].sum(),
                                       panel["complet_modele_bancaire_cible"].sum(), len(panel)]})
    panel.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
        inserted.to_excel(writer, sheet_name="Valeurs integrees", index=False)
        panel.to_excel(writer, sheet_name="Panel financier V28", index=False)
    print(summary.to_string(index=False))
    print("\nCouverture :")
    print(coverage.to_string(index=False))
    print(f"\nCréés : {OUTPUT_CSV} et {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
