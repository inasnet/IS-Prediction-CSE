"""Validation temporelle glissante des modèles naïfs et hybrides de l'IS."""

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
OUTPUT = Path("data/output/validation_temporelle_glissante_v27.xlsx")
BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
TARGET = "is_cible_t_plus_1"
FOLDS = [(2016, 2017), (2018, 2019), (2020, 2021), (2022, 2023), (2024, 2025)]


def make_features(df):
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    x["annee"] = df["annee"]
    return pd.concat([x, pd.get_dummies(df[["secteur", "type_comptes_resolu"]],
                                        dummy_na=True, dtype=float)], axis=1).fillna(0)


def reconstruct(current, correction, train_target, mode):
    low, high = np.quantile(train_target, [.01, .99])
    correction = np.clip(correction, low, high)
    pred = current + correction if mode == "delta" else np.expm1(np.log1p(current) + correction)
    return np.maximum(0, pred)


def scores(y, pred):
    den = np.abs(y) + np.abs(pred)
    return {"MAE_MAD": mean_absolute_error(y, pred),
            "RMSE_MAD": mean_squared_error(y, pred) ** .5,
            "sMAPE_pct": np.mean(np.where(den == 0, 0, 2*np.abs(y-pred)/den))*100,
            "R2": r2_score(y, pred) if len(y) > 1 else np.nan}


def main():
    df = pd.read_csv(SOURCE)
    x = make_features(df)
    y = df[TARGET].to_numpy(float)
    current = df["is_mad"].to_numpy(float)
    targets = {"delta": y-current, "growth": np.log1p(y)-np.log1p(current)}
    base_models = {
        "Ridge": make_pipeline(RobustScaler(), Ridge(alpha=30)),
        "Huber": make_pipeline(RobustScaler(), HuberRegressor(epsilon=1.5, alpha=1, max_iter=5000)),
        "RandomForest": RandomForestRegressor(n_estimators=500, min_samples_leaf=3,
                                               max_features=.8, random_state=42, n_jobs=-1),
        "ExtraTrees": ExtraTreesRegressor(n_estimators=500, min_samples_leaf=3,
                                           max_features=.8, random_state=42, n_jobs=-1),
    }
    rows, predictions = [], []
    for start, end in FOLDS:
        train = df["annee_cible"] < start
        test = df["annee_cible"].between(start, end)
        if train.sum() < 30 or test.sum() == 0:
            continue
        fold = f"{start}-{end}"
        pred_naive = current[test]
        rows.append({"fenetre": fold, "modele": "Naif_IS_t", "n_train": train.sum(),
                     "n_test": test.sum(), **scores(y[test], pred_naive)})
        for idx, actual, pred in zip(df.index[test], y[test], pred_naive):
            predictions.append({"fenetre": fold, "index_source": idx, "societe": df.at[idx, "societe"],
                                "annee_cible": df.at[idx, "annee_cible"], "modele": "Naif_IS_t",
                                "is_observe": actual, "is_predit": pred, "erreur_absolue": abs(actual-pred)})
        for mode, target in targets.items():
            for model_name, estimator in base_models.items():
                name = f"Hybride_{mode}_{model_name}"
                fitted = clone(estimator).fit(x.loc[train], target[train])
                correction = fitted.predict(x.loc[test])
                pred = reconstruct(current[test], correction, target[train], mode)
                rows.append({"fenetre": fold, "modele": name, "n_train": train.sum(),
                             "n_test": test.sum(), **scores(y[test], pred)})
                for idx, actual, value in zip(df.index[test], y[test], pred):
                    predictions.append({"fenetre": fold, "index_source": idx, "societe": df.at[idx, "societe"],
                                        "annee_cible": df.at[idx, "annee_cible"], "modele": name,
                                        "is_observe": actual, "is_predit": value,
                                        "erreur_absolue": abs(actual-value)})
    detail = pd.DataFrame(rows)
    preds = pd.DataFrame(predictions)
    aggregate = preds.groupby("modele").agg(
        observations=("is_observe", "size"), MAE_globale_MAD=("erreur_absolue", "mean")
    ).reset_index()
    fold_means = detail.groupby("modele").agg(MAE_moyenne_fenetres=("MAE_MAD", "mean"),
                                               ecart_type_MAE=("MAE_MAD", "std")).reset_index()
    aggregate = aggregate.merge(fold_means, on="modele")
    winners = detail.loc[detail.groupby("fenetre")["MAE_MAD"].idxmin(), ["fenetre", "modele", "MAE_MAD"]]
    win_counts = winners["modele"].value_counts().rename_axis("modele").reset_index(name="fenetres_gagnees")
    aggregate = aggregate.merge(win_counts, on="modele", how="left").fillna({"fenetres_gagnees": 0})
    aggregate = aggregate.sort_values("MAE_globale_MAD")
    naive_mae = aggregate.query("modele=='Naif_IS_t'")["MAE_globale_MAD"].iloc[0]
    aggregate["gain_vs_naif_pct"] = 100*(naive_mae-aggregate["MAE_globale_MAD"])/naive_mae
    summary = pd.DataFrame({"indicateur": ["Nombre de fenêtres", "Meilleur modèle global",
                                            "MAE naïve globale (MAD)", "Meilleure MAE globale (MAD)",
                                            "Gain global contre naïf (%)"],
                            "valeur": [detail["fenetre"].nunique(), aggregate.iloc[0]["modele"], naive_mae,
                                       aggregate.iloc[0]["MAE_globale_MAD"], aggregate.iloc[0]["gain_vs_naif_pct"]]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        aggregate.to_excel(writer, sheet_name="Classement global", index=False)
        detail.to_excel(writer, sheet_name="Resultats par fenetre", index=False)
        winners.to_excel(writer, sheet_name="Gagnants", index=False)
        preds.to_excel(writer, sheet_name="Predictions", index=False)
    print(summary.to_string(index=False))
    print("\nClassement global :")
    print(aggregate.head(6).to_string(index=False))
    print("\nGagnant de chaque fenêtre :")
    print(winners.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
