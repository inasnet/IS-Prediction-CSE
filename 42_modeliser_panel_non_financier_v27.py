"""Validation temporelle du sous-panel non financier homogène."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

SOURCE=Path("data/output/panel_modelisation_non_financier_v27.csv")
OUTPUT=Path("data/output/resultats_panel_non_financier_v27.xlsx")
FEATURES=["is_mad","chiffre_affaires","capitaux_propres","immobilisations_corporelles"]


def metric(y,p):
    den=abs(y)+abs(p)
    return {"MAE_MAD":mean_absolute_error(y,p),"RMSE_MAD":mean_squared_error(y,p)**.5,
            "sMAPE_pct":np.mean(np.where(den==0,0,2*abs(y-p)/den))*100,
            "R2":r2_score(y,p) if len(y)>1 else np.nan}


def make_x(df):
    x=pd.DataFrame(index=df.index)
    for col in FEATURES:x[f"log_{col}"]=np.sign(df[col])*np.log1p(abs(df[col]))
    ca=df.chiffre_affaires.abs().clip(lower=1)
    x["is_sur_ca"]=df.is_mad/ca;x["cp_sur_ca"]=df.capitaux_propres/ca
    x["immo_sur_ca"]=df.immobilisations_corporelles/ca;x["annee"]=df.annee
    return pd.concat([x,pd.get_dummies(df[["secteur","type_comptes_resolu"]],dummy_na=True,dtype=float)],axis=1).fillna(0)


def main():
    df=pd.read_csv(SOURCE);x=make_x(df);y=df.is_cible_t_plus_1.to_numpy(float);cur=df.is_mad.to_numpy(float)
    delta=y-cur
    models={"Ridge_delta":make_pipeline(RobustScaler(),Ridge(alpha=30)),
            "Huber_delta":make_pipeline(RobustScaler(),HuberRegressor(epsilon=1.5,alpha=1,max_iter=5000)),
            "RandomForest_delta":RandomForestRegressor(n_estimators=600,min_samples_leaf=3,max_features=.8,random_state=42,n_jobs=-1),
            "ExtraTrees_delta":ExtraTreesRegressor(n_estimators=600,min_samples_leaf=3,max_features=.8,random_state=42,n_jobs=-1)}
    rows=[];preds=[]
    # Fenêtres annuelles 2016-2025, entraînées exclusivement sur les années antérieures.
    for year in range(2016,2026):
        train=df.annee_cible<year;test=df.annee_cible.eq(year)
        if train.sum()<30 or test.sum()<2:continue
        naive=cur[test]
        rows.append({"fenetre":year,"modele":"Naif_IS_t","n_train":train.sum(),"n_test":test.sum(),**metric(y[test],naive)})
        for idx,a,p in zip(df.index[test],y[test],naive):preds.append({"fenetre":year,"modele":"Naif_IS_t","index_source":idx,"societe":df.at[idx,"societe"],"observe":a,"predit":p,"erreur_absolue":abs(a-p)})
        lo,hi=np.quantile(delta[train],[.01,.99])
        for name,model in models.items():
            fitted=clone(model).fit(x.loc[train],delta[train]);pred=np.maximum(0,cur[test]+np.clip(fitted.predict(x.loc[test]),lo,hi))
            rows.append({"fenetre":year,"modele":name,"n_train":train.sum(),"n_test":test.sum(),**metric(y[test],pred)})
            for idx,a,p in zip(df.index[test],y[test],pred):preds.append({"fenetre":year,"modele":name,"index_source":idx,"societe":df.at[idx,"societe"],"observe":a,"predit":p,"erreur_absolue":abs(a-p)})
    detail=pd.DataFrame(rows);pred=pd.DataFrame(preds)
    ranking=pred.groupby("modele").agg(observations=("observe","size"),MAE_globale_MAD=("erreur_absolue","mean")).reset_index()
    folds=detail.groupby("modele").agg(MAE_moyenne_fenetres=("MAE_MAD","mean"),ecart_type_MAE=("MAE_MAD","std")).reset_index()
    ranking=ranking.merge(folds,on="modele");naive=ranking.loc[ranking.modele.eq("Naif_IS_t"),"MAE_globale_MAD"].iloc[0]
    ranking["gain_vs_naif_pct"]=100*(naive-ranking.MAE_globale_MAD)/naive;ranking=ranking.sort_values("MAE_globale_MAD")
    winners=detail.loc[detail.groupby("fenetre").MAE_MAD.idxmin(),["fenetre","modele","MAE_MAD"]]
    summary=pd.DataFrame({"indicateur":["Paires disponibles","Entreprises","Prévisions hors échantillon","Meilleur modèle global","MAE naïve (MAD)","Meilleure MAE (MAD)","Gain vs naïf (%)"],
                          "valeur":[len(df),df.societe.nunique(),pred[pred.modele.eq("Naif_IS_t")].shape[0],ranking.iloc[0].modele,naive,ranking.iloc[0].MAE_globale_MAD,ranking.iloc[0].gain_vs_naif_pct]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);ranking.to_excel(writer,sheet_name="Classement",index=False)
        detail.to_excel(writer,sheet_name="Par annee",index=False);winners.to_excel(writer,sheet_name="Gagnants",index=False);pred.to_excel(writer,sheet_name="Predictions",index=False)
    print(summary.to_string(index=False));print("\nClassement :");print(ranking.to_string(index=False));print("\nGagnants :");print(winners.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
