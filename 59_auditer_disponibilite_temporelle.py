"""Audite la disponibilite temporelle des donnees du modele national d'IS.

L'objectif est d'eviter toute fuite d'information : une variable ne peut etre
utilisee dans une prevision que si elle etait observable a la date de coupure.
Les dates locales des fichiers prouvent leur acquisition par le projet, mais
ne remplacent pas les dates officielles de publication des sources.
"""

from pathlib import Path
from datetime import datetime
import pandas as pd


REPORTS = Path("reports/downloaded")
OUTPUT_DIR = Path("data/output")
OUTPUT = OUTPUT_DIR / "audit_disponibilite_temporelle_is_global.xlsx"


def local_timestamp(path: Path):
    """Retourne la date locale du fichier, ou une valeur manquante."""
    if not path.exists():
        return pd.NaT
    return pd.Timestamp(datetime.fromtimestamp(path.stat().st_mtime))


def main():
    # Inventaire des rapports 2025 effectivement disponibles dans le projet.
    reports_2025 = sorted(REPORTS.glob("*/2025/*.pdf"))
    report_rows = []
    for path in reports_2025:
        report_rows.append({
            "societe_dossier": path.parent.parent.name,
            "exercice": 2025,
            "fichier": path.name,
            "chemin": str(path),
            "date_acquisition_locale": local_timestamp(path),
            "date_publication_officielle": pd.NaT,
            "statut_date_publication": "A documenter depuis la source officielle",
        })
    reports = pd.DataFrame(report_rows)

    # Registre des blocs d'information qui alimentent les modeles nationaux.
    blocks = pd.DataFrame([
        {
            "bloc": "IS global annuel 2006-2025",
            "periode_la_plus_recente": "Decembre 2025",
            "preuve_disponibilite_projet": "Fichier source local",
            "date_disponibilite_projet": local_timestamp(Path(r"C:\Users\HP\Downloads\is .xlsx")),
            "date_publication_officielle": pd.NaT,
            "risque_temporel": "Moyen",
            "decision": "Documenter et archiver la publication officielle exacte",
        },
        {
            "bloc": "Etats financiers des societes cotees 2025",
            "periode_la_plus_recente": "Exercice 2025",
            "preuve_disponibilite_projet": f"{len(reports)} PDF locaux",
            "date_disponibilite_projet": reports.date_acquisition_locale.min() if len(reports) else pd.NaT,
            "date_publication_officielle": pd.NaT,
            "risque_temporel": "Eleve tant que les dates officielles ne sont pas renseignees",
            "decision": "Ne pas les supposer disponibles au 1er janvier 2026",
        },
        {
            "bloc": "Variables macroeconomiques Banque mondiale",
            "periode_la_plus_recente": "2025 selon la serie",
            "preuve_disponibilite_projet": "Collecte API effectuee pendant le projet",
            "date_disponibilite_projet": local_timestamp(OUTPUT_DIR / "variables_macro_maroc_2005_2025.csv"),
            "date_publication_officielle": pd.NaT,
            "risque_temporel": "Revisions et millesimes non figes",
            "decision": "Qualifier le backtest de pseudo-temps-reel",
        },
        {
            "bloc": "IS reel a fin juin 2026",
            "periode_la_plus_recente": "Juin 2026",
            "preuve_disponibilite_projet": "Valeur TGR communiquee et controlee",
            "date_disponibilite_projet": local_timestamp(OUTPUT_DIR / "validation_source_et_evaluation_juin_2026.xlsx"),
            "date_publication_officielle": pd.NaT,
            "risque_temporel": "Information posterieure a juin",
            "decision": "Evaluation et nowcast seulement; jamais entree de la pseudo-prevision de juin",
        },
    ])

    # Horodatage des principales experiences : il rend leur chronologie auditable.
    experiments_spec = [
        ("Backtest panel cote", "resultats_is_global_indicateurs_cotes_v1.xlsx",
         "Pseudo-hors-echantillon sur donnees finales"),
        ("Comparaison macro et entreprises", "comparaison_macro_indicateurs_cotes.xlsx",
         "Pseudo-temps-reel; millesimes macro non archives"),
        ("Prevision annuelle V2 sans information de juin", "previsions_finales_is_global_2026_v2.xlsx",
         "Prevision conditionnelle produite apres publication possible de juin"),
        ("Pseudo-prevision juin 2026", "prevision_is_global_juin_2026.xlsx",
         "Retrospective selon l'horodatage; ne pas appeler vraie ex ante"),
        ("Nowcast annuel apres juin", "actualisation_is_global_2026_apres_juin.xlsx",
         "Nowcast legitime utilisant 68,460 MMDH observe a fin juin"),
    ]
    experiments = pd.DataFrame([{
        "experience": name,
        "fichier_resultat": filename,
        "horodatage_local": local_timestamp(OUTPUT_DIR / filename),
        "qualification": qualification,
    } for name, filename, qualification in experiments_spec])

    rules = pd.DataFrame([
        ["Date de coupure", "Fixer une date avant toute execution et geler les entrees disponibles a cette date."],
        ["Date d'exercice", "Elle decrit la periode comptable; elle ne prouve pas que le document etait deja publie."],
        ["Date locale", "Elle prouve quand le projet possedait le fichier, pas quand l'emetteur l'a publie."],
        ["Ex ante", "Reserve aux resultats horodates avant la publication de la valeur cible."],
        ["Pseudo-hors-echantillon", "Backtest chronologique realise avec des donnees finales ou revisees."],
        ["Nowcast", "Actualisation de l'annee courante apres integration d'une observation infra-annuelle."],
    ], columns=["notion", "regle"])

    summary = pd.DataFrame([
        ["Rapports PDF 2025 inventories", len(reports)],
        ["Premiere acquisition locale des PDF 2025", reports.date_acquisition_locale.min() if len(reports) else pd.NaT],
        ["Derniere acquisition locale des PDF 2025", reports.date_acquisition_locale.max() if len(reports) else pd.NaT],
        ["Dates officielles de publication renseignees", 0],
        ["Conclusion", "Les resultats actuels sont solides comme validation retrospective, mais pas encore comme experience strictement ex ante."],
        ["Prochaine action", "Archiver les PDF/bulletins sources et renseigner leurs dates officielles avant de figer une date de coupure."],
    ], columns=["indicateur", "valeur"])

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        blocks.to_excel(writer, sheet_name="Blocs information", index=False)
        reports.to_excel(writer, sheet_name="Rapports 2025", index=False)
        experiments.to_excel(writer, sheet_name="Registre experiences", index=False)
        rules.to_excel(writer, sheet_name="Regles anti-fuite", index=False)

    print(summary.to_string(index=False))
    print(f"\nFichier cree : {OUTPUT}")


if __name__ == "__main__":
    main()
