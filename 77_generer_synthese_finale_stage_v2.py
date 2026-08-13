"""Synthèse finale consolidée de TOUS les chantiers testés (v1 + ceux du 13 août).

Étend 77_v1 (4 chantiers) avec les 9 pistes supplémentaires testées ensuite :
Transfer Learning par embeddings de texte (3 variantes), lags/croissance
firme, tuning d'hyperparamètre par validation croisée imbriquée, SARIMAX sur
flux mensuels, indicateur de régime fiscal, Transfer Learning sectoriel sur
un secteur volatil (Mines), nowcast généralisé à tous les mois, intervalle de
confiance calibré, et prédiction de la direction (hausse/baisse) plutôt que
de l'ampleur.

Chaque résultat est repris tel quel depuis son script source -- ce script
agrège et met en regard, il ne recalcule rien.
"""

from pathlib import Path

import pandas as pd

OUTPUT = Path("data/output/synthese_finale_stage_v2.xlsx")


def main() -> None:
    resume = pd.DataFrame(
        {
            "chantier": [
                "1. Nowcast juin->décembre (série longue, 17 ans)",
                "2. Transfer Learning national (feature-transfer)",
                "3. Transfer Learning sectoriel (Distributeurs, choisi pour difficulté)",
                "4. Modèle national étendu (2006-2025, panel 3 sociétés)",
                "5. Transfer Learning par embeddings de texte (meilleure variante : ciblée)",
                "6. Lags / croissance récente (t vs t-1) au niveau firme",
                "7. Tuning alpha par validation croisée imbriquée (modèle structurel)",
                "8. SARIMAX sur flux mensuels (walk-forward, 5 ans)",
                "9. Indicateur de régime fiscal (réforme du taux d'IS)",
                "10. Transfer Learning sectoriel (Mines, choisi pour volatilité)",
                "11. Nowcast généralisé à tous les mois (janvier-novembre)",
                "12. Intervalle de confiance calibré (au lieu d'un point de prévision)",
                "13. Prédiction de la direction (hausse/baisse) plutôt que l'ampleur",
            ],
            "observations": [17, 7, "15 (13 sans 2 grandes sociétés)", 18, 93, 141, 262, 5, 7, 18, "5 par mois (x11)", 14, "262 (firme) / 7 (national)"],
            "resultat_vs_naif": [
                "-51,4% d'erreur (réduction)",
                "+17,6% de gain (non significatif)",
                "-114% (global) / proche de 0 sans LABEL VIE-TOTAL MAROC",
                "-43,9% (significativement pire)",
                "-1,1% (quasi neutre, contribution marginale légèrement positive mais non significative)",
                "-7,2% (pire)",
                "+0,34% (quasi nul -- le modèle choisit lui-même la régularisation maximale)",
                "-11,0% (pire, échantillon très petit)",
                "-2,0% (neutre)",
                "-8,9% (significativement pire, IC95 exclut zéro)",
                "+12,7% à +89,2% selon le mois (positif à tous les mois testés)",
                "Couverture empirique 92,9% pour une cible de 90% (bien calibré)",
                "+1,1 point de précision (firme, non significatif) / 0 (national)",
            ],
            "verdict": [
                "Validé -- méthode la plus solide du projet",
                "Seule spécification qui bat la persistance en moyenne, non démontré statistiquement",
                "Non concluant -- tiré négativement par 2 grandes sociétés",
                "Rejeté -- confirme et renforce la persistance",
                "Neutre -- la meilleure des 3 variantes texte, mais rien de démontré",
                "Rejeté",
                "Confirme la persistance de façon indépendante (le modèle refuse de faire confiance aux variables)",
                "Rejeté (échantillon trop petit pour conclure fermement)",
                "Rejeté -- trop peu d'années de réforme dans l'échantillon",
                "Rejeté -- l'hypothèse de volatilité (littérature australienne) ne se vérifie pas ici",
                "Validé -- généralise le seul résultat positif du projet, nouveau livrable",
                "Validé -- nouveau type de livrable (incertitude plutôt que précision ponctuelle)",
                "Rejeté -- même la direction seule n'est pas prévisible",
            ],
        }
    )

    conclusion = pd.DataFrame(
        {
            "constat": [
                "Sur 13 chantiers testés au total, seuls 3 apportent un résultat positif : le nowcast "
                "(et sa généralisation à tous les mois) et l'intervalle de confiance calibré -- tous deux "
                "fondés sur l'exploitation d'une information réellement disponible (déjà réalisée ou "
                "volatilité historique), jamais sur une meilleure façon d'extrapoler depuis le passé seul.",
                "Le Transfer Learning national reste la seule spécification de modélisation prédictive "
                "(pas nowcast) qui bat la persistance en moyenne, mais sans significativité statistique -- "
                "à traiter comme piste ouverte, pas comme résultat acquis.",
                "Une revue de littérature (FMI, Trésor de l'État de Victoria/Australie) confirme que ce "
                "pattern n'est pas spécifique à ce projet : l'IS/impôt sur les sociétés est documenté comme "
                "l'une des recettes fiscales les plus difficiles à prévoir, et le ML ne bat les modèles "
                "autorégressifs que pour des impôts intrinsèquement volatils et macro-corrélés -- ce que "
                "l'IS marocain, même dans ses segments les plus volatils testés (Mines), ne s'est pas avéré "
                "être avec les données disponibles.",
                "Message central, stable et maintenant étayé par la littérature : la persistance est une "
                "référence très forte à tous les niveaux testés (national, sectoriel, firme) ; seule une "
                "information intra-annuelle réelle (nowcast) ou une quantification honnête de "
                "l'incertitude (intervalle de confiance) apportent un gain démontré.",
            ]
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume executif", index=False)
        conclusion.to_excel(writer, sheet_name="Conclusion", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
