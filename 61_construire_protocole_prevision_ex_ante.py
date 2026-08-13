"""Formalise les dates de coupure et les usages autorises des donnees.

Ce protocole separe une prevision veritablement produite avant publication,
une pseudo-prevision retrospective et un nowcast utilisant l'annee courante.
"""

from pathlib import Path
import pandas as pd


OUTPUT = Path("data/output/protocole_prevision_ex_ante_is_global.xlsx")


def main():
    scenarios = pd.DataFrame([
        {
            "scenario": "A - Prevision de debut d'annee",
            "date_coupure": "A fixer, par exemple 31/01/2026",
            "cible": "IS cumule a decembre 2026",
            "informations_autorisees": "IS global jusqu'a 2025 seulement s'il etait publie; comptes cotes jusqu'au dernier exercice publie; macro disponible a la coupure",
            "informations_interdites": "Comptes annuels 2025 publies apres la coupure; toute realisation TGR 2026",
            "qualification": "Ex ante uniquement si l'execution est horodatee et les millesimes sont archives",
        },
        {
            "scenario": "B - Prevision avant bulletin de juin",
            "date_coupure": "Veille de la publication du bulletin TGR de juin",
            "cible": "IS cumule a fin juin et a fin decembre 2026",
            "informations_autorisees": "Bulletins TGR jusqu'a mai; rapports 2025 dont la publication avant la coupure est prouvee; macro disponible",
            "informations_interdites": "Valeur TGR de juin; rapports sans preuve de disponibilite anterieure",
            "qualification": "Vraie prevision ex ante si elle est enregistree avant le bulletin",
        },
        {
            "scenario": "C - Actualisation apres juin",
            "date_coupure": "Apres publication du bulletin TGR de juin 2026",
            "cible": "IS cumule a decembre 2026",
            "informations_autorisees": "IS reel a fin juin 2026 et toutes les donnees disponibles a la coupure",
            "informations_interdites": "Realisations TGR posterieures a la coupure",
            "qualification": "Nowcast, actuellement estime a 118,662 MMDH",
        },
        {
            "scenario": "D - Actualisation apres rapports semestriels",
            "date_coupure": "Apres publication des comptes S1 2026, avant le bulletin vise",
            "cible": "IS cumule a decembre 2026",
            "informations_autorisees": "TGR jusqu'au dernier mois publie; comptes S1 2026 disponibles; variables macro disponibles",
            "informations_interdites": "Bulletins et rapports posterieurs a la coupure",
            "qualification": "Nowcast enrichi par les indicateurs avances des societes cotees",
        },
    ])

    status = pd.DataFrame([
        ["Prevision juin 2026 de 59,514 MMDH", "Pseudo-prevision retrospective", "Produite localement apres la disponibilite possible du bulletin de juin"],
        ["Prevision annuelle V2 de 103,156 MMDH", "Prevision conditionnelle sans information intra-2026", "Produite apres juin; ne pas la presenter comme une prevision scellee de debut d'annee"],
        ["Nowcast annuel de 118,662 MMDH", "Nowcast apres juin", "Integre explicitement la realisation de 68,460 MMDH a fin juin"],
    ], columns=["resultat", "qualification_correcte", "justification"])

    checklist = pd.DataFrame([
        [1, "Fixer la date et l'heure de coupure avant l'execution", "Obligatoire"],
        [2, "Copier ou archiver chaque source utilisee", "Obligatoire"],
        [3, "Enregistrer date d'exercice, date de publication et date d'acquisition", "Obligatoire"],
        [4, "Exclure automatiquement toute observation posterieure a la coupure", "Obligatoire"],
        [5, "Geler le code, les hyperparametres et le fichier de prediction", "Obligatoire"],
        [6, "Calculer les metriques seulement apres publication de la cible", "Obligatoire"],
        [7, "Conserver la prediction initiale et chaque revision sans les ecraser", "Obligatoire"],
    ], columns=["ordre", "controle", "statut"])

    agent_cycle = pd.DataFrame([
        ["1. Veille", "Detecter les nouvelles publications TGR, AMMC et macroeconomiques"],
        ["2. Gel", "Creer un instantane horodate des donnees disponibles"],
        ["3. Controle", "Verifier unite, cumul, periode, source et absence de fuite"],
        ["4. Prevision", "Executer le modele sans connaitre le bulletin cible"],
        ["5. Scellement", "Sauvegarder prediction, intervalle, version du modele et empreinte des donnees"],
        ["6. Evaluation", "Apres publication, comparer au reel sans modifier la prediction scellee"],
        ["7. Revision", "Produire un nouveau nowcast clairement identifie"],
    ], columns=["phase", "fonction"])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        scenarios.to_excel(writer, sheet_name="Scenarios de coupure", index=False)
        status.to_excel(writer, sheet_name="Statut resultats actuels", index=False)
        checklist.to_excel(writer, sheet_name="Checklist ex ante", index=False)
        agent_cycle.to_excel(writer, sheet_name="Cycle agent IA", index=False)
    print(scenarios[["scenario", "qualification"]].to_string(index=False))
    print(f"\nFichier cree : {OUTPUT}")


if __name__ == "__main__":
    main()
