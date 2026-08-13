"""Construit la base cible pour le Transfer Learning sectoriel -- secteur Distributeurs.

Contexte : le Transfer Learning testé jusqu'ici (64-68) transférait un signal
entraîné sur le panel large (41 sociétés, tous secteurs) vers la prévision de
l'IS GLOBAL national. Cette fois, la cible est plus étroite : un seul secteur
précis, choisi avant tout résultat selon un critère objectif documenté dans
28_analyser_performance_par_segment_v27.py -- Distributeurs est le plus grand
secteur non financier (18 lignes firme-année, 14 prévisions hors échantillon
dans l'analyse pooled) où le modèle ML pooled du projet (avec effets fixes
sectoriels) ne bat PAS le naïf. C'est donc un secteur "difficile", candidat
naturel pour tester si un signal transféré depuis un panel plus riche aide là
où la mise en commun classique (dummies sectorielles) échoue déjà.

Aucun nouveau modèle source n'est entraîné : on réutilise tel quel le signal
déjà produit par 64_entrainer_modele_source_entreprise_v1.py (walk-forward,
panel large 41 sociétés). Les sociétés du secteur Distributeurs représentent
9 des 122 lignes de ce panel source (~7%) -- une contribution minoritaire,
donc le signal reste majoritairement un indicateur "hors secteur".
"""

from pathlib import Path

import pandas as pd

TARGET_SOURCE = Path("data/output/echantillon_modelisation_structurel_v27.csv")
SIGNAL_SOURCE = Path("data/output/signal_transfert_entreprise_v1.xlsx")
OUT_XLSX = Path("data/output/base_secteur_distributeurs_avec_transfert_v1.xlsx")
OUT_CSV = Path("data/output/base_secteur_distributeurs_avec_transfert_v1.csv")

SECTEUR_CIBLE = "Distributeurs"
COLONNES = [
    "societe", "annee", "annee_cible", "secteur",
    "is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles",
    "is_cible_t_plus_1",
]


def main() -> None:
    panel = pd.read_csv(TARGET_SOURCE)
    cible = panel.loc[panel["secteur"].eq(SECTEUR_CIBLE), COLONNES].copy()

    signal = pd.read_excel(SIGNAL_SOURCE, sheet_name="Signal transfert")
    fusion = cible.merge(
        signal[["annee_cible", "signal_transfert_pct"]], on="annee_cible", how="left"
    )

    audit = pd.DataFrame(
        {
            "indicateur": [
                "Lignes firme-année, secteur Distributeurs",
                "Sociétés distinctes",
                "Années cible couvertes",
                "Lignes avec signal de transfert disponible",
                "Lignes évaluables (signal + cible toutes deux non manquantes)",
            ],
            "valeur": [
                len(fusion),
                fusion["societe"].nunique(),
                f"{fusion['annee_cible'].min()}-{fusion['annee_cible'].max()}",
                fusion["signal_transfert_pct"].notna().sum(),
                fusion[["signal_transfert_pct", "is_cible_t_plus_1"]].notna().all(axis=1).sum(),
            ],
        }
    )

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    fusion.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        fusion.to_excel(writer, sheet_name="Base secteur avec transfert", index=False)

    print(audit.to_string(index=False))
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__ == "__main__":
    main()
