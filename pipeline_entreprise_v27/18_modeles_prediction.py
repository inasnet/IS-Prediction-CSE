"""
18_modeles_prediction.py

Modélisation robuste de l'IS à t+1 avec découpage temporel strict.

Expériences :
1. structurel_complet
   - 122 observations environ
   - variables structurelles

2. structurel_sur_echantillon_etendu
   - variables structurelles
   - uniquement sur les paires communes au scénario étendu

3. etendu
   - mêmes paires communes
   - variables structurelles + résultat avant impôt + résultat net

Découpage :
- apprentissage : années cibles <= 2021
- validation     : années cibles 2022-2023
- test           : années cibles 2024-2025

Principe :
- les hyperparamètres sont choisis uniquement sur le jeu de validation ;
- le jeu de test n'est jamais utilisé pour sélectionner un modèle ;
- après sélection, le modèle est réentraîné sur apprentissage + validation ;
- l'évaluation finale est faite une seule fois sur le test.

Modèles :
- Persistance : IS_{t+1} = IS_t
- Moyenne historique par entreprise
- Médiane historique par entreprise
- Régression linéaire
- Ridge
- Lasso
- Elastic Net
- Random Forest
- Extra Trees
- Gradient Boosting
- HistGradientBoosting

Toutes les métriques sont calculées sur l'échelle originale en MAD.
Le script n'utilise pas la transformation log1p, afin d'éviter les
extrapolations exponentielles instables observées précédemment.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
import warnings
from pathlib import Path
from typing import Iterable

import matplotlib

# Backend non interactif : évite les erreurs Tkinter sous Windows.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler


warnings.filterwarnings(
    "ignore",
    category=UserWarning,
)
warnings.filterwarnings(
    "ignore",
    category=RuntimeWarning,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"
RESULTS_DIR = OUTPUT_DIR / "modeles_prediction_v27"

STRUCTURAL_PATTERN = "echantillon_t_plus_1_structurel_v*.csv"
EXTENDED_PATTERN = "echantillon_t_plus_1_etendu_v*.csv"

TARGET_CANDIDATES = [
    "is_cible_t_plus_1",
    "is_t_plus_1",
    "is_t1",
    "is_t+1",
    "is_annee_suivante",
]

CURRENT_IS_CANDIDATES = [
    "is_mad",
    "is_t",
    "impot_societes",
]

COMPANY_CANDIDATES = [
    "societe",
    "entreprise",
    "company",
    "raison_sociale",
]

YEAR_T_CANDIDATES = [
    "annee",
    "annee_t",
    "year",
]

YEAR_TARGET_CANDIDATES = [
    "annee_cible",
    "annee_t_plus_1",
    "annee_t1",
    "target_year",
]

SPLIT_CANDIDATES = [
    "decoupage_temporel",
    "split",
    "jeu",
    "sample",
]

LEAKAGE_PATTERNS = (
    r"^is_cible_t_plus_1$",
    r"^variation_is_cible$",
    r"^annee_cible$",
    r"cible",
    r"target",
)

NON_FEATURE_PATTERNS = (
    r"^index$",
    r"^id$",
    r"identifiant",
    r"version",
    r"scenario",
    r"decoupage",
    r"split",
    r"manquant$",
)


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )
    text = text.lower().strip()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def latest_version_key(path: Path) -> tuple[int, float]:
    match = re.search(
        r"_v(\d+)",
        path.stem,
        flags=re.IGNORECASE,
    )
    version = int(match.group(1)) if match else -1
    return version, path.stat().st_mtime


def find_latest_file(
    pattern: str,
    explicit_path: str | None,
) -> Path:
    if explicit_path:
        path = Path(explicit_path)

        if not path.is_absolute():
            path = PROJECT_ROOT / path

        if not path.exists():
            raise FileNotFoundError(
                f"Fichier introuvable : {path}"
            )

        return path

    candidates = list(OUTPUT_DIR.glob(pattern))

    if not candidates:
        raise FileNotFoundError(
            f"Aucun fichier trouvé avec le motif : "
            f"{OUTPUT_DIR / pattern}"
        )

    return max(candidates, key=latest_version_key)


def read_csv_robust(path: Path) -> pd.DataFrame:
    attempts = [
        {
            "encoding": "utf-8-sig",
            "sep": None,
            "engine": "python",
        },
        {
            "encoding": "utf-8",
            "sep": None,
            "engine": "python",
        },
        {
            "encoding": "latin-1",
            "sep": None,
            "engine": "python",
        },
    ]

    errors: list[str] = []

    for kwargs in attempts:
        try:
            dataframe = pd.read_csv(path, **kwargs)

            if dataframe.shape[1] > 1:
                return dataframe

        except Exception as error:
            errors.append(f"{kwargs}: {error}")

    raise RuntimeError(
        f"Impossible de lire {path}.\n"
        + "\n".join(errors)
    )


def find_column(
    columns: Iterable[str],
    candidates: Iterable[str],
    required: bool = False,
) -> str | None:
    normalized_columns = {
        normalize_name(column): column
        for column in columns
    }

    for candidate in candidates:
        normalized_candidate = normalize_name(candidate)

        if normalized_candidate in normalized_columns:
            return normalized_columns[normalized_candidate]

    for candidate in candidates:
        normalized_candidate = normalize_name(candidate)

        for normalized_column, original_column in (
            normalized_columns.items()
        ):
            if normalized_candidate and (
                normalized_candidate in normalized_column
                or normalized_column in normalized_candidate
            ):
                return original_column

    if required:
        raise KeyError(
            "Colonne requise introuvable. "
            "Candidats testés : "
            + ", ".join(candidates)
        )

    return None


def coerce_numeric_columns(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    result = dataframe.copy()

    for column in result.columns:
        if pd.api.types.is_numeric_dtype(result[column]):
            continue

        series = result[column]

        cleaned = (
            series.astype("string")
            .str.replace("\u202f", "", regex=False)
            .str.replace("\xa0", "", regex=False)
            .str.replace(" ", "", regex=False)
            .str.replace(",", ".", regex=False)
            .str.replace(
                r"^\((.*)\)$",
                r"-\1",
                regex=True,
            )
            .replace(
                {
                    "": pd.NA,
                    "nan": pd.NA,
                    "None": pd.NA,
                    "-": pd.NA,
                }
            )
        )

        converted = pd.to_numeric(
            cleaned,
            errors="coerce",
        )

        original_non_missing = series.notna().sum()

        if original_non_missing == 0:
            continue

        conversion_rate = (
            converted.notna().sum()
            / original_non_missing
        )

        if conversion_rate >= 0.90:
            result[column] = converted

    return result


def is_leakage_column(
    column: str,
    target: str,
) -> bool:
    normalized = normalize_name(column)

    if column == target:
        return True

    return any(
        re.search(pattern, normalized)
        for pattern in LEAKAGE_PATTERNS
    )


def select_numeric_features(
    dataframe: pd.DataFrame,
    target: str,
    year_t: str,
    year_target: str,
) -> list[str]:
    numeric_columns = list(
        dataframe.select_dtypes(
            include=[np.number, "bool"]
        ).columns
    )

    selected: list[str] = []

    for column in numeric_columns:
        normalized = normalize_name(column)

        if column in {
            target,
            year_t,
            year_target,
        }:
            continue

        if is_leakage_column(column, target):
            continue

        if any(
            re.search(pattern, normalized)
            for pattern in NON_FEATURE_PATTERNS
        ):
            continue

        selected.append(column)

    return selected


def prepare_experiment(
    dataframe: pd.DataFrame,
    experiment_name: str,
    file_path: Path,
) -> dict[str, object]:
    dataframe = dataframe.copy()

    target = find_column(
        dataframe.columns,
        TARGET_CANDIDATES,
        required=True,
    )
    current_is = find_column(
        dataframe.columns,
        CURRENT_IS_CANDIDATES,
        required=True,
    )
    company = find_column(
        dataframe.columns,
        COMPANY_CANDIDATES,
        required=True,
    )
    year_t = find_column(
        dataframe.columns,
        YEAR_T_CANDIDATES,
        required=True,
    )
    year_target = find_column(
        dataframe.columns,
        YEAR_TARGET_CANDIDATES,
        required=True,
    )
    split = find_column(
        dataframe.columns,
        SPLIT_CANDIDATES,
    )

    for column in [
        target,
        current_is,
        year_t,
        year_target,
    ]:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    features = select_numeric_features(
        dataframe=dataframe,
        target=target,
        year_t=year_t,
        year_target=year_target,
    )

    if current_is not in features:
        features.insert(0, current_is)

    dataframe = dataframe.sort_values(
        [
            year_target,
            company,
            year_t,
        ]
    ).reset_index(drop=True)

    return {
        "name": experiment_name,
        "file_path": file_path,
        "df": dataframe,
        "target": target,
        "current_is": current_is,
        "company": company,
        "year_t": year_t,
        "year_target": year_target,
        "split": split,
        "features": features,
    }


def make_common_structural_experiment(
    structural: dict[str, object],
    extended: dict[str, object],
) -> dict[str, object]:
    structural_df = structural["df"].copy()
    extended_df = extended["df"].copy()

    common_keys = (
        extended_df[
            [
                extended["company"],
                extended["year_t"],
            ]
        ]
        .drop_duplicates()
        .rename(
            columns={
                extended["company"]: "__company_key",
                extended["year_t"]: "__year_key",
            }
        )
    )

    common_structural = structural_df.merge(
        common_keys,
        left_on=[
            structural["company"],
            structural["year_t"],
        ],
        right_on=[
            "__company_key",
            "__year_key",
        ],
        how="inner",
    ).drop(
        columns=[
            "__company_key",
            "__year_key",
        ]
    )

    result = dict(structural)
    result["name"] = "structurel_sur_echantillon_etendu"
    result["df"] = common_structural.sort_values(
        [
            structural["year_target"],
            structural["company"],
            structural["year_t"],
        ]
    ).reset_index(drop=True)

    return result


def split_masks(
    dataframe: pd.DataFrame,
    year_target: str,
    split_column: str | None,
) -> dict[str, pd.Series]:
    if split_column:
        normalized = (
            dataframe[split_column]
            .astype("string")
            .str.lower()
            .str.strip()
        )

        train_mask = normalized.str.contains(
            "train|apprentissage",
            regex=True,
            na=False,
        )
        validation_mask = normalized.str.contains(
            "valid",
            regex=True,
            na=False,
        )
        test_mask = normalized.str.contains(
            "test",
            regex=True,
            na=False,
        )

        if (
            train_mask.any()
            and validation_mask.any()
            and test_mask.any()
        ):
            return {
                "train": train_mask,
                "validation": validation_mask,
                "test": test_mask,
            }

    years = pd.to_numeric(
        dataframe[year_target],
        errors="coerce",
    )

    return {
        "train": years <= 2021,
        "validation": years.between(
            2022,
            2023,
            inclusive="both",
        ),
        "test": years.between(
            2024,
            2025,
            inclusive="both",
        ),
    }


def smape(
    actual: np.ndarray,
    predicted: np.ndarray,
) -> float:
    denominator = (
        np.abs(actual)
        + np.abs(predicted)
    )

    valid = denominator > 0

    if not valid.any():
        return np.nan

    return float(
        100
        * np.mean(
            2
            * np.abs(predicted[valid] - actual[valid])
            / denominator[valid]
        )
    )


def calculate_metrics(
    actual: np.ndarray,
    predicted: np.ndarray,
) -> dict[str, float]:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    valid = (
        np.isfinite(actual)
        & np.isfinite(predicted)
    )

    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) == 0:
        return {
            "n": 0,
            "mae": np.nan,
            "rmse": np.nan,
            "medae": np.nan,
            "r2": np.nan,
            "smape_pct": np.nan,
            "biais_moyen": np.nan,
        }

    return {
        "n": int(len(actual)),
        "mae": mean_absolute_error(
            actual,
            predicted,
        ),
        "rmse": math.sqrt(
            mean_squared_error(
                actual,
                predicted,
            )
        ),
        "medae": median_absolute_error(
            actual,
            predicted,
        ),
        "r2": (
            r2_score(actual, predicted)
            if len(actual) >= 2
            else np.nan
        ),
        "smape_pct": smape(
            actual,
            predicted,
        ),
        "biais_moyen": float(
            np.mean(predicted - actual)
        ),
    }


def expanding_company_statistic(
    dataframe: pd.DataFrame,
    company: str,
    year_t: str,
    current_is: str,
    statistic: str,
) -> pd.Series:
    working = dataframe[
        [
            company,
            year_t,
            current_is,
        ]
    ].copy()

    working["__original_index"] = working.index

    working = working.sort_values(
        [
            company,
            year_t,
            "__original_index",
        ]
    )

    grouped = working.groupby(
        company,
        sort=False,
    )[current_is]

    if statistic == "mean":
        values = grouped.expanding().mean()
    elif statistic == "median":
        values = grouped.expanding().median()
    else:
        raise ValueError(
            f"Statistique non prise en charge : "
            f"{statistic}"
        )

    working["__prediction"] = (
        values.reset_index(
            level=0,
            drop=True,
        ).to_numpy()
    )

    return (
        working
        .set_index("__original_index")["__prediction"]
        .reindex(dataframe.index)
    )


def baseline_predictions(
    experiment: dict[str, object],
) -> dict[str, pd.Series]:
    dataframe = experiment["df"]

    return {
        "Persistance_IS_t": pd.to_numeric(
            dataframe[experiment["current_is"]],
            errors="coerce",
        ),
        "Moyenne_historique_entreprise": (
            expanding_company_statistic(
                dataframe=dataframe,
                company=experiment["company"],
                year_t=experiment["year_t"],
                current_is=experiment["current_is"],
                statistic="mean",
            )
        ),
        "Mediane_historique_entreprise": (
            expanding_company_statistic(
                dataframe=dataframe,
                company=experiment["company"],
                year_t=experiment["year_t"],
                current_is=experiment["current_is"],
                statistic="median",
            )
        ),
    }


def linear_pipeline(
    estimator: object,
) -> Pipeline:
    return Pipeline(
        steps=[
            (
                "imputation",
                SimpleImputer(
                    strategy="median",
                ),
            ),
            (
                "scaling",
                StandardScaler(),
            ),
            (
                "model",
                estimator,
            ),
        ]
    )


def robust_linear_pipeline(
    estimator: object,
) -> Pipeline:
    return Pipeline(
        steps=[
            (
                "imputation",
                SimpleImputer(
                    strategy="median",
                ),
            ),
            (
                "scaling",
                RobustScaler(),
            ),
            (
                "model",
                estimator,
            ),
        ]
    )


def tree_pipeline(
    estimator: object,
) -> Pipeline:
    return Pipeline(
        steps=[
            (
                "imputation",
                SimpleImputer(
                    strategy="median",
                ),
            ),
            (
                "model",
                estimator,
            ),
        ]
    )


def candidate_models() -> dict[
    str,
    list[tuple[object, dict[str, object]]],
]:
    return {
        "Regression_lineaire": [
            (
                linear_pipeline(
                    LinearRegression()
                ),
                {},
            ),
        ],
        "Ridge": [
            (
                linear_pipeline(
                    Ridge(alpha=alpha)
                ),
                {"alpha": alpha},
            )
            for alpha in [
                0.01,
                0.1,
                1.0,
                10.0,
                100.0,
                1000.0,
            ]
        ],
        "Lasso": [
            (
                robust_linear_pipeline(
                    Lasso(
                        alpha=alpha,
                        max_iter=100000,
                        random_state=42,
                    )
                ),
                {"alpha": alpha},
            )
            for alpha in [
                0.01,
                0.1,
                1.0,
                10.0,
                100.0,
                1000.0,
                1e4,
                1e5,
                1e6,
                1e7,
            ]
        ],
        "ElasticNet": [
            (
                robust_linear_pipeline(
                    ElasticNet(
                        alpha=alpha,
                        l1_ratio=l1_ratio,
                        max_iter=100000,
                        random_state=42,
                    )
                ),
                {
                    "alpha": alpha,
                    "l1_ratio": l1_ratio,
                },
            )
            for alpha in [
                0.01,
                0.1,
                1.0,
                10.0,
                100.0,
                1000.0,
                1e4,
                1e5,
                1e6,
            ]
            for l1_ratio in [
                0.1,
                0.5,
                0.9,
            ]
        ],
        "RandomForest": [
            (
                tree_pipeline(
                    RandomForestRegressor(
                        n_estimators=500,
                        max_depth=max_depth,
                        min_samples_leaf=min_samples_leaf,
                        max_features=max_features,
                        random_state=42,
                        n_jobs=1,
                    )
                ),
                {
                    "max_depth": max_depth,
                    "min_samples_leaf": min_samples_leaf,
                    "max_features": max_features,
                },
            )
            for max_depth in [
                2,
                3,
                None,
            ]
            for min_samples_leaf in [
                2,
                4,
                6,
            ]
            for max_features in [
                0.7,
                1.0,
            ]
        ],
        "ExtraTrees": [
            (
                tree_pipeline(
                    ExtraTreesRegressor(
                        n_estimators=500,
                        max_depth=max_depth,
                        min_samples_leaf=min_samples_leaf,
                        max_features=max_features,
                        random_state=42,
                        n_jobs=1,
                    )
                ),
                {
                    "max_depth": max_depth,
                    "min_samples_leaf": min_samples_leaf,
                    "max_features": max_features,
                },
            )
            for max_depth in [
                2,
                3,
                None,
            ]
            for min_samples_leaf in [
                2,
                4,
                6,
            ]
            for max_features in [
                0.7,
                1.0,
            ]
        ],
        "GradientBoosting": [
            (
                tree_pipeline(
                    GradientBoostingRegressor(
                        n_estimators=n_estimators,
                        learning_rate=learning_rate,
                        max_depth=max_depth,
                        min_samples_leaf=min_samples_leaf,
                        loss="huber",
                        random_state=42,
                    )
                ),
                {
                    "n_estimators": n_estimators,
                    "learning_rate": learning_rate,
                    "max_depth": max_depth,
                    "min_samples_leaf": min_samples_leaf,
                    "loss": "huber",
                },
            )
            for n_estimators in [
                50,
                100,
                200,
            ]
            for learning_rate in [
                0.02,
                0.05,
                0.1,
            ]
            for max_depth in [
                1,
                2,
            ]
            for min_samples_leaf in [
                3,
                5,
            ]
        ],
        "HistGradientBoosting": [
            (
                tree_pipeline(
                    HistGradientBoostingRegressor(
                        learning_rate=learning_rate,
                        max_iter=max_iter,
                        max_leaf_nodes=max_leaf_nodes,
                        min_samples_leaf=min_samples_leaf,
                        l2_regularization=l2_regularization,
                        random_state=42,
                    )
                ),
                {
                    "learning_rate": learning_rate,
                    "max_iter": max_iter,
                    "max_leaf_nodes": max_leaf_nodes,
                    "min_samples_leaf": min_samples_leaf,
                    "l2_regularization": l2_regularization,
                },
            )
            for learning_rate in [
                0.03,
                0.05,
                0.1,
            ]
            for max_iter in [
                100,
                200,
            ]
            for max_leaf_nodes in [
                7,
                15,
            ]
            for min_samples_leaf in [
                5,
                10,
            ]
            for l2_regularization in [
                0.0,
                1.0,
                10.0,
            ]
        ],
    }


def fit_predict(
    model: Pipeline,
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_predict: pd.DataFrame,
) -> np.ndarray:
    fitted = clone(model)
    fitted.fit(
        x_train,
        y_train,
    )

    prediction = fitted.predict(
        x_predict
    )

    return np.maximum(
        np.asarray(prediction, dtype=float),
        0.0,
    )


def tune_on_validation(
    model_name: str,
    candidates: list[
        tuple[Pipeline, dict[str, object]]
    ],
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_validation: pd.DataFrame,
    y_validation: pd.Series,
) -> tuple[
    Pipeline,
    dict[str, object],
    pd.DataFrame,
]:
    rows: list[dict[str, object]] = []
    evaluated: list[
        tuple[
            Pipeline,
            dict[str, object],
            float,
            float,
            float,
        ]
    ] = []

    for candidate_number, (
        model,
        parameters,
    ) in enumerate(candidates, start=1):
        try:
            prediction = fit_predict(
                model=model,
                x_train=x_train,
                y_train=y_train,
                x_predict=x_validation,
            )

            metrics = calculate_metrics(
                actual=y_validation.to_numpy(),
                predicted=prediction,
            )

            rows.append(
                {
                    "modele": model_name,
                    "candidat": candidate_number,
                    "parametres": json.dumps(
                        parameters,
                        ensure_ascii=False,
                    ),
                    "mae_validation": metrics["mae"],
                    "rmse_validation": metrics["rmse"],
                    "medae_validation": metrics["medae"],
                    "r2_validation": metrics["r2"],
                    "smape_validation": metrics[
                        "smape_pct"
                    ],
                    "statut": "ok",
                }
            )

            evaluated.append(
                (
                    model,
                    parameters,
                    metrics["mae"],
                    metrics["rmse"],
                    metrics["medae"],
                )
            )

        except Exception as error:
            rows.append(
                {
                    "modele": model_name,
                    "candidat": candidate_number,
                    "parametres": json.dumps(
                        parameters,
                        ensure_ascii=False,
                    ),
                    "mae_validation": np.nan,
                    "rmse_validation": np.nan,
                    "medae_validation": np.nan,
                    "r2_validation": np.nan,
                    "smape_validation": np.nan,
                    "statut": f"erreur : {error}",
                }
            )

    if not evaluated:
        raise RuntimeError(
            f"Aucun candidat valide pour "
            f"{model_name}."
        )

    evaluated.sort(
        key=lambda item: (
            item[2],
            item[3],
            item[4],
        )
    )

    best_model, best_parameters, _, _, _ = (
        evaluated[0]
    )

    tuning_table = pd.DataFrame(rows).sort_values(
        [
            "mae_validation",
            "rmse_validation",
        ],
        na_position="last",
        ignore_index=True,
    )

    return (
        best_model,
        best_parameters,
        tuning_table,
    )


def append_metrics(
    rows: list[dict[str, object]],
    experience: str,
    model_name: str,
    split_name: str,
    parameters: dict[str, object],
    actual: np.ndarray,
    predicted: np.ndarray,
) -> None:
    metrics = calculate_metrics(
        actual=actual,
        predicted=predicted,
    )

    rows.append(
        {
            "experience": experience,
            "modele": model_name,
            "jeu": split_name,
            "parametres": json.dumps(
                parameters,
                ensure_ascii=False,
            ),
            **metrics,
        }
    )


def prediction_table(
    experiment: dict[str, object],
    mask: pd.Series,
    split_name: str,
    model_name: str,
    actual: pd.Series,
    predicted: np.ndarray,
) -> pd.DataFrame:
    dataframe = experiment["df"]

    return pd.DataFrame(
        {
            "experience": experiment["name"],
            "modele": model_name,
            "jeu": split_name,
            "societe": dataframe.loc[
                mask,
                experiment["company"],
            ].to_numpy(),
            "annee_t": dataframe.loc[
                mask,
                experiment["year_t"],
            ].to_numpy(),
            "annee_cible": dataframe.loc[
                mask,
                experiment["year_target"],
            ].to_numpy(),
            "is_reel": actual.to_numpy(),
            "is_predit": predicted,
            "erreur": predicted - actual.to_numpy(),
            "erreur_absolue": np.abs(
                predicted - actual.to_numpy()
            ),
        }
    )


def evaluate_experiment(
    experiment: dict[str, object],
    experiment_dir: Path,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    experiment_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataframe = experiment["df"]
    target = experiment["target"]
    features = experiment["features"]

    masks = split_masks(
        dataframe=dataframe,
        year_target=experiment["year_target"],
        split_column=experiment["split"],
    )

    for split_name, mask in masks.items():
        if not mask.any():
            raise ValueError(
                f"Aucune observation dans le jeu "
                f"{split_name!r} pour "
                f"{experiment['name']}."
            )

    x_train = dataframe.loc[
        masks["train"],
        features,
    ]
    y_train = pd.to_numeric(
        dataframe.loc[
            masks["train"],
            target,
        ],
        errors="coerce",
    )

    x_validation = dataframe.loc[
        masks["validation"],
        features,
    ]
    y_validation = pd.to_numeric(
        dataframe.loc[
            masks["validation"],
            target,
        ],
        errors="coerce",
    )

    train_validation_mask = (
        masks["train"]
        | masks["validation"]
    )

    x_train_validation = dataframe.loc[
        train_validation_mask,
        features,
    ]
    y_train_validation = pd.to_numeric(
        dataframe.loc[
            train_validation_mask,
            target,
        ],
        errors="coerce",
    )

    x_test = dataframe.loc[
        masks["test"],
        features,
    ]
    y_test = pd.to_numeric(
        dataframe.loc[
            masks["test"],
            target,
        ],
        errors="coerce",
    )

    metric_rows: list[dict[str, object]] = []
    prediction_tables: list[pd.DataFrame] = []
    tuning_tables: list[pd.DataFrame] = []

    baselines = baseline_predictions(
        experiment
    )

    for baseline_name, predictions in (
        baselines.items()
    ):
        for split_name in [
            "validation",
            "test",
        ]:
            mask = masks[split_name]

            actual = pd.to_numeric(
                dataframe.loc[mask, target],
                errors="coerce",
            )
            predicted = pd.to_numeric(
                predictions.loc[mask],
                errors="coerce",
            ).to_numpy(dtype=float)

            append_metrics(
                rows=metric_rows,
                experience=experiment["name"],
                model_name=baseline_name,
                split_name=split_name,
                parameters={},
                actual=actual.to_numpy(),
                predicted=predicted,
            )

            prediction_tables.append(
                prediction_table(
                    experiment=experiment,
                    mask=mask,
                    split_name=split_name,
                    model_name=baseline_name,
                    actual=actual,
                    predicted=predicted,
                )
            )

    for model_name, candidates in (
        candidate_models().items()
    ):
        (
            best_model,
            best_parameters,
            tuning_table,
        ) = tune_on_validation(
            model_name=model_name,
            candidates=candidates,
            x_train=x_train,
            y_train=y_train,
            x_validation=x_validation,
            y_validation=y_validation,
        )

        tuning_table.insert(
            0,
            "experience",
            experiment["name"],
        )
        tuning_tables.append(tuning_table)

        validation_prediction = fit_predict(
            model=best_model,
            x_train=x_train,
            y_train=y_train,
            x_predict=x_validation,
        )

        append_metrics(
            rows=metric_rows,
            experience=experiment["name"],
            model_name=model_name,
            split_name="validation",
            parameters=best_parameters,
            actual=y_validation.to_numpy(),
            predicted=validation_prediction,
        )

        prediction_tables.append(
            prediction_table(
                experiment=experiment,
                mask=masks["validation"],
                split_name="validation",
                model_name=model_name,
                actual=y_validation,
                predicted=validation_prediction,
            )
        )

        test_prediction = fit_predict(
            model=best_model,
            x_train=x_train_validation,
            y_train=y_train_validation,
            x_predict=x_test,
        )

        append_metrics(
            rows=metric_rows,
            experience=experiment["name"],
            model_name=model_name,
            split_name="test",
            parameters=best_parameters,
            actual=y_test.to_numpy(),
            predicted=test_prediction,
        )

        prediction_tables.append(
            prediction_table(
                experiment=experiment,
                mask=masks["test"],
                split_name="test",
                model_name=model_name,
                actual=y_test,
                predicted=test_prediction,
            )
        )

    metrics = pd.DataFrame(
        metric_rows
    ).sort_values(
        [
            "jeu",
            "mae",
            "rmse",
        ],
        ignore_index=True,
    )

    predictions = pd.concat(
        prediction_tables,
        ignore_index=True,
    )

    tuning = pd.concat(
        tuning_tables,
        ignore_index=True,
    )

    metrics.to_csv(
        experiment_dir / "metriques.csv",
        index=False,
        encoding="utf-8-sig",
    )

    predictions.to_csv(
        experiment_dir / "predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )

    tuning.to_csv(
        experiment_dir / "recherche_hyperparametres.csv",
        index=False,
        encoding="utf-8-sig",
    )

    metadata = {
        "experience": experiment["name"],
        "fichier_source": str(
            experiment["file_path"]
        ),
        "observations": len(dataframe),
        "entreprises": int(
            dataframe[
                experiment["company"]
            ].nunique()
        ),
        "variables": features,
        "cible": target,
        "decoupage": {
            split_name: int(mask.sum())
            for split_name, mask in masks.items()
        },
        "regle_selection": (
            "Sélection sur validation uniquement. "
            "Réentraînement train + validation avant test."
        ),
        "predictions_negatives": (
            "Les prédictions négatives sont ramenées à zéro."
        ),
    }

    with (
        experiment_dir / "parametres.json"
    ).open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            metadata,
            file,
            ensure_ascii=False,
            indent=2,
        )

    save_plots(
        metrics=metrics,
        predictions=predictions,
        output_dir=experiment_dir / "figures",
    )

    return metrics, predictions, tuning


def save_plots(
    metrics: pd.DataFrame,
    predictions: pd.DataFrame,
    output_dir: Path,
) -> None:
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    test_metrics = (
        metrics.loc[metrics["jeu"].eq("test")]
        .sort_values("mae")
        .copy()
    )

    if test_metrics.empty:
        return

    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(
        test_metrics["modele"][::-1],
        test_metrics["mae"][::-1],
    )
    ax.set_title(
        "Classement des modèles sur le test — MAE"
    )
    ax.set_xlabel("MAE en MAD")
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(
        output_dir / "classement_mae_test.png",
        dpi=180,
    )
    plt.close(fig)

    top_models = (
        test_metrics.head(3)["modele"]
        .drop_duplicates()
        .tolist()
    )

    for model_name in top_models:
        subset = predictions.loc[
            predictions["jeu"].eq("test")
            & predictions["modele"].eq(model_name)
        ]

        if subset.empty:
            continue

        fig, ax = plt.subplots(figsize=(7, 6))
        ax.scatter(
            subset["is_reel"],
            subset["is_predit"],
            alpha=0.75,
        )

        maximum = max(
            subset["is_reel"].max(),
            subset["is_predit"].max(),
        )

        ax.plot(
            [0, maximum],
            [0, maximum],
            linestyle="--",
        )
        ax.set_title(
            f"Réel vs prédit — {model_name}"
        )
        ax.set_xlabel("IS réel à t+1")
        ax.set_ylabel("IS prédit à t+1")
        fig.tight_layout()

        fig.savefig(
            output_dir
            / (
                "reel_vs_predit_"
                + normalize_name(model_name)
                + ".png"
            ),
            dpi=180,
        )
        plt.close(fig)


def combine_results(
    metric_tables: list[pd.DataFrame],
    prediction_tables: list[pd.DataFrame],
    tuning_tables: list[pd.DataFrame],
) -> pd.DataFrame:
    metrics = pd.concat(
        metric_tables,
        ignore_index=True,
    )
    predictions = pd.concat(
        prediction_tables,
        ignore_index=True,
    )
    tuning = pd.concat(
        tuning_tables,
        ignore_index=True,
    )

    validation_ranking = (
        metrics.loc[
            metrics["jeu"].eq("validation")
        ]
        .sort_values(
            [
                "experience",
                "mae",
                "rmse",
            ],
            ignore_index=True,
        )
    )

    test_ranking = (
        metrics.loc[
            metrics["jeu"].eq("test")
        ]
        .sort_values(
            [
                "experience",
                "mae",
                "rmse",
            ],
            ignore_index=True,
        )
    )

    fair_comparison = test_ranking.loc[
        test_ranking["experience"].isin(
            [
                "structurel_sur_echantillon_etendu",
                "etendu",
            ]
        )
    ].copy()

    persistence = (
        test_ranking.loc[
            test_ranking["modele"].eq(
                "Persistance_IS_t"
            ),
            [
                "experience",
                "mae",
                "rmse",
            ],
        ]
        .rename(
            columns={
                "mae": "mae_persistance",
                "rmse": "rmse_persistance",
            }
        )
    )

    comparison_vs_persistence = (
        test_ranking.merge(
            persistence,
            on="experience",
            how="left",
        )
    )

    comparison_vs_persistence[
        "gain_mae_vs_persistance_pct"
    ] = (
        100
        * (
            comparison_vs_persistence[
                "mae_persistance"
            ]
            - comparison_vs_persistence["mae"]
        )
        / comparison_vs_persistence[
            "mae_persistance"
        ]
    )

    comparison_vs_persistence[
        "gain_rmse_vs_persistance_pct"
    ] = (
        100
        * (
            comparison_vs_persistence[
                "rmse_persistance"
            ]
            - comparison_vs_persistence["rmse"]
        )
        / comparison_vs_persistence[
            "rmse_persistance"
        ]
    )

    workbook = (
        RESULTS_DIR
        / "resultats_modeles_prediction.xlsx"
    )

    with pd.ExcelWriter(
        workbook,
        engine="openpyxl",
    ) as writer:
        metrics.to_excel(
            writer,
            sheet_name="Toutes_metriques",
            index=False,
        )
        validation_ranking.to_excel(
            writer,
            sheet_name="Classement_validation",
            index=False,
        )
        test_ranking.to_excel(
            writer,
            sheet_name="Classement_test",
            index=False,
        )
        fair_comparison.to_excel(
            writer,
            sheet_name="Comparaison_99_paires",
            index=False,
        )
        comparison_vs_persistence.to_excel(
            writer,
            sheet_name="Gain_vs_persistance",
            index=False,
        )
        tuning.to_excel(
            writer,
            sheet_name="Hyperparametres",
            index=False,
        )
        predictions.to_excel(
            writer,
            sheet_name="Predictions",
            index=False,
        )

    test_ranking.to_csv(
        RESULTS_DIR / "classement_test.csv",
        index=False,
        encoding="utf-8-sig",
    )

    comparison_vs_persistence.to_csv(
        RESULTS_DIR / "gain_vs_persistance.csv",
        index=False,
        encoding="utf-8-sig",
    )

    fair_comparison.to_csv(
        RESULTS_DIR
        / "comparaison_equitable_99_paires.csv",
        index=False,
        encoding="utf-8-sig",
    )

    return metrics


def print_summary(
    metrics: pd.DataFrame,
) -> None:
    test_results = (
        metrics.loc[metrics["jeu"].eq("test")]
        .sort_values(
            [
                "experience",
                "mae",
                "rmse",
            ]
        )
    )

    print("\n" + "=" * 110)
    print(
        "RÉSULTATS DES MODÈLES — JEU DE TEST"
    )
    print("=" * 110)

    for experience in (
        test_results["experience"].unique()
    ):
        print(
            f"\nEXPÉRIENCE : {experience}"
        )

        subset = test_results.loc[
            test_results["experience"].eq(
                experience
            ),
            [
                "modele",
                "n",
                "mae",
                "rmse",
                "medae",
                "r2",
                "smape_pct",
            ],
        ].head(12)

        print(
            subset.to_string(
                index=False,
                float_format=lambda value: (
                    f"{value:,.3f}"
                ),
            )
        )

    print("\n" + "=" * 110)
    print(
        f"Résultats enregistrés dans : "
        f"{RESULTS_DIR}"
    )
    print("=" * 110 + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Modèles de prévision de l'IS "
            "avec validation temporelle stricte."
        )
    )

    parser.add_argument(
        "--structural",
        help=(
            "Chemin du CSV structurel. "
            "Sinon, détection automatique."
        ),
    )

    parser.add_argument(
        "--extended",
        help=(
            "Chemin du CSV étendu. "
            "Sinon, détection automatique."
        ),
    )

    args = parser.parse_args()

    try:
        structural_file = find_latest_file(
            STRUCTURAL_PATTERN,
            args.structural,
        )
        extended_file = find_latest_file(
            EXTENDED_PATTERN,
            args.extended,
        )

        structural_df = coerce_numeric_columns(
            read_csv_robust(structural_file)
        )
        extended_df = coerce_numeric_columns(
            read_csv_robust(extended_file)
        )

        structural = prepare_experiment(
            dataframe=structural_df,
            experiment_name="structurel_complet",
            file_path=structural_file,
        )

        extended = prepare_experiment(
            dataframe=extended_df,
            experiment_name="etendu",
            file_path=extended_file,
        )

        structural_common = (
            make_common_structural_experiment(
                structural=structural,
                extended=extended,
            )
        )

        experiments = [
            structural,
            structural_common,
            extended,
        ]

        RESULTS_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        metric_tables: list[pd.DataFrame] = []
        prediction_tables: list[pd.DataFrame] = []
        tuning_tables: list[pd.DataFrame] = []

        for experiment in experiments:
            print(
                f"Traitement de l'expérience : "
                f"{experiment['name']}"
            )

            (
                metrics,
                predictions,
                tuning,
            ) = evaluate_experiment(
                experiment=experiment,
                experiment_dir=(
                    RESULTS_DIR
                    / experiment["name"]
                ),
            )

            metric_tables.append(metrics)
            prediction_tables.append(predictions)
            tuning_tables.append(tuning)

        combined_metrics = combine_results(
            metric_tables=metric_tables,
            prediction_tables=prediction_tables,
            tuning_tables=tuning_tables,
        )

        print_summary(
            combined_metrics
        )

        return 0

    except Exception as error:
        print(
            f"\nERREUR : {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())