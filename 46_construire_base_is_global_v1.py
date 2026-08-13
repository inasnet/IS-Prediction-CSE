"""Construit la base nationale de prévision des recettes globales d'IS.

Les valeurs de juin et décembre sont traitées comme des cumuls. La cible annuelle
est donc la valeur de décembre, jamais la somme des deux semestres. Les variables
des sociétés cotées sont agrégées en t pour prévoir la recette nationale en t+1.
"""

from pathlib import Path
import re

import numpy as np
import pandas as pd


TARGET_SOURCE = Path(r"C:/Users/HP/Downloads/is .xlsx")
PANEL_SOURCE = Path("data/output/panel_historique_final_v27.csv")
OUT_XLSX = Path("data/output/base_modelisation_is_global_v1.xlsx")
OUT_CSV = Path("data/output/base_modelisation_is_global_v1.csv")
FINANCIAL_SECTORS = ["Banques", "Sociétés de financement"]
AMOUNTS = ["is_mad", "chiffre_affaires", "resultat_avant_impot", "resultat_net",
           "capitaux_propres", "total_actif", "total_dettes", "ebit",
           "immobilisations_corporelles"]


def parse_mmdh(value):
    text = re.sub(r"[^0-9,.-]", "", str(value)).replace(",", ".")
    return float(text)


def main():
    raw = pd.read_excel(TARGET_SOURCE, header=None, names=["date", "valeur_originale"])
    raw = raw.dropna(how="all").copy(); raw["date"] = pd.to_datetime(raw["date"])
    raw["is_global_mmdh"] = raw["valeur_originale"].map(parse_mmdh)
    raw["is_global_mad"] = raw["is_global_mmdh"] * 1_000_000_000
    raw["annee"] = raw.date.dt.year; raw["semestre"] = np.where(raw.date.dt.month.eq(6), "S1", "S2")
    raw["nature"] = "recettes IS cumulées à la date d'observation"
    raw["source"] = "source officielle confirmée par la propriétaire de la base"

    annual = raw[raw.semestre.eq("S2")][["annee","is_global_mmdh","is_global_mad"]].copy()
    annual = annual.rename(columns={"is_global_mmdh":"is_global_annuel_mmdh",
                                    "is_global_mad":"is_global_annuel_mad"})
    annual["croissance_is_global_pct"] = annual.is_global_annuel_mad.pct_change()*100

    panel = pd.read_csv(PANEL_SOURCE)
    panel["annee"] = pd.to_numeric(panel.annee, errors="coerce").astype("Int64")
    for col in AMOUNTS: panel[col] = pd.to_numeric(panel[col], errors="coerce")
    panel["groupe_sectoriel"] = np.where(panel.secteur.isin(FINANCIAL_SECTORS), "financier", "non_financier")

    records=[]
    for year, group in panel.groupby("annee"):
        row={"annee_variables":int(year), "entreprises_panel":group.societe.nunique(),
             "secteurs_panel":group.secteur.nunique(),
             "entreprises_financieres":group.loc[group.groupe_sectoriel.eq("financier"),"societe"].nunique(),
             "entreprises_non_financieres":group.loc[group.groupe_sectoriel.eq("non_financier"),"societe"].nunique()}
        for col in AMOUNTS:
            observed=group[col].notna()
            row[f"somme_{col}"]=group.loc[observed,col].sum(min_count=1)
            row[f"mediane_{col}"]=group.loc[observed,col].median()
            row[f"n_{col}"]=int(observed.sum())
            row[f"couverture_{col}_pct"]=100*observed.mean() if len(group) else np.nan
        records.append(row)
    aggregates=pd.DataFrame(records).sort_values("annee_variables")
    # Les croissances des agrégats sont conservées avec leur couverture; elles
    # devront être écartées si une variation provient surtout du nombre de déclarants.
    for col in AMOUNTS:
        aggregates[f"croissance_somme_{col}_pct"] = aggregates[f"somme_{col}"].pct_change()*100

    modeling=aggregates.copy();modeling["annee_cible"]=modeling.annee_variables+1
    modeling=modeling.merge(annual,left_on="annee_cible",right_on="annee",how="inner",validate="one_to_one").drop(columns="annee")
    modeling["is_global_t_mad"] = modeling.annee_variables.map(annual.set_index("annee").is_global_annuel_mad)
    modeling["variation_is_global_cible_mad"] = modeling.is_global_annuel_mad-modeling.is_global_t_mad

    audit=pd.DataFrame({"indicateur":["Observations semestrielles","Cibles annuelles décembre",
                                       "Année cible minimale","Année cible maximale",
                                       "Lignes candidates t vers t+1","Valeurs manquantes de la cible",
                                       "Règle temporelle"],
                        "valeur":[len(raw),len(annual),annual.annee.min(),annual.annee.max(),len(modeling),
                                  modeling.is_global_annuel_mad.isna().sum(),
                                  "agrégats cotés en t pour prévoir IS global en t+1"]})
    metadata=pd.DataFrame({"champ":["Cible","Unité source","Conversion","Juin","Décembre","Précaution"],
                           "définition":["Recettes globales cumulées d'IS de l'État marocain","MMDH",
                                         "1 MMDH = 1 000 000 000 MAD","Cumul à fin juin","Cumul annuel",
                                         "La référence bibliographique exacte reste à inscrire"]})
    modeling.to_csv(OUT_CSV,index=False,encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX,engine="openpyxl") as writer:
        audit.to_excel(writer,sheet_name="Audit",index=False);metadata.to_excel(writer,sheet_name="Metadonnees",index=False)
        raw.to_excel(writer,sheet_name="IS global semestriel",index=False);annual.to_excel(writer,sheet_name="IS global annuel",index=False)
        aggregates.to_excel(writer,sheet_name="Agregats societes cotees",index=False);modeling.to_excel(writer,sheet_name="Base modelisation t+1",index=False)
    print(audit.to_string(index=False));print("\nCouverture des variables dans la base t+1 :")
    print(modeling[["annee_variables","annee_cible","entreprises_panel","couverture_is_mad_pct","couverture_chiffre_affaires_pct"]].to_string(index=False))
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__=="__main__":main()
