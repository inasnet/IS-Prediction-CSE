"""Produit la prévision nationale d'IS 2026 et un intervalle conformal prudent."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

MODEL_DATA=Path("data/output/resultats_is_global_indicateurs_cotes_v1.xlsx")
BACKTEST=Path("data/output/comparaison_references_temporelles_is_global.xlsx")
OUTPUT=Path("data/output/prevision_is_global_2026.xlsx")
FEATURES=["croissance_is_global_t_pct","mediane_croissance_is_mad",
          "mediane_croissance_resultat_avant_impot","mediane_croissance_chiffre_affaires",
          "part_beneficiaires_pct"]
EXOG=["mediane_croissance_is_mad","mediane_croissance_resultat_avant_impot"]


def conformal_radius(errors,alpha=.20):
    """Quantile split-conformal à 80 %, adapté au très petit échantillon test."""
    values=np.sort(np.asarray(errors));rank=int(np.ceil((len(values)+1)*(1-alpha)))
    return values[min(rank,len(values))-1]


def main():
    analytical=pd.read_excel(MODEL_DATA,sheet_name="Base analytique")
    indicators=pd.read_excel(MODEL_DATA,sheet_name="Indicateurs constants")
    annual=pd.read_excel(Path("data/output/base_modelisation_is_global_v1.xlsx"),sheet_name="IS global annuel")
    backtest=pd.read_excel(BACKTEST,sheet_name="Predictions")
    row2025=indicators[indicators.annee_variables.eq(2025)].copy()
    if len(row2025)!=1 or row2025[FEATURES[1:]].isna().any(axis=None):
        raise ValueError("Indicateurs 2025 incomplets ou non uniques.")
    is2025=annual.loc[annual.annee.eq(2025),"is_global_annuel_mad"].iloc[0]
    growth2025=annual.loc[annual.annee.eq(2025),"croissance_is_global_pct"].iloc[0]
    row2025["croissance_is_global_t_pct"]=growth2025

    train=analytical.dropna(subset=FEATURES+["delta_cible_mad"])
    ridge=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(train[FEATURES],train.delta_cible_mad/1e9)
    correction_ridge=ridge.predict(row2025[FEATURES])[0]
    lo,hi=np.quantile(train.delta_cible_mad/1e9,[.05,.95]);correction_ridge=np.clip(correction_ridge,lo,hi)
    pred_ridge=is2025/1e9+correction_ridge

    # ARX(1) réestimé sur toute l'histoire disponible.
    arx=train.copy();arx["delta_retardee"]=arx.delta_cible_mad.shift(1)/1e9;arx=arx.dropna(subset=["delta_retardee"])
    arx_features=["delta_retardee"]+EXOG
    arx_model=make_pipeline(RobustScaler(),Ridge(alpha=10)).fit(arx[arx_features],arx.delta_cible_mad/1e9)
    future=row2025[EXOG].copy();future.insert(0,"delta_retardee",train.delta_cible_mad.iloc[-1]/1e9)
    pred_arx=is2025/1e9+arx_model.predict(future[arx_features])[0]

    predictions={"Combine_Ridge":pred_ridge,"ARX1_cotees":pred_arx,"Naif":is2025/1e9}
    rows=[]
    for model,prediction in predictions.items():
        errors=backtest.loc[backtest.modele.eq(model),"erreur_absolue_mmdh"]
        radius=conformal_radius(errors,.20) if len(errors)>=8 else np.nan
        rows.append({"modele":model,"prevision_2026_mmdh":prediction,
                     "variation_vs_2025_mmdh":prediction-is2025/1e9,
                     "variation_vs_2025_pct":100*(prediction-is2025/1e9)/(is2025/1e9),
                     "borne_basse_80_mmdh":max(0,prediction-radius) if pd.notna(radius) else np.nan,
                     "borne_haute_80_mmdh":prediction+radius if pd.notna(radius) else np.nan,
                     "rayon_conformal_mmdh":radius,"erreurs_backtest":len(errors)})
    forecasts=pd.DataFrame(rows)
    selected=forecasts[forecasts.modele.eq("Combine_Ridge")].iloc[0]
    summary=pd.DataFrame({"indicateur":["IS global observé 2025 (MMDH)","Modèle principal",
                                         "Prévision centrale 2026 (MMDH)","Variation prévue (%)",
                                         "Intervalle prédictif 80 % (MMDH)","Nombre d'erreurs de calibration",
                                         "Statut"],
                          "valeur":[is2025/1e9,"Ridge combiné",selected.prevision_2026_mmdh,
                                    selected.variation_vs_2025_pct,
                                    f"[{selected.borne_basse_80_mmdh:.3f}; {selected.borne_haute_80_mmdh:.3f}]",
                                    int(selected.erreurs_backtest),"Prévision expérimentale hors échantillon"]})
    inputs=row2025[["annee_variables","entreprises_communes"]+FEATURES[1:]].copy()
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);forecasts.to_excel(writer,sheet_name="Comparaison modeles",index=False)
        inputs.to_excel(writer,sheet_name="Indicateurs 2025",index=False);backtest.to_excel(writer,sheet_name="Erreurs calibration",index=False)
    print(summary.to_string(index=False));print("\nComparaison :");print(forecasts.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
