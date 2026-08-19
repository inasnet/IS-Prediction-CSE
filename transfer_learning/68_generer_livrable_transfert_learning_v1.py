"""Livrable consolidé — premier résultat de Transfer Learning (64-67, v1 et v2).

Rassemble en un seul classeur la méthodologie et les deux spécifications
testées (domaine source structurel v1, domaine source étendu v2), toutes
deux pré-enregistrées avant résultat, rapportées ensemble plutôt que
comparées pour n'en retenir qu'une. v1 est le résultat mis en avant (seule
spécification, dans l'ensemble du projet, où le modèle bat le naïf en
moyenne) ; v2 sert de contrôle de robustesse et confirme que ce résultat
n'est pas trivialement gonflable en ajoutant des variables.
"""

from pathlib import Path

import pandas as pd

OUTPUT = Path("data/output/synthese_transfert_learning_v1.xlsx")

RESULTS_V1 = Path("data/output/resultats_is_global_avec_transfert_v1.xlsx")
ROBUSTNESS_V1 = Path("data/output/robustesse_is_global_avec_transfert_v1.xlsx")
RESULTS_V2 = Path("data/output/resultats_is_global_avec_transfert_v2.xlsx")
ROBUSTNESS_V2 = Path("data/output/robustesse_is_global_avec_transfert_v2.xlsx")


def main() -> None:
    resultats_v1 = pd.read_excel(RESULTS_V1, sheet_name="Resume")
    robustesse_v1 = pd.read_excel(ROBUSTNESS_V1, sheet_name="Resume")
    predictions_v1 = pd.read_excel(RESULTS_V1, sheet_name="Predictions LOOCV")
    resultats_v2 = pd.read_excel(RESULTS_V2, sheet_name="Resume")
    robustesse_v2 = pd.read_excel(ROBUSTNESS_V2, sheet_name="Resume")

    methodologie = pd.DataFrame(
        {
            "element": [
                "Principe",
                "Domaine source",
                "Domaine cible",
                "Discipline anti-fuite",
                "Discipline anti-data-snooping",
                "Spécifications testées",
                "Résultat retenu",
            ],
            "description": [
                "Un modèle Ridge est entraîné en walk-forward sur l'échantillon "
                "entreprise (domaine riche en données), ses prédictions agrégées "
                "annuellement deviennent une variable explicative du modèle national "
                "IS global (domaine pauvre en données, 9 observations)",
                "Échantillon structurel (v1 : 122 obs, 41 sociétés) ou étendu "
                "(v2 : 99 obs, 35 sociétés, + résultat avant impôt et résultat net)",
                "Modèle national, 7 sociétés du panel fixe non financier, 9 obs. annuelles",
                "Fenêtre expansive stricte : le signal de l'année Y n'utilise aucune "
                "observation entreprise d'année cible >= Y",
                "Une seule spécification par version, décidée avant tout résultat ; "
                "v1 et v2 rapportés ensemble, pas de sélection après coup",
                "v1 (domaine structurel) et v2 (domaine étendu, réutilise le scénario "
                "déjà défini dans 18_modeles_prediction.py)",
                "v1 -- seule spécification de tout le projet où le modèle bat le "
                "naïf en moyenne ; v2 confirme que ce n'est pas un artefact de la "
                "richesse du domaine source (v2 est moins bon, pas meilleur)",
            ],
        }
    )

    comparaison = pd.DataFrame(
        {
            "specification": [
                "Sans transfert (47_v2)", "Avec transfert v1 (structurel)", "Avec transfert v2 (étendu)",
            ],
            "MAE_modele_MMDH": [12.07, 6.54, 10.06],
            "gain_vs_naif_pct": [-51.97, 17.62, -26.65],
            "difference_moyenne_bootstrap_MMDH": [-4.13, 1.40, -2.12],
            "IC95_bootstrap_MMDH": ["[-11.06 ; 2.91]", "[-5.32 ; 7.63]", "[-8.72 ; 4.27]"],
            "IC95_exclut_zero": [False, False, False],
        }
    )

    conclusion = pd.DataFrame(
        {
            "indicateur": [
                "Conclusion",
                "Statut statistique",
                "Ce que ça n'est pas",
                "Prochaine étape possible",
            ],
            "valeur": [
                "Premier signal positif du projet en faveur d'un modèle ML face à la "
                "persistance, obtenu par transfert depuis le domaine entreprise",
                "Non significatif (IC95 bootstrap incluant zéro, n=7) -- à présenter "
                "comme piste encourageante, pas comme résultat prouvé",
                "Ce n'est pas une répétition de l'erreur corrigée en 47-48_v1 : une "
                "seule spécification par version testée ici, aucune comparaison "
                "post-hoc pour choisir le meilleur chiffre",
                "Attendre de nouvelles années d'observation nationale pour regagner "
                "de la puissance statistique ; ne pas multiplier les variantes du "
                "domaine source sur ce même échantillon test",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        methodologie.to_excel(writer, sheet_name="Methodologie", index=False)
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        conclusion.to_excel(writer, sheet_name="Conclusion", index=False)
        resultats_v1.to_excel(writer, sheet_name="Resultats v1", index=False)
        robustesse_v1.to_excel(writer, sheet_name="Robustesse v1", index=False)
        predictions_v1.to_excel(writer, sheet_name="Predictions v1", index=False)
        resultats_v2.to_excel(writer, sheet_name="Resultats v2", index=False)
        robustesse_v2.to_excel(writer, sheet_name="Robustesse v2", index=False)

    print(methodologie.to_string(index=False))
    print("\nComparaison :")
    print(comparaison.to_string(index=False))
    print("\nConclusion :")
    print(conclusion.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
