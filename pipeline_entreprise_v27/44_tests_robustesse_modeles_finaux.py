"""Tests de robustesse et d'incertitude des modèles sectoriels finaux.

Le bootstrap rééchantillonne les entreprises, et non les lignes isolées, afin de
respecter la dépendance temporelle des observations d'une même société.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

NF=Path("data/output/resultats_panel_non_financier_v27.xlsx")
BANK=Path("data/output/resultats_scenarios_bancaires_v30.xlsx")
OUTPUT=Path("data/output/tests_robustesse_modeles_finaux.xlsx")
RNG=np.random.default_rng(42);N_BOOT=10000


def paired(predictions, model):
    subset=predictions[predictions.modele.isin(["Naif_IS_t",model])]
    wide=subset.pivot_table(index=["index_source","societe","fenetre"],columns="modele",values="erreur_absolue",aggfunc="first").dropna().reset_index()
    wide["difference_ML_moins_naif"]=wide[model]-wide["Naif_IS_t"]
    return wide


def bootstrap_company(wide):
    companies=wide.societe.unique();values=[]
    groups={c:wide.loc[wide.societe.eq(c),"difference_ML_moins_naif"].to_numpy() for c in companies}
    for _ in range(N_BOOT):
        selected=RNG.choice(companies,size=len(companies),replace=True)
        sample=np.concatenate([groups[c] for c in selected]);values.append(sample.mean())
    low,high=np.quantile(values,[.025,.975]);return np.mean(values),low,high


def analyze(name,pred,model):
    wide=paired(pred,model);rows=[]
    cases={"Principal":np.ones(len(wide),dtype=bool),
           "Sans 2020-2021":~wide.fenetre.astype(int).isin([2020,2021]),
           "Sans 1% erreurs extrêmes":wide.Naif_IS_t.le(wide.Naif_IS_t.quantile(.99))}
    for label,mask in cases.items():
        part=wide.loc[mask].copy();naive=part.Naif_IS_t.mean();ml=part[model].mean();diff=part.difference_ML_moins_naif
        try: statistic,pvalue=wilcoxon(diff,alternative="two-sided")
        except ValueError: statistic,pvalue=np.nan,np.nan
        boot_mean,low,high=bootstrap_company(part)
        rows.append({"sous_panel":name,"test_sensibilite":label,"modele":model,"observations":len(part),
                     "entreprises":part.societe.nunique(),"MAE_naive_MAD":naive,"MAE_ML_MAD":ml,
                     "gain_ML_pct":100*(naive-ml)/naive,"difference_moyenne_ML_moins_naif":diff.mean(),
                     "bootstrap_difference_moyenne":boot_mean,"IC95_bas_MAD":low,"IC95_haut_MAD":high,
                     "wilcoxon_statistique":statistic,"wilcoxon_p_value":pvalue,
                     "amelioration_significative_5pct":bool(high<0 and pvalue<.05)})
    return pd.DataFrame(rows),wide


def main():
    nf=pd.read_excel(NF,sheet_name="Predictions")
    bank=pd.read_excel(BANK,sheet_name="Predictions");bank=bank[bank.scenario.eq("minimal")]
    nf_results,nf_pairs=analyze("Non financier",nf,"Huber_delta")
    bank_results,bank_pairs=analyze("Banques et financement",bank,"Huber_delta")
    results=pd.concat([nf_results,bank_results],ignore_index=True)
    principal=results[results.test_sensibilite.eq("Principal")]
    interpretation=[]
    for row in principal.itertuples(index=False):
        if row.amelioration_significative_5pct: conclusion="Amélioration statistiquement étayée"
        elif row.gain_ML_pct>0: conclusion="Amélioration ponctuelle, incertitude compatible avec zéro"
        else: conclusion="Aucune amélioration moyenne"
        interpretation.append({"sous_panel":row.sous_panel,"gain_pct":row.gain_ML_pct,
                               "IC95_difference_MAD":f"[{row.IC95_bas_MAD:,.0f}; {row.IC95_haut_MAD:,.0f}]",
                               "p_value_wilcoxon":row.wilcoxon_p_value,"conclusion":conclusion})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        pd.DataFrame(interpretation).to_excel(writer,sheet_name="Resume",index=False)
        results.to_excel(writer,sheet_name="Tests robustesse",index=False)
        nf_pairs.to_excel(writer,sheet_name="Erreurs non financier",index=False)
        bank_pairs.to_excel(writer,sheet_name="Erreurs banques",index=False)
    print(pd.DataFrame(interpretation).to_string(index=False));print("\nSensibilités :");print(results.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
