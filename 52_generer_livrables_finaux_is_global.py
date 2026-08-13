"""Génère les livrables graphiques et tabulaires du modèle national d'IS."""

from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

ROOT=Path("data/output")
FIGURES=ROOT/"figures_is_global";FIGURES.mkdir(parents=True,exist_ok=True)
MODEL=ROOT/"resultats_is_global_indicateurs_cotes_v1.xlsx"
REFERENCES=ROOT/"comparaison_references_temporelles_is_global.xlsx"
ROBUST=ROOT/"robustesse_is_global_indicateurs_cotes_v1.xlsx"
FORECAST=ROOT/"prevision_is_global_2026.xlsx"
JUNE=ROOT/"prevision_is_global_juin_2026.xlsx"
OUTPUT=ROOT/"synthese_finale_is_global.xlsx"


def save(name):
    plt.tight_layout();plt.savefig(FIGURES/name,dpi=320,bbox_inches="tight");plt.close()


def main():
    pred=pd.read_excel(MODEL,sheet_name="Predictions")
    ridge=pred[(pred.famille.eq("Combine"))&pred.modele.eq("Ridge")].copy()
    naive=pred[(pred.famille.eq("Reference"))&pred.modele.eq("Naif")].copy()
    comparison=ridge.merge(naive,on="annee_cible",suffixes=("_ridge","_naif"))
    ranking=pd.read_excel(REFERENCES,sheet_name="Classement")
    robust=pd.read_excel(ROBUST,sheet_name="Tests")
    annual=pd.read_excel(FORECAST,sheet_name="Comparaison modeles")
    june=pd.read_excel(JUNE,sheet_name="Resume")

    plt.figure(figsize=(9,5))
    plt.plot(comparison.annee_cible,comparison.observe_ridge/1e9,"o-",label="Observé",color="#222222")
    plt.plot(comparison.annee_cible,comparison.predit_ridge/1e9,"o-",label="Ridge combiné",color="#007f6d")
    plt.plot(comparison.annee_cible,comparison.predit_naif/1e9,"o--",label="Naïf",color="#777777")
    plt.ylabel("IS global annuel (MMDH)");plt.xlabel("Année");plt.title("Prévisions hors échantillon de l'IS global")
    plt.grid(alpha=.25);plt.legend();save("01_observe_vs_predit_2016_2025.png")

    ordered=ranking.sort_values("MAE_MMDH",ascending=True)
    plt.figure(figsize=(9,5));colors=["#007f6d" if x=="Combine_Ridge" else "#8090a0" for x in ordered.modele]
    plt.barh(ordered.modele,ordered.MAE_MMDH,color=colors);plt.xlabel("MAE (MMDH)")
    plt.title("Comparaison des modèles sur 2016–2025");plt.grid(axis="x",alpha=.25)
    save("02_comparaison_mae_modeles.png")

    comparison["gain_mmdh"]=(comparison.erreur_absolue_naif-comparison.erreur_absolue_ridge)/1e9
    plt.figure(figsize=(9,4.8));plt.bar(comparison.annee_cible,comparison.gain_mmdh,
        color=["#007f6d" if x>=0 else "#c84c4c" for x in comparison.gain_mmdh])
    plt.axhline(0,color="black",linewidth=.8);plt.ylabel("Réduction d'erreur face au naïf (MMDH)")
    plt.xlabel("Année");plt.title("Apport annuel des indicateurs des sociétés cotées");plt.grid(axis="y",alpha=.25)
    save("03_gain_annuel_vs_naif.png")

    forecasts=pd.DataFrame([
        {"échéance":"Juin 2026","prévision_mmdh":float(june.loc[june.indicateur.eq("Prévision juin 2026 (MMDH)"),"valeur"].iloc[0]),
         "nature":"Cumul semestriel secondaire"},
        {"échéance":"Décembre 2026","prévision_mmdh":annual.loc[annual.modele.eq("Combine_Ridge"),"prevision_2026_mmdh"].iloc[0],
         "nature":"Cumul annuel principal"},
    ])
    methodology=pd.DataFrame({"élément":["Cible principale","Rôle des sociétés cotées","Spécification principale",
        "Validation","Résultat principal","Limite majeure"],"description":[
        "Recettes nationales cumulées d'IS à décembre","Indicateurs avancés, sans extrapolation représentative",
        "Ridge sur variation de l'IS global et quatre indicateurs cotés à périmètre constant",
        "Fenêtre croissante; années 2016–2025 strictement hors échantillon",
        "MAE 3,73 MMDH; gain de 43,17 % face au naïf",
        "Dix années de test seulement; prévision expérimentale"]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        forecasts.to_excel(writer,sheet_name="Previsions 2026",index=False)
        ranking.to_excel(writer,sheet_name="Comparaison modeles",index=False)
        robust.to_excel(writer,sheet_name="Robustesse",index=False)
        comparison.to_excel(writer,sheet_name="Backtest annuel",index=False)
        methodology.to_excel(writer,sheet_name="Methodologie",index=False)
    print(forecasts.to_string(index=False));print(f"\nFigures : {FIGURES}\nSynthèse : {OUTPUT}")


if __name__=="__main__":main()
