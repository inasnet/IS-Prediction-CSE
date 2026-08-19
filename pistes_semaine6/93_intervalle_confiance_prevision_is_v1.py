"""Construit un intervalle de confiance autour du naïf, plutôt que de chercher à le battre en précision.

Changement d'objectif après 8 tentatives de modélisation ponctuelle négatives
ou non concluantes cette session : au lieu de chercher un point de prévision
plus précis que la persistance (ce que rien n'a réussi à faire de façon
robuste), on quantifie honnêtement l'incertitude autour d'elle -- un
intervalle de confiance calibré est directement utile pour la planification
budgétaire (DEPF), même sans gain de précision ponctuelle.

Méthode (fixée avant tout résultat) :
- Pour chaque année test Y, la distribution des taux de croissance annuels
  historiques de l'IS national (années < Y uniquement, fenêtre expansive
  walk-forward -- aucune fuite temporelle) sert à construire un intervalle
  empirique autour de la persistance : IS(Y-1) x (1 + quantile de croissance
  historique), pour les quantiles 5/25/50/75/95%.
- Validation : calibration -- sur combien d'années la valeur réelle tombe-
  t-elle dans l'intervalle [5%;95%] ? Doit être proche de 90% si
  l'intervalle est bien calibré (ni trop large, ni trop étroit).
- Minimum 5 années d'historique avant le premier test (walk-forward).
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT = Path("data/output/resultats_intervalle_confiance_is_v1.xlsx")

QUANTILES = [0.05, 0.25, 0.50, 0.75, 0.95]
MIN_HISTORIQUE = 5


def main() -> None:
    serie = pd.read_excel(DATA, sheet_name="Serie consolidee")
    decembre = serie.loc[serie["mois"].eq(12)].set_index("annee")["is_cumule_mdh"].sort_index()

    croissance = decembre.pct_change().dropna()

    rows = []
    for annee in decembre.index:
        historique = croissance[croissance.index < annee]
        if len(historique) < MIN_HISTORIQUE or (annee - 1) not in decembre.index:
            continue

        naif = decembre[annee - 1]
        quantiles_croissance = historique.quantile(QUANTILES)
        bornes = naif * (1 + quantiles_croissance)

        reel = decembre.get(annee, np.nan)
        dans_intervalle_90 = bool(bornes[0.05] <= reel <= bornes[0.95]) if pd.notna(reel) else None
        dans_intervalle_50 = bool(bornes[0.25] <= reel <= bornes[0.75]) if pd.notna(reel) else None

        rows.append(
            {
                "annee": annee, "annees_historique": len(historique),
                "naif_mdh": naif,
                "borne_basse_5pct_mdh": bornes[0.05], "q25_mdh": bornes[0.25],
                "mediane_mdh": bornes[0.50], "q75_mdh": bornes[0.75],
                "borne_haute_95pct_mdh": bornes[0.95],
                "largeur_intervalle_90_mdh": bornes[0.95] - bornes[0.05],
                "reel_mdh": reel,
                "dans_intervalle_90pct": dans_intervalle_90,
                "dans_intervalle_50pct": dans_intervalle_50,
            }
        )

    resultats = pd.DataFrame(rows)
    evaluables = resultats.dropna(subset=["reel_mdh"])

    couverture_90 = evaluables["dans_intervalle_90pct"].mean() * 100
    couverture_50 = evaluables["dans_intervalle_50pct"].mean() * 100
    largeur_moyenne_pct_naif = (evaluables["largeur_intervalle_90_mdh"] / evaluables["naif_mdh"]).mean() * 100

    resume = pd.DataFrame(
        {
            "indicateur": [
                "Années évaluées",
                "Couverture empirique intervalle 90% (cible : ~90%)",
                "Couverture empirique intervalle 50% (cible : ~50%)",
                "Largeur moyenne intervalle 90% (% de la prévision naïve)",
            ],
            "valeur": [
                len(evaluables), f"{couverture_90:.1f}%", f"{couverture_50:.1f}%",
                f"{largeur_moyenne_pct_naif:.1f}%",
            ],
        }
    )

    # Prévision 2026 (hors échantillon, avec tout l'historique disponible)
    naif_2026 = decembre[2025]
    quantiles_2026 = croissance.quantile(QUANTILES)
    bornes_2026 = naif_2026 * (1 + quantiles_2026)
    previsions_2026 = pd.DataFrame(
        {
            "quantile": ["5%", "25%", "50% (médiane)", "75%", "95%"],
            "prevision_is_2026_mdh": bornes_2026.to_numpy(),
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume calibration", index=False)
        resultats.to_excel(writer, sheet_name="Detail par annee", index=False)
        previsions_2026.to_excel(writer, sheet_name="Prevision 2026", index=False)

    print(resume.to_string(index=False))
    print("\nDétail par année :")
    print(resultats[["annee", "naif_mdh", "borne_basse_5pct_mdh", "borne_haute_95pct_mdh", "reel_mdh", "dans_intervalle_90pct"]].to_string(index=False))
    print("\nPrévision IS national 2026 (intervalle) :")
    print(previsions_2026.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
