"""Consolide les résultats finaux non financiers et bancaires."""

from pathlib import Path
import pandas as pd

NON_FIN=Path("data/output/resultats_panel_non_financier_v27.xlsx")
BANK=Path("data/output/resultats_scenarios_bancaires_v30.xlsx")
OUTPUT=Path("data/output/synthese_finale_modelisation_sectorielle.xlsx")


def main():
    nf=pd.read_excel(NON_FIN,sheet_name="Classement")
    bank=pd.read_excel(BANK,sheet_name="Classement");bank=bank[bank.scenario.eq("minimal")].copy()
    nf_naive=nf[nf.modele.eq("Naif_IS_t")].iloc[0];nf_best=nf.iloc[0]
    b_naive=bank[bank.modele.eq("Naif_IS_t")].iloc[0];b_best=bank.sort_values("MAE_globale_MAD").iloc[0]
    comparison=pd.DataFrame([
        {"sous_panel":"Non financier","paires_base":239,"entreprises":63,"previsions_hors_echantillon":int(nf_naive.observations),
         "modele_retenu":nf_best.modele,"MAE_naive_MAD":nf_naive.MAE_globale_MAD,"MAE_modele_MAD":nf_best.MAE_globale_MAD,
         "gain_vs_naif_pct":nf_best.gain_vs_naif_pct,"conclusion":"Le naïf reste la meilleure prévision globale"},
        {"sous_panel":"Banques et financement","paires_base":86,"entreprises":12,"previsions_hors_echantillon":int(b_naive.observations),
         "modele_retenu":b_best.modele,"MAE_naive_MAD":b_naive.MAE_globale_MAD,"MAE_modele_MAD":b_best.MAE_globale_MAD,
         "gain_vs_naif_pct":b_best.gain_vs_naif_pct,"conclusion":"Huber hybride améliore légèrement le naïf"},
    ])
    principles=pd.DataFrame({"element":["Architecture finale","Validation","Critère principal","Résultat central","Extension bancaire"],
                             "description":["Deux modèles séparés selon la nature comptable",
                                            "Fenêtres annuelles, apprentissage sur le passé uniquement","MAE hors échantillon",
                                            "La persistance de l'IS est une référence très forte",
                                            "PNB/crédits/dépôts/coût du risque encore exploratoires faute de volume"]})
    with pd.ExcelWriter(OUTPUT,engine="openpyxl") as writer:
        comparison.to_excel(writer,sheet_name="Comparaison finale",index=False)
        principles.to_excel(writer,sheet_name="Interpretation",index=False)
        nf.to_excel(writer,sheet_name="Classement non financier",index=False)
        bank.to_excel(writer,sheet_name="Classement bancaire",index=False)
    print(comparison.to_string(index=False));print(f"\nCréé : {OUTPUT}")


if __name__=="__main__":main()
