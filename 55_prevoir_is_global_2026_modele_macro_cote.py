"""Prévision 2026 avec le modèle final parcimonieux macro + sociétés cotées."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

COMPARISON=Path("data/output/comparaison_macro_indicateurs_cotes.xlsx")
GLOBAL=Path("data/output/base_modelisation_is_global_v1.xlsx")
JUNE_OLD=Path("data/output/prevision_is_global_juin_2026.xlsx")
OUTPUT=Path("data/output/previsions_finales_is_global_2026_v2.xlsx")
FEATURES=["croissance_is_global_t_pct","croissance_pib_nominal_pct",
          "mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot"]


def conformal(errors,alpha=.20):
    values=np.sort(np.asarray(errors));rank=int(np.ceil((len(values)+1)*(1-alpha)))
    return values[min(rank,len(values))-1]


def main():
    data=pd.read_excel(COMPARISON,sheet_name="Base macro fusionnee")
    train=data.dropna(subset=FEATURES+["delta_cible_mad"])
    indicators=pd.read_excel(Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx"),sheet_name="Indicateurs constants")
    macro=pd.read_csv(Path("data/output/variables_macro_maroc_2005_2025.csv"))
    macro["croissance_pib_nominal_pct"]=macro.pib_nominal_mad.pct_change()*100
    annual=pd.read_excel(GLOBAL,sheet_name="IS global annuel")
    is2025=annual.loc[annual.annee.eq(2025),"is_global_annuel_mad"].iloc[0]
    growth_is2025=annual.loc[annual.annee.eq(2025),"croissance_is_global_pct"].iloc[0]
    quoted=indicators[indicators.annee_variables.eq(2025)].iloc[0]
    macro2025=macro[macro.annee.eq(2025)].iloc[0]
    future=pd.DataFrame([{"croissance_is_global_t_pct":growth_is2025,
        "croissance_pib_nominal_pct":macro2025.croissance_pib_nominal_pct,
        "mediane_croissance_is_mad":quoted.mediane_croissance_is_mad,
        "mediane_croissance_resultat_avant_impot":quoted.mediane_croissance_resultat_avant_impot}])
    model=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(train[FEATURES],train.delta_cible_mad/1e9)
    correction=model.predict(future[FEATURES])[0]
    lo,hi=np.quantile(train.delta_cible_mad/1e9,[.05,.95]);correction=np.clip(correction,lo,hi)
    annual_prediction=is2025/1e9+correction

    backtest=pd.read_excel(COMPARISON,sheet_name="Predictions")
    errors=backtest.loc[backtest.specification.eq("Combine_parcimonieux"),"erreur_absolue"]/1e9
    radius=conformal(errors,.20)
    # Le meilleur modèle semestriel avait prévu un ratio de 57,693083 %.
    june_summary=pd.read_excel(JUNE_OLD,sheet_name="Resume")
    ratio=float(june_summary.loc[june_summary.indicateur.eq("Ratio juin/décembre prévu (%)"),"valeur"].iloc[0])/100
    june_prediction=annual_prediction*ratio
    june_backtest=pd.read_excel(JUNE_OLD,sheet_name="Backtest")
    june_errors=june_backtest.loc[june_backtest.modele.eq("Ratio_Ridge"),"erreur_absolue_mmdh"]
    june_radius=conformal(june_errors,.20)
    forecasts=pd.DataFrame([
        {"echeance":"Juin 2026","prevision_mmdh":june_prediction,
         "borne_basse_80_mmdh":max(0,june_prediction-june_radius),"borne_haute_80_mmdh":june_prediction+june_radius,
         "modele":"Ratio Ridge appliqué à la prévision annuelle V2"},
        {"echeance":"Décembre 2026","prevision_mmdh":annual_prediction,
         "borne_basse_80_mmdh":max(0,annual_prediction-radius),"borne_haute_80_mmdh":annual_prediction+radius,
         "modele":"Ridge combiné parcimonieux macro + cotées"},
    ])
    summary=pd.DataFrame({"indicateur":["IS observé 2025 (MMDH)","Prévision annuelle 2026 (MMDH)",
        "Croissance annuelle prévue (%)","Intervalle annuel 80 % (MMDH)","Prévision juin 2026 (MMDH)",
        "Intervalle juin 80 % (MMDH)","Observations annuelles de calibration"],"valeur":[is2025/1e9,
        annual_prediction,100*(annual_prediction-is2025/1e9)/(is2025/1e9),
        f"[{max(0,annual_prediction-radius):.3f}; {annual_prediction+radius:.3f}]",june_prediction,
        f"[{max(0,june_prediction-june_radius):.3f}; {june_prediction+june_radius:.3f}]",len(errors)]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);forecasts.to_excel(writer,sheet_name="Previsions",index=False)
        future.to_excel(writer,sheet_name="Variables 2025",index=False);backtest.to_excel(writer,sheet_name="Backtest annuel",index=False)
    print(summary.to_string(index=False));print("\nPrévisions :");print(forecasts.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
