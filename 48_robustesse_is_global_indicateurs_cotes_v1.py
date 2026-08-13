"""Contrôle la robustesse du modèle combiné de prévision de l'IS global."""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

SOURCE=Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx")
OUTPUT=Path("data/output/robustesse_is_global_indicateurs_cotes_v1.xlsx")
RNG=np.random.default_rng(42);BOOT=20000
QUOTED=["mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot",
        "mediane_croissance_chiffre_affaires","part_beneficiaires_pct"]
HISTORY="croissance_is_global_t_pct"


def rolling_predictions(data,features):
    usable=data.dropna(subset=features+["delta_cible_mad","is_global_t_mad"]).copy();rows=[]
    for year in range(2016,2026):
        train=usable.annee_cible<year;test=usable.annee_cible.eq(year)
        if train.sum()<8 or test.sum()!=1:continue
        model=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(
            usable.loc[train,features],usable.loc[train,"delta_cible_mad"]/1e9)
        correction=model.predict(usable.loc[test,features])[0]*1e9
        lo,hi=np.quantile(usable.loc[train,"delta_cible_mad"],[.05,.95]);correction=np.clip(correction,lo,hi)
        observed=usable.loc[test,"is_global_annuel_mad"].iloc[0];naive=usable.loc[test,"is_global_t_mad"].iloc[0]
        pred=max(0,naive+correction)
        rows.append({"annee_cible":year,"observe":observed,"prediction":pred,
                     "erreur_modele":abs(observed-pred),"prediction_naive":naive,
                     "erreur_naive":abs(observed-naive),"n_train":int(train.sum()),"nombre_variables":len(features)})
    return pd.DataFrame(rows)


def compare(pred,label):
    diff=pred.erreur_modele-pred.erreur_naive
    samples=[]
    for _ in range(BOOT):samples.append(RNG.choice(diff.to_numpy(),size=len(diff),replace=True).mean())
    low,high=np.quantile(samples,[.025,.975])
    try:stat,p=wilcoxon(diff)
    except ValueError:stat,p=np.nan,np.nan
    naive=pred.erreur_naive.mean();model=pred.erreur_modele.mean()
    return {"specification":label,"observations":len(pred),"MAE_modele_MMDH":model/1e9,
            "MAE_naive_MMDH":naive/1e9,"gain_vs_naif_pct":100*(naive-model)/naive,
            "difference_MAE_MMDH":diff.mean()/1e9,"IC95_bas_MMDH":low/1e9,"IC95_haut_MMDH":high/1e9,
            "wilcoxon_p_value":p,"significatif_5pct":bool(high<0 and p<.05)}


def main():
    data=pd.read_excel(SOURCE,sheet_name="Base analytique")
    specifications={"Complet":[HISTORY]+QUOTED,"Sans croissance IS cotées":[HISTORY]+QUOTED[1:],
                    "Sans croissance RCAI":[HISTORY,QUOTED[0],QUOTED[2],QUOTED[3]],
                    "Sans croissance CA":[HISTORY,QUOTED[0],QUOTED[1],QUOTED[3]],
                    "Sans part bénéficiaires":[HISTORY]+QUOTED[:3],
                    "Cotées sans historique":QUOTED}
    results=[];all_predictions=[]
    for label,features in specifications.items():
        pred=rolling_predictions(data,features);pred["specification"]=label;all_predictions.append(pred)
        results.append(compare(pred,label))
        if label=="Complet":
            results.append(compare(pred[~pred.annee_cible.isin([2020,2021])],"Complet - sans 2020-2021"))
            results.append(compare(pred[~pred.annee_cible.isin([2022,2025])],"Complet - sans deux plus grands chocs"))
    results=pd.DataFrame(results);predictions=pd.concat(all_predictions,ignore_index=True)
    complete=predictions[predictions.specification.eq("Complet")].copy()
    complete["gain_absolu_MMDH"]=(complete.erreur_naive-complete.erreur_modele)/1e9
    summary=pd.DataFrame({"indicateur":["Gain principal (%)","IC95 différence MAE (MMDH)","p-value Wilcoxon",
                                         "Ablations conservant un gain positif","Conclusion"],
                          "valeur":[results.iloc[0].gain_vs_naif_pct,
                                    f"[{results.iloc[0].IC95_bas_MMDH:.3f}; {results.iloc[0].IC95_haut_MMDH:.3f}]",
                                    results.iloc[0].wilcoxon_p_value,
                                    int((results.iloc[1:6].gain_vs_naif_pct>0).sum()),
                                    ("Amélioration statistiquement étayée sur les dix années testées"
                                     if results.iloc[0].significatif_5pct else
                                     "Prometteur mais non concluant si l'intervalle contient zéro")]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);results.to_excel(writer,sheet_name="Tests",index=False)
        complete.to_excel(writer,sheet_name="Erreurs annuelles",index=False);predictions.to_excel(writer,sheet_name="Toutes predictions",index=False)
    print(summary.to_string(index=False));print("\nTests :");print(results.to_string(index=False));print("\nErreurs annuelles :");
    print(complete[["annee_cible","erreur_modele","erreur_naive","gain_absolu_MMDH"]].to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
