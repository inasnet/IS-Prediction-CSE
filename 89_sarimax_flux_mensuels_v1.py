"""Teste un vrai SARIMAX sur les flux mensuels d'IS national (2018-2025), en walk-forward.

Contrairement au "ARX(1) fait main" du script 49 (qui faisait partie de la
comparaison à 17 spécifications retirée après audit), ce script utilise le
vrai modèle statsmodels.tsa.statespace.SARIMAX, sur les flux mensuels
d'IS (96 mois, seule série avec une saisonnalité claire -- pics de mars,
juin, septembre, décembre, calendrier des acomptes trimestriels).

Discipline anti-fuite :
- Grille d'ordres SARIMAX fixée avant tout résultat (voir GRILLE ci-dessous),
  petite et justifiée par des blocs standards (AR/MA réguliers et
  saisonniers), pas choisie après avoir vu quel ordre gagne au test.
- Pour chaque année test, l'ordre est sélectionné par AIC sur
  l'historique d'ENTRAÎNEMENT uniquement (mois antérieurs au 1er janvier de
  l'année testée) -- jamais sur les mois de l'année à prévoir.
- Walk-forward strict : le modèle prévoit les 12 mois de l'année Y sans
  utiliser aucune observation de l'année Y (contrairement au nowcast, qui
  utilise volontairement juin réel -- ici on teste un SARIMAX pur, comparable
  à la persistance).
"""

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

warnings.filterwarnings("ignore")

DATA = Path("data/output/is_tgr_flux_mensuels_2018_2025.csv")
OUTPUT = Path("data/output/resultats_sarimax_flux_mensuels_v1.xlsx")

GRILLE_ORDRE = [(1, 0, 0), (0, 0, 1), (1, 0, 1)]
GRILLE_ORDRE_SAISONNIER = [(1, 1, 0), (0, 1, 1), (1, 1, 1)]
PERIODE = 12
MIN_MOIS_ENTRAINEMENT = 36  # 3 ans, minimum pour identifier une saisonnalité annuelle


def previsions_plausibles(previsions: np.ndarray, serie_train: pd.Series) -> bool:
    """Rejette les prévisions non finies ou dont l'ordre de grandeur est absurde
    (racines explosives, possibles même avec un AIC d'entraînement bas sur une
    série courte) -- même logique de garde-fou que les clips de quantile
    utilisés ailleurs dans le projet (46-88)."""
    if not np.all(np.isfinite(previsions)):
        return False
    borne = 20 * serie_train.abs().max()
    return bool(np.all(np.abs(previsions) < borne))


def choisir_ordre(serie_train: pd.Series) -> tuple[tuple, tuple, float]:
    meilleur_aic = np.inf
    meilleur = None
    for ordre in GRILLE_ORDRE:
        for ordre_saisonnier in GRILLE_ORDRE_SAISONNIER:
            try:
                model = SARIMAX(
                    serie_train, order=ordre, seasonal_order=ordre_saisonnier + (PERIODE,),
                    enforce_stationarity=True, enforce_invertibility=True,
                )
                fit = model.fit(disp=False)
                prevision_test = fit.forecast(steps=12).to_numpy()
                if not previsions_plausibles(prevision_test, serie_train):
                    continue
                if fit.aic < meilleur_aic:
                    meilleur_aic = fit.aic
                    meilleur = (ordre, ordre_saisonnier)
            except Exception:
                continue
    return meilleur[0], meilleur[1], meilleur_aic


def main() -> None:
    df = pd.read_csv(DATA)
    df["date"] = pd.to_datetime(df["annee"].astype(str) + "-" + df["mois"].astype(str) + "-01")
    df = df.sort_values("date").reset_index(drop=True)
    flux = df.set_index("date")["is_flux_mensuel_brut_mdh"].asfreq("MS")

    annees_disponibles = sorted(df["annee"].unique())
    annees_test = [a for a in annees_disponibles if (a - annees_disponibles[0]) * 12 >= MIN_MOIS_ENTRAINEMENT]

    cumule_decembre = df.loc[df["mois"].eq(12)].set_index("annee")["is_cumule_brut_mdh"]

    rows = []
    for annee in annees_test:
        limite_train = pd.Timestamp(f"{annee}-01-01")
        serie_train = flux[flux.index < limite_train]
        if len(serie_train) < MIN_MOIS_ENTRAINEMENT:
            continue

        ordre, ordre_saisonnier, aic = choisir_ordre(serie_train)

        model = SARIMAX(
            serie_train, order=ordre, seasonal_order=ordre_saisonnier + (PERIODE,),
            enforce_stationarity=True, enforce_invertibility=True,
        )
        fit = model.fit(disp=False)
        prevision_flux = fit.forecast(steps=12)
        if not previsions_plausibles(prevision_flux.to_numpy(), serie_train):
            print(f"{annee} -> ordre retenu {ordre}{ordre_saisonnier} donne une prévision non plausible, année ignorée")
            continue
        prevision_cumul_decembre = float(prevision_flux.sum())

        persistance = cumule_decembre.get(annee - 1, np.nan)
        observe = cumule_decembre.get(annee, np.nan)
        if pd.isna(observe) or pd.isna(persistance):
            continue

        rows.append(
            {
                "annee": annee, "ordre": str(ordre), "ordre_saisonnier": str(ordre_saisonnier), "aic_train": aic,
                "observe_mdh": observe, "predit_sarimax_mdh": prevision_cumul_decembre,
                "predit_naif_mdh": persistance,
                "erreur_sarimax_mdh": abs(observe - prevision_cumul_decembre),
                "erreur_naif_mdh": abs(observe - persistance),
            }
        )
        print(f"{annee} -> ordre={ordre}{ordre_saisonnier} (AIC={aic:.1f}) : SARIMAX={prevision_cumul_decembre:.0f} | naif={persistance:.0f} | reel={observe:.0f}")

    resultats = pd.DataFrame(rows)
    if resultats.empty:
        print("Aucune année évaluable.")
        return

    mae_sarimax = resultats["erreur_sarimax_mdh"].mean()
    mae_naif = resultats["erreur_naif_mdh"].mean()
    gain_pct = 100 * (mae_naif - mae_sarimax) / mae_naif
    n_gagnantes = int((resultats["erreur_sarimax_mdh"] < resultats["erreur_naif_mdh"]).sum())

    resume = pd.DataFrame(
        {
            "indicateur": [
                "Années évaluées", "MAE naïf (MMDH)", "MAE SARIMAX (MMDH)",
                "Gain vs naïf (%)", "Années où SARIMAX bat le naïf",
            ],
            "valeur": [
                len(resultats), round(mae_naif / 1000, 3), round(mae_sarimax / 1000, 3),
                round(gain_pct, 1), f"{n_gagnantes}/{len(resultats)}",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        resultats.to_excel(writer, sheet_name="Predictions", index=False)

    print("\n" + resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
