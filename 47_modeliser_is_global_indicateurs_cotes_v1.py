"""Prévoit l'IS global à partir d'indicateurs avancés des sociétés cotées.

Les indicateurs sont calculés à périmètre constant entre t-1 et t. Trois familles
sont comparées : historique national, indicateurs cotés seuls, et combinaison.
La validation expanding-window interdit toute utilisation du futur.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

PANEL=Path("data/output/panel_historique_final_v27.csv")
TARGET=Path("data/output/base_modelisation_is_global_v1.xlsx")
OUTPUT=Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx")
VARIABLES=["is_mad","resultat_avant_impot","resultat_net","chiffre_affaires"]


def constant_indicators(panel):
    rows=[]
    for year in sorted(panel.annee.dropna().unique()):
        current=panel[panel.annee.eq(year)][["societe","type_comptes_resolu"]+VARIABLES]
        previous=panel[panel.annee.eq(year-1)][["societe","type_comptes_resolu"]+VARIABLES]
        pair=current.merge(previous,on=["societe","type_comptes_resolu"],suffixes=("_t","_tm1"))
        row={"annee_variables":int(year),"entreprises_communes":pair.societe.nunique()}
        for variable in VARIABLES:
            valid=pair[[f"{variable}_t",f"{variable}_tm1"]].notna().all(axis=1)
            values=pair.loc[valid];den=values[f"{variable}_tm1"].abs().clip(lower=1_000_000)
            growth=(values[f"{variable}_t"]-values[f"{variable}_tm1"])/den*100
            # Winsorisation transversale pour réduire le poids des bases proches de zéro.
            if len(growth)>=4:growth=growth.clip(growth.quantile(.05),growth.quantile(.95))
            row[f"mediane_croissance_{variable}"]=growth.median()
            row[f"part_hausse_{variable}_pct"]=(growth>0).mean()*100 if len(growth) else np.nan
            row[f"n_paires_{variable}"]=len(growth)
        rn=pair[["resultat_net_t"]].dropna()
        row["part_beneficiaires_pct"]=(rn.resultat_net_t>0).mean()*100 if len(rn) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    panel=pd.read_csv(PANEL);panel.annee=pd.to_numeric(panel.annee,errors="coerce")
    for c in VARIABLES:panel[c]=pd.to_numeric(panel[c],errors="coerce")
    indicators=constant_indicators(panel)
    annual=pd.read_excel(TARGET,sheet_name="IS global annuel")
    data=indicators.copy();data["annee_cible"]=data.annee_variables+1
    data=data.merge(annual[["annee","is_global_annuel_mad"]],left_on="annee_cible",right_on="annee",how="inner").drop(columns="annee")
    target_map=annual.set_index("annee").is_global_annuel_mad
    data["is_global_t_mad"]=data.annee_variables.map(target_map)
    data["croissance_is_global_t_pct"]=data.annee_variables.map(annual.set_index("annee").croissance_is_global_pct)
    data["delta_cible_mad"]=data.is_global_annuel_mad-data.is_global_t_mad

    # Quatre signaux présélectionnés économiquement, sans recherche exhaustive.
    quoted=["mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot",
            "mediane_croissance_chiffre_affaires","part_beneficiaires_pct"]
    families={"Historique":["croissance_is_global_t_pct"],"Cotees":quoted,
              "Combine":["croissance_is_global_t_pct"]+quoted}
    models={"Ridge":make_pipeline(RobustScaler(),Ridge(alpha=10)),
            "Huber":make_pipeline(RobustScaler(),HuberRegressor(epsilon=1.5,alpha=1,max_iter=5000))}
    predictions=[];coverage=[]
    for family,features in families.items():
        usable=data.dropna(subset=features+["delta_cible_mad","is_global_t_mad"]).copy()
        coverage.append({"famille":family,"observations":len(usable),"premiere_cible":usable.annee_cible.min(),
                         "derniere_cible":usable.annee_cible.max(),"variables":", ".join(features)})
        for year in sorted(usable.annee_cible.unique()):
            train=usable.annee_cible<year;test=usable.annee_cible.eq(year)
            if train.sum()<8:continue
            for name,model in models.items():
                # La cible est exprimée en MMDH pendant l'estimation pour assurer
                # une échelle numérique correcte, notamment avec Huber.
                delta_train=usable.loc[train,"delta_cible_mad"]/1e9
                fit=clone(model).fit(usable.loc[train,features],delta_train)
                correction=fit.predict(usable.loc[test,features])*1e9
                # Bornes déterminées seulement sur les variations historiques.
                lo,hi=np.quantile(usable.loc[train,"delta_cible_mad"],[.05,.95]);correction=np.clip(correction,lo,hi)
                pred=np.maximum(0,usable.loc[test,"is_global_t_mad"].to_numpy()+correction)
                for idx,value in zip(usable.index[test],pred):predictions.append(
                    {"famille":family,"modele":name,"annee_cible":year,"observe":usable.at[idx,"is_global_annuel_mad"],
                     "predit":value,"erreur_absolue":abs(usable.at[idx,"is_global_annuel_mad"]-value)})
    # Référence identique sur l'union des années effectivement évaluées.
    pred=pd.DataFrame(predictions)
    model_keys=pred[["famille","modele"]].drop_duplicates()
    year_sets=[set(pred.loc[(pred.famille.eq(r.famille)&pred.modele.eq(r.modele)),"annee_cible"])
               for r in model_keys.itertuples(index=False)]
    years=sorted(set.intersection(*year_sets))
    for year in years:
        observed=annual.loc[annual.annee.eq(year),"is_global_annuel_mad"].iloc[0];naive=target_map.loc[year-1]
        pred.loc[len(pred)]={"famille":"Reference","modele":"Naif","annee_cible":year,"observe":observed,
                            "predit":naive,"erreur_absolue":abs(observed-naive)}
    ranking=pred[pred.annee_cible.isin(years)].groupby(["famille","modele"]).agg(
        predictions=("observe","size"),MAE_MAD=("erreur_absolue","mean"),
        RMSE_MAD=("erreur_absolue",lambda x:np.sqrt(np.mean(x**2)))).reset_index()
    naive=ranking.loc[ranking.modele.eq("Naif"),"MAE_MAD"].iloc[0]
    ranking["gain_vs_naif_pct"]=100*(naive-ranking.MAE_MAD)/naive;ranking=ranking.sort_values("MAE_MAD")
    summary=pd.DataFrame({"indicateur":["Observations annuelles cible","Années évaluées hors échantillon",
                                         "Meilleur modèle","MAE naïve (MMDH)","Meilleure MAE (MMDH)","Gain vs naïf (%)"],
                          "valeur":[len(data),len(years),f"{ranking.iloc[0].famille}-{ranking.iloc[0].modele}",
                                    naive/1e9,ranking.iloc[0].MAE_MAD/1e9,ranking.iloc[0].gain_vs_naif_pct]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);pd.DataFrame(coverage).to_excel(writer,sheet_name="Couverture",index=False)
        indicators.to_excel(writer,sheet_name="Indicateurs constants",index=False);data.to_excel(writer,sheet_name="Base analytique",index=False)
        ranking.to_excel(writer,sheet_name="Classement",index=False);pred.to_excel(writer,sheet_name="Predictions",index=False)
    print(summary.to_string(index=False));print("\nClassement :");print(ranking.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
