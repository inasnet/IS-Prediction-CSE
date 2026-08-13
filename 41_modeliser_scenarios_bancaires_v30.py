"""Évalue des scénarios bancaires emboîtés avec découpage temporel strict."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

SOURCE = Path("data/output/panel_financier_enrichi_v30.csv")
OUTPUT = Path("data/output/resultats_scenarios_bancaires_v30.xlsx")
SCENARIOS = {
    "minimal": ["is_mad", "resultat_net"],
    "pnb": ["is_mad", "resultat_net", "produit_net_bancaire"],
    "pnb_credit_depot": ["is_mad", "resultat_net", "produit_net_bancaire",
                         "credits_clientele", "depots_clientele"],
    "complet": ["is_mad", "resultat_net", "produit_net_bancaire",
                "credits_clientele", "depots_clientele", "cout_du_risque"],
}


def metrics(y, pred):
    den = abs(y)+abs(pred)
    return {"MAE_MAD": mean_absolute_error(y,pred), "RMSE_MAD": mean_squared_error(y,pred)**.5,
            "sMAPE_pct": np.mean(np.where(den==0,0,2*abs(y-pred)/den))*100,
            "R2": r2_score(y,pred) if len(y)>1 else np.nan}


def features(frame, columns):
    x = pd.DataFrame(index=frame.index)
    for col in columns:
        x[f"log_{col}"] = np.sign(frame[col])*np.log1p(abs(frame[col]))
    x["annee"] = frame.annee
    cats = pd.get_dummies(frame[["societe","type_comptes_resolu"]], dtype=float)
    return pd.concat([x,cats],axis=1)


def main():
    panel = pd.read_csv(SOURCE); rows=[]; predictions=[]; coverage=[]
    models = {
        "Ridge_delta": make_pipeline(RobustScaler(), Ridge(alpha=30)),
        "Huber_delta": make_pipeline(RobustScaler(), HuberRegressor(epsilon=1.5,alpha=1,max_iter=5000)),
        "RandomForest_delta": RandomForestRegressor(n_estimators=600,min_samples_leaf=2,max_features=.8,random_state=42,n_jobs=-1),
        "ExtraTrees_delta": ExtraTreesRegressor(n_estimators=600,min_samples_leaf=2,max_features=.8,random_state=42,n_jobs=-1),
    }
    for scenario, variables in SCENARIOS.items():
        data = panel.dropna(subset=variables+["is_cible_t_plus_1"]).copy()
        coverage.append({"scenario":scenario,"observations":len(data),"entreprises":data.societe.nunique(),
                         "annee_min":data.annee_cible.min() if len(data) else np.nan,
                         "annee_max":data.annee_cible.max() if len(data) else np.nan,
                         "statut":"évaluable" if len(data)>=30 else "insuffisant pour ML"})
        if len(data)<30: continue
        x=features(data,variables); y=data.is_cible_t_plus_1.to_numpy(float); current=data.is_mad.to_numpy(float)
        delta=y-current
        # Fenêtres d'un an : apprentissage sur tout le passé, test uniquement futur.
        for year in sorted(data.annee_cible.unique()):
            train=data.annee_cible<year; test=data.annee_cible.eq(year)
            if train.sum()<25 or test.sum()<2: continue
            fold=str(int(year)); pred=current[test]
            rows.append({"scenario":scenario,"fenetre":fold,"modele":"Naif_IS_t",
                         "n_train":train.sum(),"n_test":test.sum(),**metrics(y[test],pred)})
            for idx,a,p in zip(data.index[test],y[test],pred): predictions.append(
                {"scenario":scenario,"fenetre":fold,"modele":"Naif_IS_t","index_source":idx,
                 "societe":data.at[idx,"societe"],"observe":a,"predit":p,"erreur_absolue":abs(a-p)})
            low,high=np.quantile(delta[train],[.01,.99])
            for name,model in models.items():
                fitted=clone(model).fit(x.loc[train],delta[train]); correction=np.clip(fitted.predict(x.loc[test]),low,high)
                pred=np.maximum(0,current[test]+correction)
                rows.append({"scenario":scenario,"fenetre":fold,"modele":name,
                             "n_train":train.sum(),"n_test":test.sum(),**metrics(y[test],pred)})
                for idx,a,p in zip(data.index[test],y[test],pred): predictions.append(
                    {"scenario":scenario,"fenetre":fold,"modele":name,"index_source":idx,
                     "societe":data.at[idx,"societe"],"observe":a,"predit":p,"erreur_absolue":abs(a-p)})
    detail=pd.DataFrame(rows); preds=pd.DataFrame(predictions); coverage=pd.DataFrame(coverage)
    if len(preds):
        aggregate=preds.groupby(["scenario","modele"]).agg(
            observations=("observe","size"),MAE_globale_MAD=("erreur_absolue","mean")).reset_index()
        naive=aggregate[aggregate.modele.eq("Naif_IS_t")][["scenario","MAE_globale_MAD"]].rename(columns={"MAE_globale_MAD":"MAE_naive_MAD"})
        aggregate=aggregate.merge(naive,on="scenario"); aggregate["gain_vs_naif_pct"]=100*(aggregate.MAE_naive_MAD-aggregate.MAE_globale_MAD)/aggregate.MAE_naive_MAD
        aggregate=aggregate.sort_values(["scenario","MAE_globale_MAD"])
    else: aggregate=pd.DataFrame()
    summary=pd.DataFrame({"indicateur":["Scénarios définis","Scénarios évaluables","Règle de validation"],
                          "valeur":[len(SCENARIOS),(coverage.statut=="évaluable").sum(),"fenêtres annuelles futures"]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        summary.to_excel(writer,sheet_name="Resume",index=False);coverage.to_excel(writer,sheet_name="Couverture",index=False)
        aggregate.to_excel(writer,sheet_name="Classement",index=False);detail.to_excel(writer,sheet_name="Par fenetre",index=False)
        preds.to_excel(writer,sheet_name="Predictions",index=False)
    print(summary.to_string(index=False));print("\nCouverture :");print(coverage.to_string(index=False))
    print("\nClassement :");print(aggregate.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
