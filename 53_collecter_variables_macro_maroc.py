"""Collecte les variables macroéconomiques marocaines via l'API Banque mondiale."""

from pathlib import Path
import requests
import pandas as pd

OUTPUT=Path("data/output/variables_macro_maroc_2005_2025.xlsx")
CSV=Path("data/output/variables_macro_maroc_2005_2025.csv")
INDICATORS={
    "pib_nominal_mad":("NY.GDP.MKTP.CN","PIB aux prix courants, monnaie locale"),
    "croissance_pib_reel_pct":("NY.GDP.MKTP.KD.ZG","Croissance annuelle du PIB réel (%)"),
    "inflation_ipc_pct":("FP.CPI.TOTL.ZG","Inflation IPC annuelle (%)"),
    "formation_brute_capital_pct_pib":("NE.GDI.TOTL.ZS","Formation brute de capital (% du PIB)"),
    "credit_prive_pct_pib":("FS.AST.PRVT.GD.ZS","Crédit intérieur au secteur privé (% du PIB)"),
}


def fetch(code):
    url=f"https://api.worldbank.org/v2/country/MAR/indicator/{code}"
    response=requests.get(url,params={"format":"json","date":"2005:2025","per_page":100},timeout=60)
    response.raise_for_status();payload=response.json()
    if not isinstance(payload,list) or len(payload)<2:raise RuntimeError(f"Réponse invalide pour {code}")
    return {int(row["date"]):row["value"] for row in payload[1]}


def main():
    data=pd.DataFrame({"annee":range(2005,2026)})
    metadata=[]
    for name,(code,label) in INDICATORS.items():
        values=fetch(code);data[name]=data.annee.map(values)
        metadata.append({"variable":name,"code_banque_mondiale":code,"definition":label,
                         "source":"World Development Indicators, Banque mondiale",
                         "url":f"https://api.worldbank.org/v2/country/MAR/indicator/{code}",
                         "premiere_annee_disponible":data.loc[data[name].notna(),"annee"].min(),
                         "derniere_annee_disponible":data.loc[data[name].notna(),"annee"].max(),
                         "valeurs_manquantes":data[name].isna().sum()})
    metadata=pd.DataFrame(metadata)
    audit=pd.DataFrame({"indicateur":["Période demandée","Nombre d'années","Variables collectées",
                                       "Règle 2025","Date de collecte"],
                        "valeur":["2005-2025",len(data),len(INDICATORS),
                                  "Une absence reste manquante; aucune prévision substituée",
                                  pd.Timestamp.now().strftime("%Y-%m-%d")]})
    data.to_csv(CSV,index=False,encoding="utf-8-sig")
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        audit.to_excel(writer,sheet_name="Audit",index=False);metadata.to_excel(writer,sheet_name="Metadonnees",index=False)
        data.to_excel(writer,sheet_name="Series annuelles",index=False)
    print(metadata[["variable","premiere_annee_disponible","derniere_annee_disponible","valeurs_manquantes"]].to_string(index=False))
    print(f"\nCréés : {OUTPUT} et {CSV}")


if __name__=="__main__":main()
