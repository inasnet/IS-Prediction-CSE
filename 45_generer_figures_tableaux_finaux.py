"""Génère les figures scientifiques et tableaux finaux du projet."""

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT=Path("data/output/figures_finales");OUT.mkdir(parents=True,exist_ok=True)
NF=Path("data/output/resultats_panel_non_financier_v27.xlsx")
BANK=Path("data/output/resultats_scenarios_bancaires_v30.xlsx")
ROBUST=Path("data/output/tests_robustesse_modeles_finaux.xlsx")
AUDIT=Path("data/output/audit_echantillon_structurel_v27.xlsx")
TABLES=Path("data/output/tableaux_finaux_publication.xlsx")
COLORS={"Naif_IS_t":"#59636e","Huber_delta":"#007f6d","Ridge_delta":"#3c78d8",
        "RandomForest_delta":"#e69138","ExtraTrees_delta":"#8e5ea2"}


def save(name):
    plt.tight_layout();plt.savefig(OUT/name,dpi=320,bbox_inches="tight");plt.close()


def main():
    nf_rank=pd.read_excel(NF,sheet_name="Classement");nf_year=pd.read_excel(NF,sheet_name="Par annee")
    bank_rank=pd.read_excel(BANK,sheet_name="Classement");bank_rank=bank_rank[bank_rank.scenario.eq("minimal")]
    bank_year=pd.read_excel(BANK,sheet_name="Par fenetre");bank_year=bank_year[bank_year.scenario.eq("minimal")]
    robustness=pd.read_excel(ROBUST,sheet_name="Tests robustesse")
    by_year=pd.read_excel(AUDIT,sheet_name="Par annee")

    # 1. Profondeur temporelle de l'échantillon structurel.
    plt.figure(figsize=(9,4.8));plt.bar(by_year.annee_cible,by_year.observations,color="#007f6d")
    plt.xlabel("Année cible");plt.ylabel("Nombre de paires");plt.title("Couverture temporelle de l'échantillon de modélisation")
    plt.grid(axis="y",alpha=.25);save("01_couverture_temporelle.png")

    # 2. Gains globaux comparés au naïf.
    compare=pd.concat([nf_rank.assign(sous_panel="Non financier"),bank_rank.assign(sous_panel="Banques")])
    pivot=compare.pivot(index="modele",columns="sous_panel",values="gain_vs_naif_pct").reindex(COLORS)
    ax=pivot.plot(kind="bar",figsize=(10,5),color=["#3c78d8","#007f6d"])
    ax.axhline(0,color="black",linewidth=.8);ax.set_ylabel("Gain de MAE face au naïf (%)")
    ax.set_xlabel("");ax.set_title("Performance hors échantillon par sous-panel");plt.xticks(rotation=25,ha="right")
    save("02_gains_modeles_par_sous_panel.png")

    # 3. Erreurs annuelles naïf-Huber pour les deux sous-panels.
    fig,axes=plt.subplots(2,1,figsize=(9,7),sharex=False)
    for ax,data,title in [(axes[0],nf_year,"Entreprises non financières"),(axes[1],bank_year,"Banques et financement")]:
        subset=data[data.modele.isin(["Naif_IS_t","Huber_delta"])]
        year_col="fenetre"
        for model in ["Naif_IS_t","Huber_delta"]:
            part=subset[subset.modele.eq(model)]
            ax.plot(part[year_col].astype(int),part.MAE_MAD/1e6,marker="o",label=model.replace("_delta",""),color=COLORS[model])
        ax.set_ylabel("MAE (millions MAD)");ax.set_title(title);ax.grid(alpha=.25);ax.legend()
    axes[1].set_xlabel("Année cible");save("03_mae_annuelle_naif_huber.png")

    # 4. Gains et intervalles bootstrap du scénario principal.
    principal=robustness[robustness.test_sensibilite.eq("Principal")].copy()
    center=principal.difference_moyenne_ML_moins_naif/1e6
    low=principal.IC95_bas_MAD/1e6;high=principal.IC95_haut_MAD/1e6
    plt.figure(figsize=(8,4.5));y=np.arange(len(principal))
    plt.errorbar(center,y,xerr=[center-low,high-center],fmt="o",color="#007f6d",capsize=5)
    plt.axvline(0,color="black",linewidth=1);plt.yticks(y,principal.sous_panel)
    plt.xlabel("Différence de MAE : Huber − naïf (millions MAD)")
    plt.title("Incertitude bootstrap groupée par entreprise");plt.grid(axis="x",alpha=.25)
    save("04_intervalles_bootstrap.png")

    final_table=pd.DataFrame([
        ["Non financier",239,63,145,"Naïf",nf_rank.loc[nf_rank.modele.eq("Naif_IS_t"),"MAE_globale_MAD"].iloc[0]/1e6,0],
        ["Banques et financement",86,12,57,"Huber hybride",bank_rank.loc[bank_rank.modele.eq("Huber_delta"),"MAE_globale_MAD"].iloc[0]/1e6,
         bank_rank.loc[bank_rank.modele.eq("Huber_delta"),"gain_vs_naif_pct"].iloc[0]],
    ],columns=["Sous-panel","Paires","Entreprises","Prévisions test","Modèle retenu","MAE (millions MAD)","Gain vs naïf (%)"])
    notes=pd.DataFrame({"élément":["Validation","Référence","Incertitude","Interprétation"],
                        "description":["Fenêtres temporelles; entraînement sur le passé uniquement","IS(t+1)=IS(t)",
                                       "Bootstrap par entreprise et test de Wilcoxon","Gain bancaire non significatif au seuil de 5 %"]})
    with pd.ExcelWriter(TABLES,engine="openpyxl") as writer:
        final_table.to_excel(writer,sheet_name="Resultats principaux",index=False)
        nf_rank.to_excel(writer,sheet_name="Non financier",index=False)
        bank_rank.to_excel(writer,sheet_name="Banques",index=False)
        robustness.to_excel(writer,sheet_name="Robustesse",index=False)
        notes.to_excel(writer,sheet_name="Notes methodologiques",index=False)
    print(final_table.to_string(index=False));print(f"\nFigures créées dans : {OUT}\nTableaux : {TABLES}")


if __name__=="__main__":main()
