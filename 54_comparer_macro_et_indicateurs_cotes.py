"""Compare historique, macroéconomie, sociétés cotées et modèle combiné."""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

BASE=Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx")
MACRO=Path("data/output/variables_macro_maroc_2005_2025.csv")
OUTPUT=Path("data/output/comparaison_macro_indicateurs_cotes.xlsx")
RNG=np.random.default_rng(42)


def main():
    data=pd.read_excel(BASE,sheet_name="Base analytique")
    macro=pd.read_csv(MACRO);macro["croissance_pib_nominal_pct"]=macro.pib_nominal_mad.pct_change()*100
    data=data.merge(macro,left_on="annee_variables",right_on="annee",how="left").drop(columns="annee")
    # Spécifications sobres et définies avant comparaison.
    specs={
        "Historique":["croissance_is_global_t_pct"],
        "Macro":["croissance_pib_nominal_pct","croissance_pib_reel_pct","inflation_ipc_pct"],
        "Cotees":["mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot",
                   "mediane_croissance_chiffre_affaires","part_beneficiaires_pct"],
        "Combine_parcimonieux":["croissance_is_global_t_pct","croissance_pib_nominal_pct",
                                 "mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot"],
        "Macro_plus_cotees":["croissance_pib_nominal_pct","croissance_pib_reel_pct","inflation_ipc_pct",
                              "mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot"],
    }
    rows=[]
    for name,features in specs.items():
        usable=data.dropna(subset=features+["delta_cible_mad","is_global_t_mad"])
        for year in range(2016,2026):
            train=usable.annee_cible<year;test=usable.annee_cible.eq(year)
            if train.sum()<8 or test.sum()!=1:continue
            model=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(
                usable.loc[train,features],usable.loc[train,"delta_cible_mad"]/1e9)
            correction=model.predict(usable.loc[test,features])[0]*1e9
            lo,hi=np.quantile(usable.loc[train,"delta_cible_mad"],[.05,.95]);correction=np.clip(correction,lo,hi)
            observed=usable.loc[test,"is_global_annuel_mad"].iloc[0];base=usable.loc[test,"is_global_t_mad"].iloc[0]
            pred=max(0,base+correction)
            rows.append({"specification":name,"annee_cible":year,"observe":observed,"predit":pred,
                         "erreur_absolue":abs(observed-pred),"nombre_variables":len(features),"n_train":train.sum()})
    pred=pd.DataFrame(rows);years=set.intersection(*[set(g.annee_cible) for _,g in pred.groupby("specification")])
    pred=pred[pred.annee_cible.isin(years)].copy()
    # Naïf ajouté sur les mêmes années.
    annual=pd.read_excel(Path("data/output/base_modelisation_is_global_v1.xlsx"),sheet_name="IS global annuel").set_index("annee")
    for year in sorted(years):
        observed=annual.loc[year,"is_global_annuel_mad"];base=annual.loc[year-1,"is_global_annuel_mad"]
        pred.loc[len(pred)]={"specification":"Naif","annee_cible":year,"observe":observed,"predit":base,
                            "erreur_absolue":abs(observed-base),"nombre_variables":0,"n_train":np.nan}
    ranking=pred.groupby("specification").agg(predictions=("annee_cible","size"),MAE_MMDH=("erreur_absolue",lambda x:x.mean()/1e9),
        RMSE_MMDH=("erreur_absolue",lambda x:np.sqrt(np.mean(x**2))/1e9)).reset_index().sort_values("MAE_MMDH")
    naive=ranking.loc[ranking.specification.eq("Naif"),"MAE_MMDH"].iloc[0]
    ranking["gain_vs_naif_pct"]=100*(naive-ranking.MAE_MMDH)/naive
    macro_err=pred[pred.specification.eq("Macro")].set_index("annee_cible").erreur_absolue
    combined_err=pred[pred.specification.eq("Macro_plus_cotees")].set_index("annee_cible").erreur_absolue
    diff=combined_err-macro_err
    try:stat,pvalue=wilcoxon(diff)
    except ValueError:stat,pvalue=np.nan,np.nan
    boot=np.array([RNG.choice(diff.to_numpy(),len(diff),replace=True).mean() for _ in range(20000)])/1e9
    summary=pd.DataFrame({"indicateur":["Années test communes","Meilleur modèle","MAE meilleur (MMDH)",
        "Gain meilleur vs naïf (%)","Gain macro+cotées vs macro (%)","p-value ajout des cotées",
        "IC95 différence macro+cotées - macro (MMDH)"],"valeur":[len(years),ranking.iloc[0].specification,
        ranking.iloc[0].MAE_MMDH,ranking.iloc[0].gain_vs_naif_pct,
        100*(macro_err.mean()-combined_err.mean())/macro_err.mean(),pvalue,
        f"[{np.quantile(boot,.025):.3f}; {np.quantile(boot,.975):.3f}]"]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);ranking.to_excel(writer,sheet_name="Classement",index=False)
        pred.to_excel(writer,sheet_name="Predictions",index=False);data.to_excel(writer,sheet_name="Base macro fusionnee",index=False)
    print(summary.to_string(index=False));print("\nClassement :");print(ranking.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
