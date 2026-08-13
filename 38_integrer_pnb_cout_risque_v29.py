"""Intègre les PNB/coûts du risque sûrs et recalcule le panel financier."""

from pathlib import Path
import pandas as pd

PANEL = Path("data/output/panel_financier_enrichi_v28.csv")
CONTROL = Path("data/output/controle_perimetre_pnb_cout_risque_v27.xlsx")
OUT_CSV = Path("data/output/panel_financier_enrichi_v29.csv")
OUT_XLSX = Path("data/output/controle_panel_financier_v29.xlsx")


def main():
    panel = pd.read_csv(PANEL)
    values = pd.read_excel(CONTROL, sheet_name="Valeurs integrables")
    inserted = []
    for row in values.itertuples(index=False):
        mask = (panel.societe.eq(row.societe) & panel.annee.eq(row.annee)
                & panel.type_comptes_resolu.eq(row.type_comptes_resolu))
        if mask.sum() != 1: continue
        panel.loc[mask, row.variable] = row.valeur_validee_mad
        panel.loc[mask, f"statut_{row.variable}"] = "validé_deux_publications_et_périmètre"
        inserted.append({"societe": row.societe, "annee": row.annee,
                         "perimetre": row.type_comptes_resolu, "variable": row.variable,
                         "valeur_mad": row.valeur_validee_mad})
    required = ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire",
                "credits_clientele", "depots_clientele", "cout_du_risque"]
    panel["complet_modele_bancaire_cible"] = panel[required].notna().all(axis=1)
    complete = panel[panel["complet_modele_bancaire_cible"]].copy()
    summary = pd.DataFrame({"indicateur": ["Valeurs PNB/coût intégrées",
                                            "Paires complètes quatre variables",
                                            "Entreprises dans ces paires"],
                            "valeur": [len(inserted), len(complete), complete.societe.nunique()]})
    panel.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        pd.DataFrame(inserted).to_excel(writer, sheet_name="Valeurs integrees", index=False)
        complete.to_excel(writer, sheet_name="Paires completes", index=False)
        panel.to_excel(writer, sheet_name="Panel financier V29", index=False)
    print(summary.to_string(index=False))
    if len(complete):
        print("\nPaires complètes :")
        print(complete[["societe","annee","type_comptes_resolu"]].to_string(index=False))
    print(f"\nCréés : {OUT_CSV} et {OUT_XLSX}")


if __name__ == "__main__": main()
