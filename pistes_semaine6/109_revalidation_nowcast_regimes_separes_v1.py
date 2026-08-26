"""Réévalue le nowcast de juin sans mélanger les montants nets et bruts.

Les bulletins 2006-2016 sont exprimés en recettes nettes, alors que la série
URL 2017-2026 utilisée opérationnellement est brute. Chaque année cible est
donc prédite uniquement avec les trois ratios antérieurs du même régime.
"""

from pathlib import Path
import sys

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from validation_donnees_is import auditer_regimes, valider_serie_is


SOURCE = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT = Path("data/output/revalidation_nowcast_regimes_separes_v1.xlsx")
FENETRE = 3


def charger_et_qualifier() -> pd.DataFrame:
    serie = pd.read_excel(SOURCE, sheet_name="Serie consolidee")
    serie = serie.loc[serie["mois"].isin([6, 12])].copy()
    serie["regime_montant"] = np.select(
        [
            serie["niveau_confiance"].eq("2_bulletin_pdf_fourni_net"),
            serie["niveau_confiance"].eq("1_url_bulletin_brut"),
        ],
        ["net", "brut"],
        default="non_documente",
    )
    erreurs = valider_serie_is(serie)
    if erreurs:
        raise ValueError(" ; ".join(erreurs))
    return serie


def evaluer_regime(serie: pd.DataFrame, regime: str) -> pd.DataFrame:
    sous = serie.loc[serie["regime_montant"].eq(regime)]
    tableau = sous.pivot(index="annee", columns="mois", values="is_cumule_mdh")
    annees = sorted(tableau.dropna(subset=[6, 12]).index)
    lignes = []
    for annee in annees:
        historique = [a for a in annees if a < annee][-FENETRE:]
        if len(historique) < FENETRE:
            continue
        ratios = tableau.loc[historique, 6] / tableau.loc[historique, 12]
        ratio = ratios.mean()
        prediction = tableau.at[annee, 6] / ratio
        persistance = tableau.at[annee - 1, 12] if annee - 1 in tableau.index else np.nan
        lignes.append(
            {
                "regime_montant": regime,
                "annee": annee,
                "annees_apprentissage": ", ".join(map(str, historique)),
                "ratio_predit": ratio,
                "nowcast_mdh": prediction,
                "reel_mdh": tableau.at[annee, 12],
                "persistance_mdh": persistance,
                "erreur_nowcast_mdh": abs(prediction - tableau.at[annee, 12]),
                "erreur_persistance_mdh": (
                    abs(persistance - tableau.at[annee, 12]) if pd.notna(persistance) else np.nan
                ),
            }
        )
    return pd.DataFrame(lignes)


def resumer(detail: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    for regime, groupe in detail.groupby("regime_montant"):
        mae_n = groupe["erreur_nowcast_mdh"].mean()
        mae_p = groupe["erreur_persistance_mdh"].mean()
        lignes.append(
            {
                "regime_montant": regime,
                "annees_evaluees": len(groupe),
                "annee_test_min": groupe["annee"].min(),
                "annee_test_max": groupe["annee"].max(),
                "MAE_nowcast_MMDH": round(mae_n / 1000, 3),
                "MAE_persistance_MMDH": round(mae_p / 1000, 3),
                "gain_vs_persistance_pct": round(100 * (mae_p - mae_n) / mae_p, 1),
            }
        )
    return pd.DataFrame(lignes)


def main() -> None:
    serie = charger_et_qualifier()
    detail = pd.concat(
        [evaluer_regime(serie, "net"), evaluer_regime(serie, "brut")],
        ignore_index=True,
    )
    resume = resumer(detail)
    audit = auditer_regimes(serie)
    note = pd.DataFrame(
        {
            "point_methodologique": [
                "Les résultats nets 2006-2016 et bruts 2017-2026 ne sont jamais chaînés.",
                "Chaque prévision utilise exclusivement trois années antérieures du même régime.",
                "Le résultat brut récent est celui à privilégier pour l'usage opérationnel.",
            ]
        }
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        detail.to_excel(writer, sheet_name="Predictions", index=False)
        audit.to_excel(writer, sheet_name="Audit regimes", index=False)
        note.to_excel(writer, sheet_name="Notes", index=False)
    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
