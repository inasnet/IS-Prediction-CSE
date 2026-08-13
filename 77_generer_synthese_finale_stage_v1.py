"""Synthèse finale consolidée des 4 chantiers testés cette semaine.

Rassemble, sans re-tester ni re-sélectionner, les résultats déjà produits par
les scripts 69-76 :
1. Nowcast juin -> décembre, revalidé sur série longue (70).
2. Transfer Learning national par transfert de features (66-68).
3. Transfer Learning sectoriel, secteur Distributeurs (75-76).
4. Modèle national classique sur base historique étendue (72-73).

Chaque résultat est repris tel quel (mêmes chiffres que son script source) --
ce script ne fait qu'agréger et mettre en regard, pas recalculer.
"""

from pathlib import Path

import pandas as pd

OUTPUT = Path("data/output/synthese_finale_stage_v1.xlsx")


def main() -> None:
    resume = pd.DataFrame(
        {
            "chantier": [
                "1. Nowcast juin->décembre (série longue, 17 ans)",
                "2. Transfer Learning national (feature-transfer)",
                "3. Transfer Learning sectoriel (Distributeurs)",
                "4. Modèle national étendu (2006-2025, panel 3 sociétés)",
            ],
            "observations": [17, 7, "15 (13 sans les 2 grandes sociétés)", 18],
            "resultat_vs_naif": [
                "-51,4% d'erreur (réduction)",
                "+17,6% de gain (non significatif)",
                "-114% (global) / proche de 0 sans LABEL VIE-TOTAL MAROC",
                "-43,9% de gain (significativement pire)",
            ],
            "ic95_exclut_zero": ["n/a (pas de bootstrap sur le nowcast)", "Non", "Non", "Oui (en défaveur du modèle)"],
            "verdict": [
                "Validé -- méthode la plus solide du projet",
                "Seule spécification qui bat la persistance en moyenne, mais non démontré statistiquement",
                "Non concluant -- tiré négativement par 2 grandes sociétés, neutre sans elles",
                "Rejeté -- confirme et renforce le résultat déjà connu (persistance gagne)",
            ],
        }
    )

    nowcast = pd.read_excel(
        "data/output/revalidation_nowcast_serie_longue_v2.xlsx", sheet_name="Comparaison"
    )
    tl_national_resume = pd.read_excel(
        "data/output/resultats_is_global_avec_transfert_v1.xlsx", sheet_name="Resume"
    ) if Path("data/output/resultats_is_global_avec_transfert_v1.xlsx").exists() else pd.read_excel(
        "data/output/synthese_transfert_learning_v1.xlsx", sheet_name="Resultats v1"
    )
    tl_sectoriel_resume = pd.read_excel(
        "data/output/resultats_secteur_distributeurs_transfert_v1.xlsx", sheet_name="Resume"
    )
    tl_sectoriel_robustesse = pd.read_excel(
        "data/output/robustesse_secteur_distributeurs_transfert_v1.xlsx", sheet_name="Specifications testees"
    )
    modele_etendu_resume = pd.read_excel(
        "data/output/resultats_is_global_etendu_v1.xlsx", sheet_name="Resume"
    )
    modele_etendu_robustesse = pd.read_excel(
        "data/output/robustesse_is_global_etendu_v1.xlsx", sheet_name="Specifications testees"
    )

    conclusion = pd.DataFrame(
        {
            "constat": [
                "Le nowcast est la seule méthode dont l'avantage sur la persistance est large et stable "
                "(51%), confirmé sur 17 années au lieu de 6.",
                "Le Transfer Learning national est le seul cas de tout le projet où un modèle bat la "
                "persistance en moyenne -- mais l'intervalle de confiance n'exclut pas zéro : à traiter "
                "comme piste prometteuse, pas comme résultat acquis.",
                "Étendre le Transfer Learning au niveau sectoriel et étendre la base historique du "
                "modèle national classique ont tous deux été testés cette semaine et n'ont pas amélioré "
                "la situation -- résultats négatifs ou non concluants, rapportés tels quels.",
                "Message central du stage, stable depuis plusieurs semaines : la persistance est une "
                "référence très forte au niveau national et sectoriel ; le nowcast (utilisant une "
                "information intra-annuelle réelle) est la seule approche qui la bat nettement ; le "
                "Transfer Learning ouvre une piste (nationale) mais reste à confirmer.",
            ]
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume executif", index=False)
        conclusion.to_excel(writer, sheet_name="Conclusion", index=False)
        nowcast.to_excel(writer, sheet_name="1. Nowcast", index=False)
        tl_national_resume.to_excel(writer, sheet_name="2. TL national", index=False)
        tl_sectoriel_resume.to_excel(writer, sheet_name="3. TL sectoriel", index=False)
        tl_sectoriel_robustesse.to_excel(writer, sheet_name="3. TL sectoriel (bootstrap)", index=False)
        modele_etendu_resume.to_excel(writer, sheet_name="4. Modele etendu", index=False)
        modele_etendu_robustesse.to_excel(writer, sheet_name="4. Modele etendu (bootstrap)", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
