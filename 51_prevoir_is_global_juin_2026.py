"""Prévoit le cumul d'IS à fin juin 2026 à partir de la saisonnalité historique."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

BASE=Path("data/output/base_modelisation_is_global_v1.xlsx")
ANNUAL_FORECAST=Path("data/output/prevision_is_global_2026.xlsx")
OUTPUT=Path("data/output/prevision_is_global_juin_2026.xlsx")


def conformal(errors,alpha=.20):
    values=np.sort(np.asarray(errors));rank=int(np.ceil((len(values)+1)*(1-alpha)))
    return values[min(rank,len(values))-1]


def main():
    semi=pd.read_excel(BASE,sheet_name="IS global semestriel")
    wide=semi.pivot(index="annee",columns="semestre",values="is_global_mmdh").dropna().reset_index()
    wide["ratio_juin_decembre"]=wide.S1/wide.S2
    wide["ratio_retarde"]=wide.ratio_juin_decembre.shift(1)
    wide["juin_retarde"]=wide.S1.shift(1)
    wide["croissance_annuelle_retardee"]=wide.S2.pct_change().shift(1)*100
    forecasts=[]
    # Backtest 2015-2025 : chaque prévision utilise seulement les années antérieures.
    for year in range(2015,2026):
        train=wide[wide.annee<year].dropna(subset=["ratio_retarde","croissance_annuelle_retardee"])
        test=wide[wide.annee.eq(year)]
        if len(train)<7 or len(test)!=1:continue
        history_ratio=train.ratio_juin_decembre
        candidates={
            "Ratio_moyen":test.S2.iloc[0]*history_ratio.mean(),
            "Ratio_median":test.S2.iloc[0]*history_ratio.median(),
            "Ratio_Ridge":test.S2.iloc[0]*make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(
                train[["ratio_retarde","croissance_annuelle_retardee"]],train.ratio_juin_decembre
            ).predict(test[["ratio_retarde","croissance_annuelle_retardee"]])[0],
            "Juin_naif":test.juin_retarde.iloc[0],
        }
        for model,pred in candidates.items():forecasts.append(
            {"annee":year,"modele":model,"observe_juin_mmdh":test.S1.iloc[0],"predit_juin_mmdh":pred,
             "erreur_absolue_mmdh":abs(test.S1.iloc[0]-pred)})
    backtest=pd.DataFrame(forecasts)
    ranking=backtest.groupby("modele").agg(predictions=("annee","size"),MAE_MMDH=("erreur_absolue_mmdh","mean"),
        RMSE_MMDH=("erreur_absolue_mmdh",lambda x:np.sqrt(np.mean(x**2)))).reset_index().sort_values("MAE_MMDH")
    best=ranking.iloc[0].modele

    annual=pd.read_excel(ANNUAL_FORECAST,sheet_name="Comparaison modeles")
    december_2026=annual.loc[annual.modele.eq("Combine_Ridge"),"prevision_2026_mmdh"].iloc[0]
    train=wide.copy();future_ratio_lag=train.ratio_juin_decembre.iloc[-1]
    growth_2025=(train.S2.iloc[-1]/train.S2.iloc[-2]-1)*100
    if best=="Ratio_Ridge":
        valid=train.dropna(subset=["ratio_retarde","croissance_annuelle_retardee"])
        model=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(
            valid[["ratio_retarde","croissance_annuelle_retardee"]],valid.ratio_juin_decembre)
        ratio=model.predict(pd.DataFrame({"ratio_retarde":[future_ratio_lag],
                                          "croissance_annuelle_retardee":[growth_2025]}))[0]
        prediction=december_2026*ratio
    elif best=="Ratio_moyen":ratio=train.ratio_juin_decembre.mean();prediction=december_2026*ratio
    elif best=="Ratio_median":ratio=train.ratio_juin_decembre.median();prediction=december_2026*ratio
    else:prediction=train.S1.iloc[-1];ratio=prediction/december_2026
    errors=backtest.loc[backtest.modele.eq(best),"erreur_absolue_mmdh"];radius=conformal(errors,.20)
    model_forecasts=[]
    for model in ranking.modele:
        if model=="Ratio_moyen":pred=december_2026*train.ratio_juin_decembre.mean()
        elif model=="Ratio_median":pred=december_2026*train.ratio_juin_decembre.median()
        elif model=="Juin_naif":pred=train.S1.iloc[-1]
        else:pred=prediction if best=="Ratio_Ridge" else np.nan
        model_forecasts.append({"modele":model,"prevision_juin_2026_mmdh":pred})
    summary=pd.DataFrame({"indicateur":["Modèle sélectionné","Prévision juin 2026 (MMDH)",
                                         "Prévision décembre 2026 (MMDH)","Ratio juin/décembre prévu (%)",
                                         "Intervalle juin à 80 % (MMDH)","Années de backtest"],
                          "valeur":[best,prediction,december_2026,ratio*100,
                                    f"[{max(0,prediction-radius):.3f}; {prediction+radius:.3f}]",len(errors)]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);ranking.to_excel(writer,sheet_name="Classement",index=False)
        backtest.to_excel(writer,sheet_name="Backtest",index=False);wide.to_excel(writer,sheet_name="Ratios historiques",index=False)
        pd.DataFrame(model_forecasts).to_excel(writer,sheet_name="Previsions modeles",index=False)
    print(summary.to_string(index=False));print("\nClassement :");print(ranking.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
