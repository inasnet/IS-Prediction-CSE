"""Intègre les périmètres résolus et produit le panel bancaire V30."""

from pathlib import Path
import pandas as pd

PANEL = Path("data/output/panel_financier_enrichi_v29.csv")
REVIEW = Path("data/output/revue_perimetres_bancaires_ambigus_v27.xlsx")
OUT = Path("data/output/panel_financier_enrichi_v30.csv")
CONTROL = Path("data/output/controle_panel_financier_v30.xlsx")


def main():
    panel = pd.read_csv(PANEL); values = pd.read_excel(REVIEW, sheet_name="Toutes valeurs sures")
    changes = []
    for row in values.itertuples(index=False):
        mask = (panel.societe.eq(row.societe) & panel.annee.eq(row.annee)
                & panel.type_comptes_resolu.eq(row.type_comptes_resolu))
        if mask.sum() != 1: continue
        previous = panel.loc[mask, row.variable].iloc[0]
        panel.loc[mask, row.variable] = row.valeur_validee_mad
        panel.loc[mask, f"statut_{row.variable}"] = "validé_double_publication_périmètre"
        if pd.isna(previous):
            changes.append({"societe": row.societe, "annee": row.annee,
                            "type_comptes_resolu": row.type_comptes_resolu,
                            "variable": row.variable, "valeur_mad": row.valeur_validee_mad})
    required = ["is_mad", "is_cible_t_plus_1", "produit_net_bancaire",
                "credits_clientele", "depots_clientele", "cout_du_risque"]
    panel["complet_modele_bancaire_cible"] = panel[required].notna().all(axis=1)
    complete = panel[panel.complet_modele_bancaire_cible].copy()
    coverage = pd.DataFrame({"variable": required[2:],
                             "valeurs": [panel[c].notna().sum() for c in required[2:]],
                             "entreprises": [panel.loc[panel[c].notna(),"societe"].nunique() for c in required[2:]]})
    summary = pd.DataFrame({"indicateur": ["Nouvelles cellules remplies", "Paires bancaires complètes",
                                            "Entreprises avec paire complète"],
                            "valeur": [len(changes), len(complete), complete.societe.nunique()]})
    panel.to_csv(OUT, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(CONTROL, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        coverage.to_excel(writer, sheet_name="Couverture", index=False)
        pd.DataFrame(changes).to_excel(writer, sheet_name="Nouvelles integrations", index=False)
        complete.to_excel(writer, sheet_name="Paires completes", index=False)
        panel.to_excel(writer, sheet_name="Panel V30", index=False)
    print(summary.to_string(index=False)); print("\nCouverture :"); print(coverage.to_string(index=False))
    if len(complete): print("\nPaires complètes :\n" + complete[["societe","annee","type_comptes_resolu"]].to_string(index=False))
    print(f"\nCréés : {OUT} et {CONTROL}")


if __name__ == "__main__": main()
