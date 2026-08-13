"""Teste si le ML peut améliorer la prévision naïve de l'IS.

Au lieu de prédire directement un montant très hétérogène, les modèles apprennent
soit la correction IS(t+1)-IS(t), soit la croissance logarithmique. Le choix est
fait sur 2020-2022, puis évalué sur le test temporel 2023-2025.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler


SOURCE = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUT_XLSX = Path("data/output/resultats_modeles_hybrides_v27.xlsx")
OUT_CSV = Path("data/output/predictions_hybrides_test_v27.csv")
BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
TARGET = "is_cible_t_plus_1"


def evaluate(y, pred):
    den = np.abs(y) + np.abs(pred)
    smape = np.mean(np.where(den == 0, 0, 2 * np.abs(y-pred) / den)) * 100
    return {"MAE_MAD": mean_absolute_error(y, pred),
            "RMSE_MAD": mean_squared_error(y, pred) ** .5,
            "sMAPE_pct": smape, "R2": r2_score(y, pred)}


def features(df):
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    scale = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / scale
    x["cp_sur_ca"] = df["capitaux_propres"] / scale
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / scale
    x["annee"] = df["annee"]
    cats = pd.get_dummies(df[["secteur", "type_comptes_resolu"]], dummy_na=True, dtype=float)
    return pd.concat([x, cats], axis=1).replace([np.inf, -np.inf], np.nan).fillna(0)


def reconstruct(current_is, correction, target_train, mode):
    """Évite les extrapolations absurdes avec des bornes apprises sur le passé."""
    low, high = np.quantile(target_train, [.01, .99])
    correction = np.clip(correction, low, high)
    if mode == "delta":
        pred = current_is + correction
    else:
        pred = np.expm1(np.log1p(current_is) + correction)
    return np.maximum(0, pred)


def main():
    df = pd.read_csv(SOURCE)
    x = features(df)
    train = df["echantillon"].eq("entrainement")
    val = df["echantillon"].eq("validation")
    test = df["echantillon"].eq("test")
    dev = train | val
    y = df[TARGET].to_numpy(float)
    current = df["is_mad"].to_numpy(float)
    delta = y - current
    log_growth = np.log1p(y) - np.log1p(current)

    estimators = {
        "Ridge": make_pipeline(RobustScaler(), Ridge(alpha=30.0)),
        "Huber": make_pipeline(RobustScaler(), HuberRegressor(epsilon=1.5, alpha=1.0, max_iter=5000)),
        "RandomForest": RandomForestRegressor(n_estimators=700, min_samples_leaf=3,
                                               max_features=.8, random_state=42, n_jobs=-1),
        "ExtraTrees": ExtraTreesRegressor(n_estimators=700, min_samples_leaf=3,
                                           max_features=.8, random_state=42, n_jobs=-1),
    }
    candidates = {}
    for name, estimator in estimators.items():
        candidates[f"Hybride_delta_{name}"] = (estimator, delta, "delta")
        candidates[f"Hybride_croissance_{name}"] = (estimator, log_growth, "growth")

    rows = [{"modele": "Naif_IS_t", "jeu": "validation",
             **evaluate(y[val], current[val])}]
    for name, (model, target, mode) in candidates.items():
        fitted = clone(model).fit(x.loc[train], target[train])
        correction = fitted.predict(x.loc[val])
        pred = reconstruct(current[val], correction, target[train], mode)
        rows.append({"modele": name, "jeu": "validation", **evaluate(y[val], pred)})

    results = pd.DataFrame(rows).sort_values("MAE_MAD")
    # La référence naïve peut légitimement rester gagnante.
    selected = results.iloc[0]["modele"]
    predictions = df.loc[test, ["societe", "secteur", "annee", "annee_cible",
                                "type_comptes_resolu", "is_mad", TARGET]].copy()
    predictions["prediction_naive"] = current[test]
    rows.append({"modele": "Naif_IS_t", "jeu": "test", **evaluate(y[test], current[test])})

    for name, (model, target, mode) in candidates.items():
        fitted = clone(model).fit(x.loc[dev], target[dev])
        correction = fitted.predict(x.loc[test])
        pred = reconstruct(current[test], correction, target[dev], mode)
        predictions[f"prediction_{name}"] = pred
        rows.append({"modele": name, "jeu": "test", **evaluate(y[test], pred)})

    predictions["modele_selectionne"] = selected
    predictions["prediction_finale"] = (predictions["prediction_naive"] if selected == "Naif_IS_t"
                                        else predictions[f"prediction_{selected}"])
    predictions["erreur_absolue_finale"] = abs(predictions[TARGET] - predictions["prediction_finale"])
    results = pd.DataFrame(rows).sort_values(["jeu", "MAE_MAD"])
    val_naive = results.query("jeu=='validation' and modele=='Naif_IS_t'").iloc[0]["MAE_MAD"]
    val_best = results.query("jeu=='validation'").iloc[0]
    test_naive = results.query("jeu=='test' and modele=='Naif_IS_t'").iloc[0]["MAE_MAD"]
    test_selected = results.query("jeu=='test' and modele==@selected").iloc[0]
    summary = pd.DataFrame({"indicateur": [
        "Modèle choisi sur validation", "MAE naïve validation (MAD)",
        "MAE meilleure validation (MAD)", "Gain validation (%)", "MAE naïve test (MAD)",
        "MAE modèle choisi test (MAD)", "Gain test (%)", "R2 modèle choisi test"],
        "valeur": [selected, val_naive, val_best["MAE_MAD"],
                   100*(val_naive-val_best["MAE_MAD"])/val_naive, test_naive,
                   test_selected["MAE_MAD"], 100*(test_naive-test_selected["MAE_MAD"])/test_naive,
                   test_selected["R2"]]})
    predictions.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        results.to_excel(writer, sheet_name="Comparaison", index=False)
        predictions.to_excel(writer, sheet_name="Predictions test", index=False)
    print(summary.to_string(index=False))
    print("\nTop validation :")
    print(results.query("jeu=='validation'").head(5).to_string(index=False))
    print("\nTop test (analyse secondaire) :")
    print(results.query("jeu=='test'").head(5).to_string(index=False))
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__ == "__main__":
    main()
