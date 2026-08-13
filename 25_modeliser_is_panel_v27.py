"""Compare plusieurs modèles pour prévoir l'IS annuel à t+1.

Principes méthodologiques : découpage chronologique, sélection du modèle sur la
validation uniquement, test final 2023--2025, et comparaison systématique avec
la référence naïve (IS futur = IS courant).
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler


SOURCE = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUT_XLSX = Path("data/output/resultats_modelisation_is_v27.xlsx")
OUT_CSV = Path("data/output/predictions_test_is_v27.csv")
FEATURES = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
TARGET = "is_cible_t_plus_1"


def smape(y, pred):
    denominator = np.abs(y) + np.abs(pred)
    return float(np.mean(np.where(denominator == 0, 0, 2 * np.abs(pred - y) / denominator)) * 100)


def metrics(y, pred):
    return {
        "MAE_MAD": mean_absolute_error(y, pred),
        "RMSE_MAD": mean_squared_error(y, pred) ** 0.5,
        "sMAPE_pct": smape(y, pred),
        "R2": r2_score(y, pred),
    }


def prepare(df):
    """Ajoute des transformations stables face aux très grands écarts d'échelle."""
    x = df[FEATURES].copy()
    for col in FEATURES:
        # La transformation signée accepte aussi les capitaux propres négatifs.
        x[f"signed_log_{col}"] = np.sign(x[col]) * np.log1p(np.abs(x[col]))
    x["annee"] = df["annee"]
    categories = pd.get_dummies(df[["secteur", "type_comptes_resolu"]], dummy_na=True, dtype=float)
    return pd.concat([x.reset_index(drop=True), categories.reset_index(drop=True)], axis=1)


def main():
    data = pd.read_csv(SOURCE)
    x_all = prepare(data)
    train_mask = data["echantillon"].eq("entrainement")
    val_mask = data["echantillon"].eq("validation")
    test_mask = data["echantillon"].eq("test")
    y = data[TARGET].to_numpy(float)

    # Les modèles logarithmiques limitent la domination des très grandes sociétés.
    log_target = dict(func=np.log1p, inverse_func=np.expm1, check_inverse=False)
    candidates = {
        "Ridge_log": TransformedTargetRegressor(
            regressor=make_pipeline(RobustScaler(), Ridge(alpha=10.0)), **log_target),
        "ElasticNet_log": TransformedTargetRegressor(
            regressor=make_pipeline(RobustScaler(), ElasticNet(alpha=0.01, l1_ratio=0.2, max_iter=30000)),
            **log_target),
        "RandomForest_log": TransformedTargetRegressor(
            regressor=RandomForestRegressor(n_estimators=500, min_samples_leaf=2, max_features=0.8,
                                            random_state=42, n_jobs=-1), **log_target),
        "ExtraTrees_log": TransformedTargetRegressor(
            regressor=ExtraTreesRegressor(n_estimators=500, min_samples_leaf=2, max_features=0.8,
                                          random_state=42, n_jobs=-1), **log_target),
        "HistGradientBoosting_log": TransformedTargetRegressor(
            regressor=HistGradientBoostingRegressor(max_iter=300, learning_rate=0.04,
                                                    max_leaf_nodes=10, l2_regularization=1.0,
                                                    random_state=42), **log_target),
    }

    rows = []
    fitted_validation = {}
    # Le naïf constitue le seuil minimal qu'un modèle utile doit dépasser.
    for split, mask in [("validation", val_mask), ("test", test_mask)]:
        rows.append({"modele": "Naif_IS_t", "jeu": split, **metrics(y[mask], data.loc[mask, "is_mad"])})

    for name, model in candidates.items():
        fitted = clone(model).fit(x_all.loc[train_mask], y[train_mask])
        fitted_validation[name] = fitted
        pred_val = np.maximum(0, fitted.predict(x_all.loc[val_mask]))
        rows.append({"modele": name, "jeu": "validation", **metrics(y[val_mask], pred_val)})

    scores = pd.DataFrame(rows)
    best_name = scores.query("jeu == 'validation' and modele != 'Naif_IS_t'").sort_values("MAE_MAD").iloc[0]["modele"]

    # Après la sélection sur 2020--2022, réentraînement sur tout le passé disponible.
    development_mask = train_mask | val_mask
    predictions = data.loc[test_mask, ["societe", "secteur", "annee", "annee_cible",
                                       "type_comptes_resolu", "is_mad", TARGET]].copy()
    for name, model in candidates.items():
        final_model = clone(model).fit(x_all.loc[development_mask], y[development_mask])
        pred = np.maximum(0, final_model.predict(x_all.loc[test_mask]))
        predictions[f"prediction_{name}"] = pred
        scores.loc[len(scores)] = {"modele": name, "jeu": "test", **metrics(y[test_mask], pred)}
    predictions["prediction_naive"] = predictions["is_mad"]
    predictions["modele_selectionne_validation"] = best_name
    predictions["prediction_finale"] = predictions[f"prediction_{best_name}"]
    predictions["erreur_absolue_finale"] = np.abs(predictions[TARGET] - predictions["prediction_finale"])

    test_naive_mae = scores.query("jeu == 'test' and modele == 'Naif_IS_t'")["MAE_MAD"].iloc[0]
    final_test = scores.query("jeu == 'test' and modele == @best_name").iloc[0]
    summary = pd.DataFrame({
        "indicateur": ["Modèle sélectionné sur validation", "Observations entraînement+validation",
                       "Observations test", "MAE naïve test (MAD)", "MAE modèle final test (MAD)",
                       "Gain MAE contre naïf (%)", "sMAPE modèle final test (%)", "R2 modèle final test"],
        "valeur": [best_name, int(development_mask.sum()), int(test_mask.sum()), test_naive_mae,
                   final_test["MAE_MAD"], 100 * (test_naive_mae-final_test["MAE_MAD"])/test_naive_mae,
                   final_test["sMAPE_pct"], final_test["R2"]],
    })
    scores = scores.sort_values(["jeu", "MAE_MAD"])
    predictions.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        scores.to_excel(writer, sheet_name="Comparaison", index=False)
        predictions.to_excel(writer, sheet_name="Predictions test", index=False)
        scores.query("jeu == 'test'").to_excel(writer, sheet_name="Resultats test", index=False)
    print(summary.to_string(index=False))
    print("\nClassement sur le test (informatif, sélection faite sur validation) :")
    print(scores.query("jeu == 'test'").to_string(index=False))
    print(f"\nCréés : {OUT_XLSX} et {OUT_CSV}")


if __name__ == "__main__":
    main()
