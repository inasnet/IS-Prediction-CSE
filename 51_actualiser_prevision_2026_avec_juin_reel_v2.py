"""Actualise la prévision d'IS global décembre 2026 avec la valeur de juin réelle.

Différent des scripts gelés 51/56 (v1) : une seule méthode pré-spécifiée
(ratio juin/décembre moyenné sur les 3 années précédentes), validée en
walk-forward sur 6 années historiques avant d'être appliquée à 2026 -- pas de
comparaison de plusieurs méthodes sur l'échantillon qui sert à juger.

Ce nowcast n'est pas comparable aux résultats retirés de la chaîne 46-52 v1 :
il utilise une donnée réelle déjà observée (juin 2026), pas une prévision à
un an. C'est un cas d'usage légitime et attendu de la donnée intra-annuelle.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path("data/input/is_tgr_mensuel_valide_v1.csv")
OUTPUT = Path("data/output/actualisation_is_global_2026_v2.xlsx")

RATIO_WINDOW = 3  # nombre d'annees precedentes moyennees, fixe a priori.


def main() -> None:
    monthly = pd.read_csv(SOURCE, encoding="utf-8-sig")
    june = monthly.loc[monthly["mois"].eq(6)].set_index("annee")["is_cumule_brut_mdh"]
    december = monthly.loc[monthly["mois"].eq(12)].set_index("annee")["is_cumule_brut_mdh"]
    years = sorted((set(june.index) & set(december.index)) - {2026})
    ratio = pd.Series({y: june[y] / december[y] for y in years}).sort_index()

    # Validation walk-forward de l'unique methode retenue.
    rows = []
    for year in years:
        prior = ratio[ratio.index < year]
        if len(prior) < RATIO_WINDOW:
            continue
        predicted_ratio = prior.iloc[-RATIO_WINDOW:].mean()
        nowcast = june[year] / predicted_ratio
        persistence = december[year - 1] if (year - 1) in december.index else np.nan
        rows.append(
            {
                "annee": year, "ratio_predit": predicted_ratio,
                "nowcast_mdh": nowcast, "persistance_mdh": persistence,
                "reel_mdh": december[year],
                "erreur_nowcast_mdh": abs(nowcast - december[year]),
                "erreur_persistance_mdh": abs(persistence - december[year]) if pd.notna(persistence) else np.nan,
            }
        )
    validation = pd.DataFrame(rows)

    mae_nowcast = validation["erreur_nowcast_mdh"].mean()
    mae_persistance = validation["erreur_persistance_mdh"].mean()

    # Application a 2026.
    ratio_2026 = ratio.iloc[-RATIO_WINDOW:].mean()
    juin_2026 = june.get(2026)
    if juin_2026 is None:
        raise ValueError("Valeur de juin 2026 absente de la source -- rien à actualiser.")
    nowcast_2026 = juin_2026 / ratio_2026

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Juin 2026 observé (MDH, réel)",
                "Ratio juin/décembre retenu (moyenne des 3 années précédentes)",
                "Nowcast décembre 2026 (MMDH)",
                "MAE nowcast en validation walk-forward (MMDH)",
                "MAE persistance sur les mêmes années (MMDH)",
                "Réduction d'erreur vs persistance",
                "Comparaison avec la prévision annuelle pure (50_v2)",
            ],
            "valeur": [
                juin_2026,
                round(ratio_2026, 4),
                round(nowcast_2026 / 1000, 2),
                round(mae_nowcast / 1000, 2),
                round(mae_persistance / 1000, 2),
                f"{100 * (mae_persistance - mae_nowcast) / mae_persistance:.1f} %",
                "94,79 MMDH (persistance annuelle, sans information 2026) -- "
                "le nowcast est plus élevé car juin 2026 est déjà nettement "
                "supérieur à juin 2025 au même point de l'année",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        validation.to_excel(writer, sheet_name="Validation walk-forward", index=False)
        ratio.rename("ratio_juin_decembre").reset_index().to_excel(
            writer, sheet_name="Ratios historiques", index=False
        )

    print(summary.to_string(index=False))
    print("\nValidation walk-forward :")
    print(validation.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
