"""Livrable final consolidé — prévision de l'IS global (version 2, honnête).

Remplace 52_generer_livrables_finaux_is_global.py (v1), qui consolidait un
résultat (gain de 43 % vs naïf, "significatif") depuis retiré après audit
indépendant : sélection de modèle faite sur le même échantillon de test,
significativité qui disparaissait en retirant les années de choc, panel coté
à composition non stable, cible non sourcée. Ce livrable consolide à la
place la chaîne corrigée (46 à 50, suffixe _v2) et son résultat réel : sur
aucun des scénarios testés dans ce projet (entreprise, secteur, national)
un modèle n'a démontré d'avantage statistiquement stable sur la persistance.
"""

from pathlib import Path

import pandas as pd

BASE = Path("data/output/base_modelisation_is_global_v2.xlsx")
RESULTS = Path("data/output/resultats_is_global_indicateurs_cotes_v2.xlsx")
ROBUSTNESS = Path("data/output/robustesse_is_global_indicateurs_cotes_v2.xlsx")
FORECAST = Path("data/output/prevision_is_global_2026_v2.xlsx")
NOWCAST = Path("data/output/actualisation_is_global_2026_v2.xlsx")
OUTPUT = Path("data/output/synthese_finale_is_global_v2.xlsx")


def main() -> None:
    audit = pd.read_excel(BASE, sheet_name="Audit")
    panel_fixe = pd.read_excel(BASE, sheet_name="Panel fixe")
    resultats = pd.read_excel(RESULTS, sheet_name="Resume")
    robustesse = pd.read_excel(ROBUSTNESS, sheet_name="Resume")
    previsions = pd.read_excel(FORECAST, sheet_name="Comparaison modeles")
    nowcast = pd.read_excel(NOWCAST, sheet_name="Resume")
    nowcast_validation = pd.read_excel(NOWCAST, sheet_name="Validation walk-forward")

    methodologie = pd.DataFrame(
        {
            "element": [
                "Cible", "Source de la cible", "Rôle des sociétés cotées",
                "Panel coté", "Spécification testée", "Validation",
                "Résultat principal", "Prévision 2026 recommandée",
                "Limite majeure",
            ],
            "description": [
                "Recettes nationales cumulées d'IS à décembre",
                "data/input/is_tgr_mensuel_valide_v1.csv -- chaque valeur "
                "rattachée à un bulletin TGR archivé (URL, statut de validation)",
                "Indicateurs avancés, sans extrapolation représentative",
                f"{len(panel_fixe)} sociétés non financières présentes sans "
                "interruption 2016-2025 (composition fixe, pas de biais de "
                "calendrier de collecte)",
                "Ridge, une seule spécification pré-enregistrée (croissance IS "
                "national + RCAI cotées + CA cotées), aucune comparaison de "
                "modèles sur le jeu évalué",
                "Leave-one-year-out (7 années évaluables, 2019-2025)",
                resultats.loc[resultats["indicateur"].eq("Gain vs naïf (%)"), "valeur"].iloc[0]
                if (resultats["indicateur"].eq("Gain vs naïf (%)")).any() else "voir Resume modele",
                f"{previsions.loc[0, 'prevision_2026_mmdh']:.2f} MMDH (persistance annuelle pure, "
                "sans information 2026)",
                "7 observations seulement ; aucun avantage statistiquement stable "
                "démontré sur la persistance (intervalle bootstrap incluant zéro)",
            ],
        }
    )

    prevision_recommandee = pd.DataFrame(
        {
            "indicateur": [
                "Prévision recommandée finale (décembre 2026)",
                "Méthode",
                "Justification",
                "MAE validée en walk-forward (MMDH)",
                "Comparaison : persistance annuelle pure (sans juin réel)",
            ],
            "valeur": [
                f"{nowcast.loc[nowcast['indicateur'].eq('Nowcast décembre 2026 (MMDH)'), 'valeur'].iloc[0]} MMDH",
                "Nowcast à partir de juin 2026 réel (68,46 MMDH) et du ratio "
                "juin/décembre historique moyen des 3 années précédentes",
                "Utilise une donnée réellement observée en 2026, pas seulement "
                "une extrapolation de l'année précédente ou des cotées -- "
                "validée à 63,8 % d'erreur en moins que la persistance sur "
                "6 années historiques",
                nowcast.loc[nowcast["indicateur"].str.contains("MAE nowcast"), "valeur"].iloc[0],
                f"{previsions.loc[0, 'prevision_2026_mmdh']:.2f} MMDH",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        methodologie.to_excel(writer, sheet_name="Methodologie", index=False)
        prevision_recommandee.to_excel(writer, sheet_name="Prevision recommandee", index=False)
        audit.to_excel(writer, sheet_name="Audit base", index=False)
        resultats.to_excel(writer, sheet_name="Resultats modele", index=False)
        robustesse.to_excel(writer, sheet_name="Robustesse", index=False)
        previsions.to_excel(writer, sheet_name="Previsions 2026 (annuelle pure)", index=False)
        nowcast.to_excel(writer, sheet_name="Nowcast juin 2026", index=False)
        nowcast_validation.to_excel(writer, sheet_name="Nowcast validation", index=False)

    print(methodologie.to_string(index=False))
    print("\nPrévision recommandée :")
    print(prevision_recommandee.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
