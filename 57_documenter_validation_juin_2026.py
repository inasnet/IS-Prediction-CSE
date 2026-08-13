"""Documente la comparabilité et l'évaluation de l'IS réel à fin juin 2026."""

from pathlib import Path
import pandas as pd

NOWCAST = Path("data/output/actualisation_is_global_2026_apres_juin.xlsx")
OUTPUT = Path("data/output/validation_source_et_evaluation_juin_2026.xlsx")


def main():
    summary = pd.read_excel(NOWCAST, sheet_name="Resume")
    get = lambda label: summary.loc[summary.indicateur.eq(label), "valeur"].iloc[0]
    june_real = float(get("Juin réel (MMDH)"))
    may_real = 48.636
    budget_target = 95.614
    controls = pd.DataFrame([
        ["Institution", "Trésorerie Générale du Royaume (TGR)", "compatible"],
        ["Publication", "Bulletin mensuel de statistiques des finances publiques", "compatible"],
        ["Ligne budgétaire", "Impôt sur les sociétés", "compatible"],
        ["Unité", "MDH dans le bulletin; conversion en MMDH par division par 1 000", "compatible"],
        ["Nature", "Recettes cumulées depuis le début de l'année", "compatible"],
        ["Période", "Cumul à fin juin 2026", "compatible"],
        ["Valeur juin", "68 460 MDH = 68,460 MMDH", "validée sous réserve d'archivage du PDF exact"],
        ["Point de contrôle mai", "48 636 MDH à fin mai 2026", "cohérent"],
    ], columns=["controle", "constat", "statut"])
    indicators = pd.DataFrame({"indicateur": [
        "IS mai 2026 (MMDH)", "IS juin 2026 (MMDH)", "Encaissement additionnel en juin (MMDH)",
        "Progression mai-juin (%)", "Prévision LF 2026 (MMDH)",
        "Taux de réalisation LF à fin juin (%)", "Nowcast décembre 2026 (MMDH)",
        "Écart nowcast - LF 2026 (MMDH)", "Dépassement nowcast de la LF (%)"],
        "valeur": [may_real, june_real, june_real-may_real, 100*(june_real-may_real)/may_real,
                   budget_target, 100*june_real/budget_target,
                   float(get("Nowcast annuel après juin (MMDH)")),
                   float(get("Nowcast annuel après juin (MMDH)"))-budget_target,
                   100*(float(get("Nowcast annuel après juin (MMDH)"))-budget_target)/budget_target]})
    methodology = pd.DataFrame({"element": ["Prévision ex ante", "Réalisation", "Nowcast", "Interdiction"],
        "description": ["Produite avant observation de juin; ne doit pas être modifiée",
                        "68,460 MMDH sert à évaluer la prévision semestrielle",
                        "Prévision annuelle actualisée utilisant l'information de juin",
                        "Ne pas présenter le nowcast comme une prévision faite au début de 2026"]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        controls.to_excel(writer, sheet_name="Comparabilite", index=False)
        indicators.to_excel(writer, sheet_name="Indicateurs", index=False)
        methodology.to_excel(writer, sheet_name="Methodologie", index=False)
        summary.to_excel(writer, sheet_name="Resultats nowcast", index=False)
    print(controls.to_string(index=False))
    print("\nIndicateurs :")
    print(indicators.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
