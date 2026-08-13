"""Actualise la prévision annuelle 2026 après l'observation réelle de juin."""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

BASE = Path("data/output/base_modelisation_is_global_v1.xlsx")
EX_ANTE = Path("data/output/previsions_finales_is_global_2026_v2.xlsx")
OUTPUT = Path("data/output/actualisation_is_global_2026_apres_juin.xlsx")
JUNE_REAL = 68.460  # MMDH, TGR à fin juin 2026.


def conformal_radius(errors, alpha=.20):
    values = np.sort(np.asarray(errors))
    rank = int(np.ceil((len(values) + 1) * (1 - alpha)))
    return values[min(rank, len(values)) - 1]


def main():
    semi = pd.read_excel(BASE, sheet_name="IS global semestriel")
    wide = semi.pivot(index="annee", columns="semestre", values="is_global_mmdh").dropna().reset_index()
    wide["ratio_juin_decembre"] = wide.S1 / wide.S2
    wide["ratio_retarde"] = wide.ratio_juin_decembre.shift(1)
    wide["croissance_decembre_retardee"] = wide.S2.pct_change().shift(1) * 100

    # Backtest : à chaque année, seuls les exercices antérieurs sont utilisés.
    rows = []
    for year in range(2015, 2026):
        train = wide[wide.annee < year].dropna(subset=["ratio_retarde", "croissance_decembre_retardee"])
        test = wide[wide.annee.eq(year)]
        if len(train) < 7 or len(test) != 1:
            continue
        ratio_model = make_pipeline(RobustScaler(), Ridge(alpha=10)).fit(
            train[["ratio_retarde", "croissance_decembre_retardee"]], train.ratio_juin_decembre)
        ratio_pred = ratio_model.predict(test[["ratio_retarde", "croissance_decembre_retardee"]])[0]
        direct_model = make_pipeline(RobustScaler(), Ridge(alpha=10)).fit(train[["S1"]], train.S2)
        candidates = {
            "Ratio_Ridge": test.S1.iloc[0] / ratio_pred,
            "Ratio_median": test.S1.iloc[0] / train.ratio_juin_decembre.median(),
            "Ratio_moyen": test.S1.iloc[0] / train.ratio_juin_decembre.mean(),
            "Regression_juin": direct_model.predict(test[["S1"]])[0],
        }
        for model, prediction in candidates.items():
            rows.append({"annee": year, "modele": model, "observe_decembre": test.S2.iloc[0],
                         "predit_decembre": prediction,
                         "erreur_absolue": abs(test.S2.iloc[0] - prediction)})

    backtest = pd.DataFrame(rows)
    ranking = backtest.groupby("modele").agg(
        observations=("annee", "size"), MAE_MMDH=("erreur_absolue", "mean"),
        RMSE_MMDH=("erreur_absolue", lambda x: np.sqrt(np.mean(x**2)))
    ).reset_index().sort_values("MAE_MMDH")
    best = ranking.iloc[0].modele

    valid = wide.dropna(subset=["ratio_retarde", "croissance_decembre_retardee"])
    growth_2025 = (wide.S2.iloc[-1] / wide.S2.iloc[-2] - 1) * 100
    if best == "Ratio_Ridge":
        model = make_pipeline(RobustScaler(), Ridge(alpha=10)).fit(
            valid[["ratio_retarde", "croissance_decembre_retardee"]], valid.ratio_juin_decembre)
        future = pd.DataFrame({"ratio_retarde": [wide.ratio_juin_decembre.iloc[-1]],
                               "croissance_decembre_retardee": [growth_2025]})
        ratio = model.predict(future)[0]
        nowcast = JUNE_REAL / ratio
    elif best == "Ratio_median":
        ratio = wide.ratio_juin_decembre.median(); nowcast = JUNE_REAL / ratio
    elif best == "Ratio_moyen":
        ratio = wide.ratio_juin_decembre.mean(); nowcast = JUNE_REAL / ratio
    else:
        model = make_pipeline(RobustScaler(), Ridge(alpha=10)).fit(wide[["S1"]], wide.S2)
        nowcast = model.predict(pd.DataFrame({"S1": [JUNE_REAL]}))[0]
        ratio = JUNE_REAL / nowcast

    errors = backtest.loc[backtest.modele.eq(best), "erreur_absolue"]
    radius = conformal_radius(errors)
    old = pd.read_excel(EX_ANTE, sheet_name="Previsions")
    ex_ante_annual = old.loc[old.echeance.eq("Décembre 2026"), "prevision_mmdh"].iloc[0]
    ex_ante_june = old.loc[old.echeance.eq("Juin 2026"), "prevision_mmdh"].iloc[0]
    summary = pd.DataFrame({"indicateur": [
        "Prévision juin ex ante (MMDH)", "Juin réel (MMDH)", "Erreur juin (MMDH)",
        "Erreur relative juin (%)", "Prévision annuelle ex ante (MMDH)",
        "Nowcast annuel après juin (MMDH)", "Révision du montant annuel (MMDH)",
        "Ratio juin/décembre prévu (%)", "Intervalle nowcast à 80 % (MMDH)", "Modèle retenu"],
        "valeur": [ex_ante_june, JUNE_REAL, abs(JUNE_REAL-ex_ante_june),
                   100*abs(JUNE_REAL-ex_ante_june)/JUNE_REAL, ex_ante_annual, nowcast,
                   nowcast-ex_ante_annual, ratio*100,
                   f"[{max(0, nowcast-radius):.3f}; {nowcast+radius:.3f}]", best]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        ranking.to_excel(writer, sheet_name="Classement", index=False)
        backtest.to_excel(writer, sheet_name="Backtest", index=False)
        wide.to_excel(writer, sheet_name="Historique", index=False)
    print(summary.to_string(index=False))
    print("\nClassement :")
    print(ranking.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
