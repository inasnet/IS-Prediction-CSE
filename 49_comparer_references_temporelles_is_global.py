"""Compare Ridge coté à des références temporelles fortes sur 2016--2025."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

SOURCE=Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx")
OUTPUT=Path("data/output/comparaison_references_temporelles_is_global.xlsx")
FEATURES=["croissance_is_global_t_pct","mediane_croissance_is_mad",
          "mediane_croissance_resultat_avant_impot","mediane_croissance_chiffre_affaires",
          "part_beneficiaires_pct"]


def main():
    data=pd.read_excel(SOURCE,sheet_name="Base analytique").sort_values("annee_cible")
    rows=[]
    for year in range(2016,2026):
        train=data[data.annee_cible<year].dropna(subset=["is_global_annuel_mad"])
        test=data[data.annee_cible.eq(year)].dropna(subset=FEATURES+["is_global_annuel_mad","is_global_t_mad"])
        if len(train)<8 or len(test)!=1:continue
        observed=test.is_global_annuel_mad.iloc[0];current=test.is_global_t_mad.iloc[0]
        target_history=train.is_global_annuel_mad.to_numpy()/1e9
        years_history=train.annee_cible.to_numpy().reshape(-1,1)
        candidates={"Naif":current/1e9}
        growth=pd.Series(target_history).pct_change().dropna()
        candidates["Croissance_moyenne"]=target_history[-1]*(1+growth.mean())
        candidates["Croissance_mediane"]=target_history[-1]*(1+growth.median())
        candidates["Derive"]=target_history[-1]+(target_history[-1]-target_history[0])/(len(target_history)-1)
        candidates["Tendance_lineaire"]=LinearRegression().fit(years_history,target_history).predict([[year]])[0]
        # AR(1) avec constante : équivalent sobre à un ARIMA(1,0,0).
        if len(target_history)>=3:
            ar1=LinearRegression().fit(target_history[:-1].reshape(-1,1),target_history[1:])
            candidates["AR1_OLS"]=ar1.predict([[target_history[-1]]])[0]
        # Même spécification Ridge que le modèle principal, cible en variation.
        usable=train.dropna(subset=FEATURES+["delta_cible_mad"])
        if len(usable)>=8:
            ridge=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(usable[FEATURES],usable.delta_cible_mad/1e9)
            correction=ridge.predict(test[FEATURES])[0]
            lo,hi=np.quantile(usable.delta_cible_mad/1e9,[.05,.95]);correction=np.clip(correction,lo,hi)
            candidates["Combine_Ridge"]=current/1e9+correction
        # ARX(1) : variation retardée et seulement deux signaux cotés. Cette
        # formulation est l'alternative reproductible à ARIMAX dans ce contexte.
        exog_cols=["mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot"]
        arimax_train=train.dropna(subset=exog_cols+["delta_cible_mad"])
        if len(arimax_train)>=8:
            arx=arimax_train.copy()
            arx["delta_retardee"]=arx.delta_cible_mad.shift(1)/1e9
            arx=arx.dropna(subset=["delta_retardee"])
            if len(arx)>=7:
                arx_features=["delta_retardee"]+exog_cols
                fitted=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(
                    arx[arx_features],arx.delta_cible_mad/1e9)
                last_delta=arimax_train.delta_cible_mad.iloc[-1]/1e9
                future=test[exog_cols].copy();future.insert(0,"delta_retardee",last_delta)
                candidates["ARX1_cotees"]=current/1e9+fitted.predict(future[arx_features])[0]
        for model,pred in candidates.items():
            if pd.isna(pred):continue
            rows.append({"annee_cible":year,"modele":model,"observe_mmdh":observed/1e9,
                         "predit_mmdh":max(0,pred),"erreur_absolue_mmdh":abs(observed/1e9-max(0,pred)),
                         "n_train":len(train)})
    pred=pd.DataFrame(rows)
    counts=pred.groupby("modele").annee_cible.nunique();eligible=counts[counts.eq(10)].index
    ranking=pred[pred.modele.isin(eligible)].groupby("modele").agg(
        predictions=("annee_cible","size"),MAE_MMDH=("erreur_absolue_mmdh","mean"),
        RMSE_MMDH=("erreur_absolue_mmdh",lambda x:np.sqrt(np.mean(x**2)))).reset_index().sort_values("MAE_MMDH")
    naive=ranking.loc[ranking.modele.eq("Naif"),"MAE_MMDH"].iloc[0]
    ranking["gain_vs_naif_pct"]=100*(naive-ranking.MAE_MMDH)/naive
    summary=pd.DataFrame({"indicateur":["Période test","Nombre d'années communes","Meilleur modèle",
                                         "MAE meilleur (MMDH)","MAE naïve (MMDH)","Gain (%)"],
                          "valeur":["2016-2025",10,ranking.iloc[0].modele,ranking.iloc[0].MAE_MMDH,naive,
                                    ranking.iloc[0].gain_vs_naif_pct]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);ranking.to_excel(writer,sheet_name="Classement",index=False)
        pred.to_excel(writer,sheet_name="Predictions",index=False)
    print(summary.to_string(index=False));print("\nClassement :");print(ranking.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
