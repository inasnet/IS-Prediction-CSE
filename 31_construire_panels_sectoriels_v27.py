"""Sépare le panel général du panel des établissements financiers.

Le fichier financier est un registre de préparation : une variable absente n'est
jamais remplacée artificiellement par une autre. Plusieurs niveaux de complétude
permettent de mesurer ce qui est déjà modélisable et ce qui reste à collecter.
"""

from pathlib import Path

import pandas as pd


SOURCE = Path("data/output/panel_historique_final_v27.csv")
OUT = Path("data/output/panels_sectoriels_v27.xlsx")
OUT_GENERAL = Path("data/output/panel_modelisation_non_financier_v27.csv")
OUT_FINANCE = Path("data/output/panel_preparation_financier_v27.csv")
FINANCIAL = ["Banques", "Sociétés de financement"]
KEY = ["societe", "annee", "type_comptes_resolu"]
GENERAL_FEATURES = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
FINANCE_CORE = ["is_mad", "resultat_net", "resultat_avant_impot", "capitaux_propres", "total_actif"]
FINANCE_TO_COLLECT = ["produit_net_bancaire", "credits_clientele", "depots_clientele", "cout_du_risque"]


def attach_target(panel):
    target = panel[KEY + ["is_mad"]].copy()
    target["annee"] -= 1
    target = target.rename(columns={"is_mad": "is_cible_t_plus_1"})
    result = panel.merge(target, on=KEY, how="left", validate="many_to_one")
    result["annee_cible"] = result["annee"] + 1
    return result


def main():
    panel = pd.read_csv(SOURCE)
    paired = attach_target(panel)
    financial = paired[paired["secteur"].isin(FINANCIAL)].copy()
    non_financial = paired[~paired["secteur"].isin(FINANCIAL)].copy()

    general = non_financial.dropna(subset=GENERAL_FEATURES + ["is_cible_t_plus_1"]).copy()
    general["statut_panel"] = "complet_non_financier"

    # Niveaux financiers : le niveau minimal sert aux tests sobres; le niveau
    # étendu attend davantage de postes spécifiques avant une modélisation finale.
    financial["complet_minimal"] = financial[["is_mad", "resultat_net", "is_cible_t_plus_1"]].notna().all(axis=1)
    financial["complet_comptable"] = financial[FINANCE_CORE + ["is_cible_t_plus_1"]].notna().all(axis=1)
    financial["variables_generales_manquantes"] = financial[GENERAL_FEATURES].apply(
        lambda r: ", ".join(r.index[r.isna()]), axis=1)
    financial["variables_financieres_a_collecter"] = ", ".join(FINANCE_TO_COLLECT)

    availability = financial.groupby("secteur").agg(
        lignes=("societe", "size"), societes=("societe", "nunique"),
        paires_avec_cible=("is_cible_t_plus_1", lambda s: int(s.notna().sum())),
        paires_minimales=("complet_minimal", "sum"),
        paires_comptables_etendues=("complet_comptable", "sum"),
    ).reset_index()
    variable_availability = pd.DataFrame({
        "variable": ["is_mad", "resultat_net", "resultat_avant_impot", "capitaux_propres", "total_actif"] + FINANCE_TO_COLLECT,
        "valeurs_disponibles": [int(financial[c].notna().sum()) for c in FINANCE_CORE] + [0]*len(FINANCE_TO_COLLECT),
        "statut": ["déjà intégrée"]*len(FINANCE_CORE) + ["à collecter dans les rapports financiers"]*len(FINANCE_TO_COLLECT),
    })
    register = financial[financial["is_cible_t_plus_1"].notna()].copy()
    summary = pd.DataFrame({"indicateur": [
        "Paires générales non financières complètes", "Entreprises non financières",
        "Lignes banques et financement", "Entreprises financières", "Paires financières avec cible",
        "Paires financières minimales (IS + résultat net)",
        "Paires financières comptables étendues", "Variables sectorielles restant à collecter"],
        "valeur": [len(general), general["societe"].nunique(), len(financial), financial["societe"].nunique(),
                   register.shape[0], int(financial["complet_minimal"].sum()),
                   int(financial["complet_comptable"].sum()), ", ".join(FINANCE_TO_COLLECT)]})

    general.to_csv(OUT_GENERAL, index=False, encoding="utf-8-sig")
    register.to_csv(OUT_FINANCE, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        general.to_excel(writer, sheet_name="Panel non financier", index=False)
        register.to_excel(writer, sheet_name="Preparation finance", index=False)
        availability.to_excel(writer, sheet_name="Couverture finance", index=False)
        variable_availability.to_excel(writer, sheet_name="Variables finance", index=False)
    print(summary.to_string(index=False))
    print("\nCouverture financière :")
    print(availability.to_string(index=False))
    print(f"\nCréés : {OUT}, {OUT_GENERAL}, {OUT_FINANCE}")


if __name__ == "__main__":
    main()
