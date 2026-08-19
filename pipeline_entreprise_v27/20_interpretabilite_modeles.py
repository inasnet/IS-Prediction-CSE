"""
20_interpretabilite_modeles.py

Interprétabilité de la prévision de l'IS à t+1.

Le script analyse trois expériences :
- structurel_complet ;
- structurel_sur_echantillon_etendu ;
- etendu.

Il produit :
- coefficients standardisés de la régression linéaire et de Ridge ;
- importance par impureté de Random Forest, Extra Trees et Gradient Boosting ;
- permutation importance sur la validation 2022-2023 ;
- stabilité des importances de Random Forest sur plusieurs graines ;
- score de consensus entre les méthodes ;
- SHAP facultatif pour Random Forest.

Le jeu de test 2024-2025 n'est jamais utilisé pour l'interprétabilité.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "output"
RESULTS = OUTPUT / "interpretabilite_v27"

STRUCTURAL_PATTERN = "echantillon_t_plus_1_structurel_v*.csv"
EXTENDED_PATTERN = "echantillon_t_plus_1_etendu_v*.csv"

TARGETS = ["is_cible_t_plus_1", "is_t_plus_1", "is_t1"]
CURRENT_IS = ["is_mad", "is_t", "impot_societes"]
COMPANIES = ["societe", "entreprise", "company", "raison_sociale"]
YEARS_T = ["annee", "annee_t", "year"]
YEARS_TARGET = ["annee_cible", "annee_t_plus_1", "annee_t1", "target_year"]
SPLITS = ["decoupage_temporel", "split", "jeu", "sample"]

LEAKAGE = (
    r"^is_cible_t_plus_1$",
    r"^variation_is_cible$",
    r"^annee_cible$",
    r"cible",
    r"target",
)

NON_FEATURE = (
    r"^index$",
    r"^id$",
    r"identifiant",
    r"version",
    r"scenario",
    r"decoupage",
    r"split",
    r"manquant$",
)


def norm(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", text.lower().strip()).strip("_")


def version_key(path: Path) -> tuple[int, float]:
    match = re.search(r"_v(\d+)", path.stem, flags=re.I)
    return (int(match.group(1)) if match else -1, path.stat().st_mtime)


def latest(pattern: str, explicit: str | None = None) -> Path:
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    files = list(OUTPUT.glob(pattern))
    if not files:
        raise FileNotFoundError(OUTPUT / pattern)
    return max(files, key=version_key)


def read_csv(path: Path) -> pd.DataFrame:
    for encoding in ["utf-8-sig", "utf-8", "latin-1"]:
        try:
            df = pd.read_csv(path, sep=None, engine="python", encoding=encoding)
            if df.shape[1] > 1:
                return df
        except Exception:
            pass
    raise RuntimeError(f"Impossible de lire {path}")


def find_col(columns: Iterable[str], candidates: Iterable[str], required: bool = False) -> str | None:
    mapping = {norm(c): c for c in columns}

    for candidate in candidates:
        key = norm(candidate)
        if key in mapping:
            return mapping[key]

    if required:
        raise KeyError(f"Colonne introuvable parmi : {list(candidates)}")
    return None


def coerce_numeric(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    for column in result.columns:
        if pd.api.types.is_numeric_dtype(result[column]):
            continue

        series = result[column]
        converted = pd.to_numeric(
            series.astype("string")
            .str.replace("\u202f", "", regex=False)
            .str.replace("\xa0", "", regex=False)
            .str.replace(" ", "", regex=False)
            .str.replace(",", ".", regex=False)
            .str.replace(r"^\((.*)\)$", r"-\1", regex=True),
            errors="coerce",
        )

        denominator = series.notna().sum()
        if denominator and converted.notna().sum() / denominator >= 0.90:
            result[column] = converted

    return result


def select_features(df: pd.DataFrame, target: str, year_t: str, year_target: str) -> list[str]:
    features = []

    for column in df.select_dtypes(include=[np.number, "bool"]).columns:
        normalized = norm(column)

        if column in {target, year_t, year_target}:
            continue
        if any(re.search(pattern, normalized) for pattern in LEAKAGE):
            continue
        if any(re.search(pattern, normalized) for pattern in NON_FEATURE):
            continue

        features.append(column)

    return features


def prepare(df: pd.DataFrame, name: str, source: Path) -> dict[str, object]:
    df = df.copy()

    target = find_col(df.columns, TARGETS, True)
    current_is = find_col(df.columns, CURRENT_IS, True)
    company = find_col(df.columns, COMPANIES, True)
    year_t = find_col(df.columns, YEARS_T, True)
    year_target = find_col(df.columns, YEARS_TARGET, True)
    split = find_col(df.columns, SPLITS)

    for column in [target, current_is, year_t, year_target]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    features = select_features(df, target, year_t, year_target)
    if current_is not in features:
        features.insert(0, current_is)

    df = df.sort_values([year_target, company, year_t]).reset_index(drop=True)

    return {
        "name": name,
        "source": source,
        "df": df,
        "target": target,
        "current_is": current_is,
        "company": company,
        "year_t": year_t,
        "year_target": year_target,
        "split": split,
        "features": features,
    }


def common_structural(structural: dict[str, object], extended: dict[str, object]) -> dict[str, object]:
    keys = (
        extended["df"][[extended["company"], extended["year_t"]]]
        .drop_duplicates()
        .rename(columns={
            extended["company"]: "__company",
            extended["year_t"]: "__year",
        })
    )

    merged = structural["df"].merge(
        keys,
        left_on=[structural["company"], structural["year_t"]],
        right_on=["__company", "__year"],
        how="inner",
    ).drop(columns=["__company", "__year"])

    result = dict(structural)
    result["name"] = "structurel_sur_echantillon_etendu"
    result["df"] = merged.sort_values(
        [structural["year_target"], structural["company"], structural["year_t"]]
    ).reset_index(drop=True)
    return result


def masks(exp: dict[str, object]) -> dict[str, pd.Series]:
    df = exp["df"]
    split = exp["split"]

    if split:
        values = df[split].astype("string").str.lower().str.strip()
        train = values.str.contains("train|apprentissage", regex=True, na=False)
        valid = values.str.contains("valid", regex=True, na=False)
        test = values.str.contains("test", regex=True, na=False)

        if train.any() and valid.any() and test.any():
            return {"train": train, "validation": valid, "test": test}

    years = pd.to_numeric(df[exp["year_target"]], errors="coerce")
    return {
        "train": years <= 2021,
        "validation": years.between(2022, 2023, inclusive="both"),
        "test": years.between(2024, 2025, inclusive="both"),
    }


def linear_pipe(model: object) -> Pipeline:
    return Pipeline([
        ("imputation", SimpleImputer(strategy="median")),
        ("scaling", StandardScaler()),
        ("model", model),
    ])


def tree_pipe(model: object) -> Pipeline:
    return Pipeline([
        ("imputation", SimpleImputer(strategy="median")),
        ("model", model),
    ])


def tune_models(
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_valid: pd.DataFrame,
    y_valid: pd.Series,
) -> tuple[dict[str, Pipeline], pd.DataFrame]:
    candidates: dict[str, list[tuple[Pipeline, dict[str, object]]]] = {
        "Regression_lineaire": [(linear_pipe(LinearRegression()), {})],
        "Ridge": [
            (linear_pipe(Ridge(alpha=a)), {"alpha": a})
            for a in [0.01, 0.1, 1, 10, 100, 1000]
        ],
        "RandomForest": [
            (
                tree_pipe(RandomForestRegressor(
                    n_estimators=500,
                    max_depth=depth,
                    min_samples_leaf=leaf,
                    max_features=max_features,
                    random_state=42,
                    n_jobs=1,
                )),
                {
                    "max_depth": depth,
                    "min_samples_leaf": leaf,
                    "max_features": max_features,
                },
            )
            for depth in [2, 3, None]
            for leaf in [2, 4, 6]
            for max_features in [0.7, 1.0]
        ],
        "ExtraTrees": [
            (
                tree_pipe(ExtraTreesRegressor(
                    n_estimators=500,
                    max_depth=depth,
                    min_samples_leaf=leaf,
                    max_features=max_features,
                    random_state=42,
                    n_jobs=1,
                )),
                {
                    "max_depth": depth,
                    "min_samples_leaf": leaf,
                    "max_features": max_features,
                },
            )
            for depth in [2, 3, None]
            for leaf in [2, 4, 6]
            for max_features in [0.7, 1.0]
        ],
        "GradientBoosting": [
            (
                tree_pipe(GradientBoostingRegressor(
                    n_estimators=n_estimators,
                    learning_rate=learning_rate,
                    max_depth=depth,
                    min_samples_leaf=leaf,
                    loss="huber",
                    random_state=42,
                )),
                {
                    "n_estimators": n_estimators,
                    "learning_rate": learning_rate,
                    "max_depth": depth,
                    "min_samples_leaf": leaf,
                },
            )
            for n_estimators in [50, 100, 200]
            for learning_rate in [0.02, 0.05, 0.1]
            for depth in [1, 2]
            for leaf in [3, 5]
        ],
    }

    selected = {}
    rows = []

    for model_name, model_candidates in candidates.items():
        evaluations = []

        for model, params in model_candidates:
            fitted = clone(model)
            fitted.fit(x_train, y_train)
            prediction = np.maximum(fitted.predict(x_valid), 0)
            score = mean_absolute_error(y_valid, prediction)

            evaluations.append((score, model))
            rows.append({
                "modele": model_name,
                "parametres": json.dumps(params, ensure_ascii=False),
                "mae_validation": score,
            })

        evaluations.sort(key=lambda item: item[0])
        selected[model_name] = evaluations[0][1]

    return selected, pd.DataFrame(rows).sort_values(
        ["modele", "mae_validation"],
        ignore_index=True,
    )


def coefficient_table(model: Pipeline, features: list[str]) -> pd.DataFrame:
    coefficients = np.asarray(model.named_steps["model"].coef_, dtype=float).reshape(-1)

    return pd.DataFrame({
        "variable": features,
        "coefficient_standardise": coefficients,
        "coefficient_absolu": np.abs(coefficients),
        "signe": np.where(coefficients >= 0, "positif", "negatif"),
    }).sort_values("coefficient_absolu", ascending=False, ignore_index=True)


def impurity_table(model: Pipeline, features: list[str]) -> pd.DataFrame:
    estimator = model.named_steps["model"]

    return pd.DataFrame({
        "variable": features,
        "importance_impurete": estimator.feature_importances_,
    }).sort_values("importance_impurete", ascending=False, ignore_index=True)


def permutation_table(
    model: Pipeline,
    x_valid: pd.DataFrame,
    y_valid: pd.Series,
    features: list[str],
) -> pd.DataFrame:
    result = permutation_importance(
        model,
        x_valid,
        y_valid,
        scoring="neg_mean_absolute_error",
        n_repeats=100,
        random_state=42,
        n_jobs=1,
    )

    return pd.DataFrame({
        "variable": features,
        "importance_permutation_moyenne": result.importances_mean,
        "importance_permutation_ecart_type": result.importances_std,
    }).sort_values(
        "importance_permutation_moyenne",
        ascending=False,
        ignore_index=True,
    )


def rf_stability(
    selected_rf: Pipeline,
    x_train_valid: pd.DataFrame,
    y_train_valid: pd.Series,
    features: list[str],
    repetitions: int,
) -> pd.DataFrame:
    imputer = SimpleImputer(strategy="median")
    x = imputer.fit_transform(x_train_valid)
    base = selected_rf.named_steps["model"]

    rows = []

    for seed in range(repetitions):
        model = RandomForestRegressor(
            n_estimators=300,
            max_depth=base.max_depth,
            min_samples_leaf=base.min_samples_leaf,
            max_features=base.max_features,
            random_state=seed,
            n_jobs=1,
        )
        model.fit(x, y_train_valid)

        for variable, importance in zip(features, model.feature_importances_):
            rows.append({
                "seed": seed,
                "variable": variable,
                "importance": importance,
            })

    raw = pd.DataFrame(rows)

    return (
        raw.groupby("variable")["importance"]
        .agg(
            importance_moyenne="mean",
            importance_ecart_type="std",
            importance_minimum="min",
            importance_maximum="max",
        )
        .reset_index()
        .sort_values("importance_moyenne", ascending=False, ignore_index=True)
    )


def normalized_score(table: pd.DataFrame, value: str, output: str) -> pd.DataFrame:
    result = table[["variable", value]].copy()
    result[value] = result[value].clip(lower=0)
    maximum = result[value].max()
    result[output] = result[value] / maximum if maximum > 0 else 0.0
    return result[["variable", output]]


def consensus(
    coefficients: dict[str, pd.DataFrame],
    impurity: dict[str, pd.DataFrame],
    permutation: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    variables = set()

    for collection in [coefficients, impurity, permutation]:
        for table in collection.values():
            variables.update(table["variable"])

    result = pd.DataFrame({"variable": sorted(variables)})
    score_columns = []

    for name, table in coefficients.items():
        column = f"score_{norm(name)}"
        temp = normalized_score(table, "coefficient_absolu", column)
        result = result.merge(temp, on="variable", how="left")
        score_columns.append(column)

    for name, table in impurity.items():
        column = f"score_impurete_{norm(name)}"
        temp = normalized_score(table, "importance_impurete", column)
        result = result.merge(temp, on="variable", how="left")
        score_columns.append(column)

    for name, table in permutation.items():
        column = f"score_permutation_{norm(name)}"
        temp = normalized_score(table, "importance_permutation_moyenne", column)
        result = result.merge(temp, on="variable", how="left")
        score_columns.append(column)

    result[score_columns] = result[score_columns].fillna(0)
    result["score_consensus_moyen"] = result[score_columns].mean(axis=1)
    result["rang_consensus"] = (
        result["score_consensus_moyen"]
        .rank(ascending=False, method="min")
        .astype(int)
    )

    return result.sort_values(
        "score_consensus_moyen",
        ascending=False,
        ignore_index=True,
    )


def barplot(
    table: pd.DataFrame,
    value: str,
    title: str,
    path: Path,
    error: str | None = None,
) -> None:
    data = table.sort_values(value)

    fig, ax = plt.subplots(figsize=(9, max(4.5, 0.55 * len(data))))
    ax.barh(
        data["variable"],
        data[value],
        xerr=data[error] if error and error in data.columns else None,
    )
    ax.set_title(title)
    ax.set_xlabel(value)
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def try_shap(
    rf_model: Pipeline,
    x_valid: pd.DataFrame,
    features: list[str],
    figures_dir: Path,
    output_dir: Path,
) -> str:
    try:
        import shap
    except ImportError:
        return "SHAP non installé."

    try:
        imputer = rf_model.named_steps["imputation"]
        estimator = rf_model.named_steps["model"]

        transformed = pd.DataFrame(
            imputer.transform(x_valid),
            columns=features,
            index=x_valid.index,
        )

        values = shap.TreeExplainer(estimator)(transformed)

        shap.plots.bar(values, show=False)
        plt.savefig(
            figures_dir / "shap_bar_random_forest.png",
            dpi=180,
            bbox_inches="tight",
        )
        plt.close()

        shap.plots.beeswarm(values, show=False)
        plt.savefig(
            figures_dir / "shap_beeswarm_random_forest.png",
            dpi=180,
            bbox_inches="tight",
        )
        plt.close()

        pd.DataFrame({
            "variable": features,
            "shap_abs_moyen": np.abs(values.values).mean(axis=0),
        }).sort_values(
            "shap_abs_moyen",
            ascending=False,
        ).to_csv(
            output_dir / "shap_importance.csv",
            index=False,
            encoding="utf-8-sig",
        )

        return "SHAP exécuté avec succès."

    except Exception as error:
        return f"SHAP a échoué : {error}"


def analyze(
    exp: dict[str, object],
    output_dir: Path,
    repetitions: int,
) -> dict[str, pd.DataFrame]:
    output_dir.mkdir(parents=True, exist_ok=True)
    figures = output_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)

    df = exp["df"]
    features = exp["features"]
    target = exp["target"]
    split = masks(exp)

    train_valid = split["train"] | split["validation"]

    x_train = df.loc[split["train"], features]
    y_train = pd.to_numeric(df.loc[split["train"], target], errors="coerce")
    x_valid = df.loc[split["validation"], features]
    y_valid = pd.to_numeric(df.loc[split["validation"], target], errors="coerce")
    x_train_valid = df.loc[train_valid, features]
    y_train_valid = pd.to_numeric(df.loc[train_valid, target], errors="coerce")

    selected, tuning = tune_models(
        x_train,
        y_train,
        x_valid,
        y_valid,
    )

    validation_models = {}
    final_models = {}

    for name, model in selected.items():
        validation_models[name] = clone(model).fit(x_train, y_train)
        final_models[name] = clone(model).fit(x_train_valid, y_train_valid)

    coefficients = {}
    for name in ["Regression_lineaire", "Ridge"]:
        table = coefficient_table(final_models[name], features)
        table.insert(0, "modele", name)
        coefficients[name] = table

        barplot(
            table,
            "coefficient_standardise",
            f"Coefficients standardisés — {name} — {exp['name']}",
            figures / f"coefficients_{norm(name)}.png",
        )

    impurity = {}
    for name in ["RandomForest", "ExtraTrees", "GradientBoosting"]:
        table = impurity_table(final_models[name], features)
        table.insert(0, "modele", name)
        impurity[name] = table

        barplot(
            table,
            "importance_impurete",
            f"Importance par impureté — {name} — {exp['name']}",
            figures / f"importance_{norm(name)}.png",
        )

    permutation = {}
    for name, model in validation_models.items():
        table = permutation_table(model, x_valid, y_valid, features)
        table.insert(0, "modele", name)
        permutation[name] = table

        barplot(
            table,
            "importance_permutation_moyenne",
            f"Permutation importance — {name} — {exp['name']}",
            figures / f"permutation_{norm(name)}.png",
            "importance_permutation_ecart_type",
        )

    stability = rf_stability(
        selected["RandomForest"],
        x_train_valid,
        y_train_valid,
        features,
        repetitions,
    )

    barplot(
        stability,
        "importance_moyenne",
        f"Stabilité Random Forest — {exp['name']}",
        figures / "stabilite_random_forest.png",
        "importance_ecart_type",
    )

    consensus_table = consensus(coefficients, impurity, permutation)

    barplot(
        consensus_table,
        "score_consensus_moyen",
        f"Importance consensuelle — {exp['name']}",
        figures / "importance_consensus.png",
    )

    shap_status = try_shap(
        validation_models["RandomForest"],
        x_valid,
        features,
        figures,
        output_dir,
    )

    coefficients_all = pd.concat(coefficients.values(), ignore_index=True)
    impurity_all = pd.concat(impurity.values(), ignore_index=True)
    permutation_all = pd.concat(permutation.values(), ignore_index=True)

    with pd.ExcelWriter(
        output_dir / f"interpretabilite_{exp['name']}.xlsx",
        engine="openpyxl",
    ) as writer:
        tuning.to_excel(writer, sheet_name="Hyperparametres", index=False)
        coefficients_all.to_excel(writer, sheet_name="Coefficients", index=False)
        impurity_all.to_excel(writer, sheet_name="Importance_impurete", index=False)
        permutation_all.to_excel(writer, sheet_name="Permutation_importance", index=False)
        stability.to_excel(writer, sheet_name="Stabilite_RF", index=False)
        consensus_table.to_excel(writer, sheet_name="Consensus", index=False)

    coefficients_all.to_csv(output_dir / "coefficients.csv", index=False, encoding="utf-8-sig")
    impurity_all.to_csv(output_dir / "importance_impurete.csv", index=False, encoding="utf-8-sig")
    permutation_all.to_csv(output_dir / "permutation_importance.csv", index=False, encoding="utf-8-sig")
    stability.to_csv(output_dir / "stabilite_random_forest.csv", index=False, encoding="utf-8-sig")
    consensus_table.to_csv(output_dir / "importance_consensus.csv", index=False, encoding="utf-8-sig")

    top = consensus_table.head(3)

    report = [
        f"Expérience : {exp['name']}",
        f"Variables : {', '.join(features)}",
        "",
        "Variables dominantes selon le consensus :",
    ]

    for _, row in top.iterrows():
        report.append(
            f"{int(row['rang_consensus'])}. {row['variable']} "
            f"(score = {row['score_consensus_moyen']:.4f})"
        )

    report.extend([
        "",
        f"Statut SHAP : {shap_status}",
        "",
        "L'importance prédictive ne constitue pas une preuve de causalité.",
    ])

    (output_dir / "rapport_interpretabilite.txt").write_text(
        "\n".join(report),
        encoding="utf-8",
    )

    with (output_dir / "parametres.json").open("w", encoding="utf-8") as file:
        json.dump(
            {
                "experience": exp["name"],
                "source": str(exp["source"]),
                "variables": features,
                "jeu_permutation": "validation_2022_2023",
                "jeu_test_utilise": False,
                "repetitions_stabilite_rf": repetitions,
                "statut_shap": shap_status,
            },
            file,
            ensure_ascii=False,
            indent=2,
        )

    return {
        "coefficients": coefficients_all,
        "impurity": impurity_all,
        "permutation": permutation_all,
        "stability": stability,
        "consensus": consensus_table,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--structural")
    parser.add_argument("--extended")
    parser.add_argument(
        "--stability-repetitions",
        type=int,
        default=50,
    )
    args = parser.parse_args()

    try:
        structural_path = latest(STRUCTURAL_PATTERN, args.structural)
        extended_path = latest(EXTENDED_PATTERN, args.extended)

        structural = prepare(
            coerce_numeric(read_csv(structural_path)),
            "structurel_complet",
            structural_path,
        )
        extended = prepare(
            coerce_numeric(read_csv(extended_path)),
            "etendu",
            extended_path,
        )
        structural_common = common_structural(structural, extended)

        RESULTS.mkdir(parents=True, exist_ok=True)

        all_results = {}

        for exp in [structural, structural_common, extended]:
            print(f"Traitement de l'expérience : {exp['name']}")
            all_results[exp["name"]] = analyze(
                exp,
                RESULTS / exp["name"],
                max(10, args.stability_repetitions),
            )

        print("\n" + "=" * 100)
        print("INTERPRÉTABILITÉ DES MODÈLES — SYNTHÈSE")
        print("=" * 100)

        for name, result in all_results.items():
            print(f"\nEXPÉRIENCE : {name}")
            print(
                result["consensus"][
                    ["rang_consensus", "variable", "score_consensus_moyen"]
                ]
                .head(6)
                .to_string(
                    index=False,
                    float_format=lambda value: f"{value:.4f}",
                )
            )

        print("\n" + "=" * 100)
        print(f"Résultats enregistrés dans : {RESULTS}")
        print("=" * 100 + "\n")

        return 0

    except Exception as error:
        print(f"\nERREUR : {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())