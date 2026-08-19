"""
19_analyse_robustesse.py

Analyse de robustesse des résultats de prévision de l'IS à t+1.

Ce script n'entraîne aucun nouveau modèle et ne sélectionne aucun modèle sur
le jeu de test. Il analyse uniquement les prédictions déjà produites par :

    data/output/modeles_prediction_v27/resultats_modeles_prediction.xlsx

ou, à défaut, par les fichiers predictions.csv de chaque expérience.

Analyses réalisées :
1. performances par année cible ;
2. performances par entreprise ;
3. performances par secteur ;
4. identification des plus grandes erreurs absolues ;
5. contribution des observations extrêmes au RMSE ;
6. comparaison avec et sans les plus grandes entreprises ;
7. comparaison par tranches de taille de l'IS réel ;
8. intervalles de confiance bootstrap par entreprise ;
9. comparaison des modèles à la persistance sur les mêmes observations.

Sorties :
    data/output/analyse_robustesse_v27/
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"
MODEL_DIR = OUTPUT_DIR / "modeles_prediction_v27"
RESULTS_DIR = OUTPUT_DIR / "analyse_robustesse_v27"

STRUCTURAL_PATTERN = "echantillon_t_plus_1_structurel_v*.csv"
EXTENDED_PATTERN = "echantillon_t_plus_1_etendu_v*.csv"

DEFAULT_BOOTSTRAP_REPETITIONS = 2000
RANDOM_SEED = 42

MODELS_OF_PRIMARY_INTEREST = [
    "Persistance_IS_t",
    "Moyenne_historique_entreprise",
    "Mediane_historique_entreprise",
    "Regression_lineaire",
    "Ridge",
    "RandomForest",
    "ExtraTrees",
    "GradientBoosting",
    "HistGradientBoosting",
]


def latest_version_key(path: Path) -> tuple[int, float]:
    import re

    match = re.search(r"_v(\d+)", path.stem, flags=re.IGNORECASE)
    version = int(match.group(1)) if match else -1
    return version, path.stat().st_mtime


def find_latest_file(pattern: str) -> Path:
    candidates = list(OUTPUT_DIR.glob(pattern))

    if not candidates:
        raise FileNotFoundError(
            f"Aucun fichier trouvé avec le motif : {OUTPUT_DIR / pattern}"
        )

    return max(candidates, key=latest_version_key)


def read_csv_robust(path: Path) -> pd.DataFrame:
    attempts = [
        {"encoding": "utf-8-sig", "sep": None, "engine": "python"},
        {"encoding": "utf-8", "sep": None, "engine": "python"},
        {"encoding": "latin-1", "sep": None, "engine": "python"},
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
        f"Impossible de lire {path}.\n" + "\n".join(errors)
    )


def load_predictions(explicit_path: str | None) -> pd.DataFrame:
    if explicit_path:
        path = Path(explicit_path)

        if not path.is_absolute():
            path = PROJECT_ROOT / path

        if not path.exists():
            raise FileNotFoundError(f"Fichier de prédictions introuvable : {path}")

        if path.suffix.lower() in {".xlsx", ".xls"}:
            return pd.read_excel(path, sheet_name="Predictions")

        return read_csv_robust(path)

    workbook = MODEL_DIR / "resultats_modeles_prediction.xlsx"

    if workbook.exists():
        return pd.read_excel(workbook, sheet_name="Predictions")

    csv_candidates = list(MODEL_DIR.glob("*/predictions.csv"))

    if not csv_candidates:
        raise FileNotFoundError(
            "Aucun fichier de prédictions trouvé dans "
            f"{MODEL_DIR}. Lance d'abord 18_modeles_prediction.py."
        )

    return pd.concat(
        [read_csv_robust(path) for path in csv_candidates],
        ignore_index=True,
    )


def load_sector_mapping() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for pattern in [STRUCTURAL_PATTERN, EXTENDED_PATTERN]:
        path = find_latest_file(pattern)
        dataframe = read_csv_robust(path)

        required = {"societe", "secteur", "annee"}

        if required.issubset(dataframe.columns):
            frames.append(
                dataframe[
                    ["societe", "secteur", "annee"]
                ].drop_duplicates()
            )

    if not frames:
        return pd.DataFrame(
            columns=["societe", "secteur", "annee"]
        )

    mapping = pd.concat(frames, ignore_index=True)

    return mapping.drop_duplicates(
        subset=["societe", "annee"],
        keep="last",
    )


def smape(actual: np.ndarray, predicted: np.ndarray) -> float:
    denominator = np.abs(actual) + np.abs(predicted)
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

    valid = np.isfinite(actual) & np.isfinite(predicted)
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
        "mae": mean_absolute_error(actual, predicted),
        "rmse": math.sqrt(mean_squared_error(actual, predicted)),
        "medae": median_absolute_error(actual, predicted),
        "r2": (
            r2_score(actual, predicted)
            if len(actual) >= 2
            else np.nan
        ),
        "smape_pct": smape(actual, predicted),
        "biais_moyen": float(np.mean(predicted - actual)),
    }


def summarize_group(
    dataframe: pd.DataFrame,
    group_columns: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    grouped = dataframe.groupby(
        group_columns,
        dropna=False,
        sort=True,
    )

    for group_key, group in grouped:
        if not isinstance(group_key, tuple):
            group_key = (group_key,)

        row = dict(zip(group_columns, group_key))
        row.update(
            calculate_metrics(
                actual=group["is_reel"].to_numpy(),
                predicted=group["is_predit"].to_numpy(),
            )
        )
        rows.append(row)

    return pd.DataFrame(rows)


def add_error_columns(predictions: pd.DataFrame) -> pd.DataFrame:
    result = predictions.copy()

    for column in [
        "is_reel",
        "is_predit",
        "annee_t",
        "annee_cible",
    ]:
        result[column] = pd.to_numeric(
            result[column],
            errors="coerce",
        )

    result["erreur"] = (
        result["is_predit"] - result["is_reel"]
    )
    result["erreur_absolue"] = result["erreur"].abs()
    result["erreur_carree"] = result["erreur"] ** 2
    result["erreur_relative_abs_pct"] = np.where(
        result["is_reel"].abs() > 0,
        100
        * result["erreur_absolue"]
        / result["is_reel"].abs(),
        np.nan,
    )

    return result


def contribution_extreme_errors(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for (experience, model), group in predictions.groupby(
        ["experience", "modele"],
        sort=True,
    ):
        group = group.sort_values(
            "erreur_carree",
            ascending=False,
        ).reset_index(drop=True)

        total_squared_error = group["erreur_carree"].sum()

        for top_n in [1, 3, 5]:
            selected = group.head(min(top_n, len(group)))
            contribution = (
                selected["erreur_carree"].sum()
                / total_squared_error
                if total_squared_error > 0
                else np.nan
            )

            rows.append(
                {
                    "experience": experience,
                    "modele": model,
                    "top_n": top_n,
                    "contribution_rmse_pct": 100 * contribution,
                    "plus_grande_erreur_absolue": (
                        group["erreur_absolue"].max()
                    ),
                }
            )

    return pd.DataFrame(rows)


def size_bucket_analysis(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    result_frames: list[pd.DataFrame] = []

    for experience, group in predictions.groupby("experience"):
        unique_observations = (
            group[
                ["societe", "annee_cible", "is_reel"]
            ]
            .drop_duplicates()
            .copy()
        )

        try:
            unique_observations["tranche_taille_is"] = pd.qcut(
                unique_observations["is_reel"],
                q=4,
                labels=[
                    "Q1_plus_petits",
                    "Q2",
                    "Q3",
                    "Q4_plus_grands",
                ],
                duplicates="drop",
            )
        except ValueError:
            unique_observations["tranche_taille_is"] = "non_disponible"

        merged = group.merge(
            unique_observations[
                [
                    "societe",
                    "annee_cible",
                    "tranche_taille_is",
                ]
            ],
            on=["societe", "annee_cible"],
            how="left",
        )

        summary = summarize_group(
            merged,
            [
                "experience",
                "modele",
                "tranche_taille_is",
            ],
        )

        result_frames.append(summary)

    return pd.concat(
        result_frames,
        ignore_index=True,
    )


def largest_company_sensitivity(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for experience, experiment_group in predictions.groupby(
        "experience",
        sort=True,
    ):
        company_size = (
            experiment_group[
                ["societe", "annee_cible", "is_reel"]
            ]
            .drop_duplicates()
            .groupby("societe")["is_reel"]
            .median()
            .sort_values(ascending=False)
        )

        company_order = company_size.index.tolist()

        for excluded_count in [0, 1, 3, 5]:
            excluded_companies = company_order[:excluded_count]

            subset = experiment_group.loc[
                ~experiment_group["societe"].isin(
                    excluded_companies
                )
            ]

            for model, model_group in subset.groupby(
                "modele",
                sort=True,
            ):
                metrics = calculate_metrics(
                    actual=model_group["is_reel"].to_numpy(),
                    predicted=model_group["is_predit"].to_numpy(),
                )

                rows.append(
                    {
                        "experience": experience,
                        "modele": model,
                        "nombre_entreprises_exclues": excluded_count,
                        "entreprises_exclues": " | ".join(
                            excluded_companies
                        ),
                        **metrics,
                    }
                )

    return pd.DataFrame(rows)


def bootstrap_clustered_by_company(
    predictions: pd.DataFrame,
    repetitions: int,
    random_seed: int,
) -> pd.DataFrame:
    rng = np.random.default_rng(random_seed)
    rows: list[dict[str, object]] = []

    for (experience, model), group in predictions.groupby(
        ["experience", "modele"],
        sort=True,
    ):
        companies = group["societe"].dropna().unique()

        if len(companies) < 2:
            continue

        bootstrap_metrics = {
            "mae": [],
            "rmse": [],
            "medae": [],
            "r2": [],
            "smape_pct": [],
        }

        company_frames = {
            company: group.loc[
                group["societe"].eq(company)
            ]
            for company in companies
        }

        for _ in range(repetitions):
            sampled_companies = rng.choice(
                companies,
                size=len(companies),
                replace=True,
            )

            sampled_parts = [
                company_frames[company]
                for company in sampled_companies
            ]

            sample = pd.concat(
                sampled_parts,
                ignore_index=True,
            )

            metrics = calculate_metrics(
                actual=sample["is_reel"].to_numpy(),
                predicted=sample["is_predit"].to_numpy(),
            )

            for metric_name in bootstrap_metrics:
                bootstrap_metrics[metric_name].append(
                    metrics[metric_name]
                )

        point_metrics = calculate_metrics(
            actual=group["is_reel"].to_numpy(),
            predicted=group["is_predit"].to_numpy(),
        )

        for metric_name, values in bootstrap_metrics.items():
            values_array = np.asarray(values, dtype=float)
            values_array = values_array[
                np.isfinite(values_array)
            ]

            rows.append(
                {
                    "experience": experience,
                    "modele": model,
                    "metrique": metric_name,
                    "estimation": point_metrics[metric_name],
                    "borne_inf_95": (
                        np.quantile(values_array, 0.025)
                        if len(values_array)
                        else np.nan
                    ),
                    "borne_sup_95": (
                        np.quantile(values_array, 0.975)
                        if len(values_array)
                        else np.nan
                    ),
                    "repetitions_valides": len(values_array),
                    "nombre_entreprises": len(companies),
                }
            )

    return pd.DataFrame(rows)


def compare_with_persistence(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for experience, group in predictions.groupby(
        "experience",
        sort=True,
    ):
        persistence = group.loc[
            group["modele"].eq("Persistance_IS_t"),
            [
                "societe",
                "annee_cible",
                "is_reel",
                "is_predit",
            ],
        ].rename(
            columns={
                "is_predit": "prediction_persistance",
            }
        )

        if persistence.empty:
            continue

        for model, model_group in group.groupby(
            "modele",
            sort=True,
        ):
            merged = model_group.merge(
                persistence,
                on=[
                    "societe",
                    "annee_cible",
                    "is_reel",
                ],
                how="inner",
            )

            if merged.empty:
                continue

            model_metrics = calculate_metrics(
                actual=merged["is_reel"].to_numpy(),
                predicted=merged["is_predit"].to_numpy(),
            )

            persistence_metrics = calculate_metrics(
                actual=merged["is_reel"].to_numpy(),
                predicted=merged[
                    "prediction_persistance"
                ].to_numpy(),
            )

            rows.append(
                {
                    "experience": experience,
                    "modele": model,
                    "n_commun": len(merged),
                    "mae_modele": model_metrics["mae"],
                    "mae_persistance": persistence_metrics["mae"],
                    "gain_mae_pct": (
                        100
                        * (
                            persistence_metrics["mae"]
                            - model_metrics["mae"]
                        )
                        / persistence_metrics["mae"]
                        if persistence_metrics["mae"] != 0
                        else np.nan
                    ),
                    "rmse_modele": model_metrics["rmse"],
                    "rmse_persistance": persistence_metrics["rmse"],
                    "gain_rmse_pct": (
                        100
                        * (
                            persistence_metrics["rmse"]
                            - model_metrics["rmse"]
                        )
                        / persistence_metrics["rmse"]
                        if persistence_metrics["rmse"] != 0
                        else np.nan
                    ),
                    "medae_modele": model_metrics["medae"],
                    "medae_persistance": persistence_metrics["medae"],
                    "smape_modele": model_metrics["smape_pct"],
                    "smape_persistance": persistence_metrics["smape_pct"],
                }
            )

    return pd.DataFrame(rows)


def save_plots(
    predictions: pd.DataFrame,
    by_year: pd.DataFrame,
    by_sector: pd.DataFrame,
    output_dir: Path,
) -> None:
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    selected_models = [
        model
        for model in MODELS_OF_PRIMARY_INTEREST
        if model in predictions["modele"].unique()
    ]

    for experience in predictions["experience"].unique():
        year_subset = by_year.loc[
            by_year["experience"].eq(experience)
            & by_year["modele"].isin(selected_models)
        ]

        if not year_subset.empty:
            fig, ax = plt.subplots(figsize=(10, 6))

            for model, model_group in year_subset.groupby("modele"):
                ax.plot(
                    model_group["annee_cible"],
                    model_group["mae"],
                    marker="o",
                    label=model,
                )

            ax.set_title(
                f"MAE par année cible — {experience}"
            )
            ax.set_xlabel("Année cible")
            ax.set_ylabel("MAE en MAD")
            ax.legend(fontsize=8)
            fig.tight_layout()
            fig.savefig(
                output_dir
                / f"mae_par_annee_{experience}.png",
                dpi=180,
            )
            plt.close(fig)

        sector_subset = by_sector.loc[
            by_sector["experience"].eq(experience)
            & by_sector["modele"].isin(
                [
                    "Persistance_IS_t",
                    "Regression_lineaire",
                    "RandomForest",
                ]
            )
        ]

        if not sector_subset.empty:
            pivot = sector_subset.pivot_table(
                index="secteur",
                columns="modele",
                values="mae",
                aggfunc="first",
            ).sort_index()

            fig, ax = plt.subplots(
                figsize=(11, max(5, 0.45 * len(pivot)))
            )
            pivot.plot.barh(ax=ax)
            ax.set_title(
                f"MAE par secteur — {experience}"
            )
            ax.set_xlabel("MAE en MAD")
            ax.set_ylabel("")
            fig.tight_layout()
            fig.savefig(
                output_dir
                / f"mae_par_secteur_{experience}.png",
                dpi=180,
            )
            plt.close(fig)


def print_summary(
    comparison: pd.DataFrame,
    top_errors: pd.DataFrame,
    bootstrap: pd.DataFrame,
) -> None:
    print("\n" + "=" * 110)
    print("ANALYSE DE ROBUSTESSE — SYNTHÈSE")
    print("=" * 110)

    for experience in comparison["experience"].unique():
        print(f"\nEXPÉRIENCE : {experience}")

        subset = (
            comparison.loc[
                comparison["experience"].eq(experience),
                [
                    "modele",
                    "n_commun",
                    "gain_mae_pct",
                    "gain_rmse_pct",
                    "smape_modele",
                    "smape_persistance",
                ],
            ]
            .sort_values(
                "gain_mae_pct",
                ascending=False,
            )
            .head(8)
        )

        print(
            subset.to_string(
                index=False,
                float_format=lambda value: f"{value:,.3f}",
            )
        )

    print("\nPlus grandes erreurs absolues du test :")

    print(
        top_errors[
            [
                "experience",
                "modele",
                "societe",
                "annee_cible",
                "is_reel",
                "is_predit",
                "erreur_absolue",
            ]
        ]
        .head(10)
        .to_string(
            index=False,
            float_format=lambda value: f"{value:,.3f}",
        )
    )

    if not bootstrap.empty:
        print("\nIntervalles bootstrap de MAE pour la persistance :")

        subset = bootstrap.loc[
            bootstrap["modele"].eq("Persistance_IS_t")
            & bootstrap["metrique"].eq("mae"),
            [
                "experience",
                "estimation",
                "borne_inf_95",
                "borne_sup_95",
            ],
        ]

        print(
            subset.to_string(
                index=False,
                float_format=lambda value: f"{value:,.3f}",
            )
        )

    print("\n" + "=" * 110)
    print(f"Résultats enregistrés dans : {RESULTS_DIR}")
    print("=" * 110 + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Analyse de robustesse des prédictions "
            "déjà produites sur le jeu de test."
        )
    )

    parser.add_argument(
        "--predictions",
        help=(
            "Chemin explicite vers le classeur ou le CSV "
            "de prédictions. Sinon, détection automatique."
        ),
    )

    parser.add_argument(
        "--bootstrap",
        type=int,
        default=DEFAULT_BOOTSTRAP_REPETITIONS,
        help=(
            "Nombre de répétitions bootstrap par entreprise "
            f"(défaut : {DEFAULT_BOOTSTRAP_REPETITIONS})."
        ),
    )

    args = parser.parse_args()

    try:
        predictions = load_predictions(args.predictions)

        required_columns = {
            "experience",
            "modele",
            "jeu",
            "societe",
            "annee_t",
            "annee_cible",
            "is_reel",
            "is_predit",
        }

        missing_columns = required_columns - set(predictions.columns)

        if missing_columns:
            raise KeyError(
                "Colonnes manquantes dans le fichier de prédictions : "
                + ", ".join(sorted(missing_columns))
            )

        predictions = add_error_columns(predictions)

        test_predictions = predictions.loc[
            predictions["jeu"].eq("test")
        ].copy()

        if test_predictions.empty:
            raise ValueError(
                "Aucune prédiction du jeu de test n'a été trouvée."
            )

        sector_mapping = load_sector_mapping()

        if not sector_mapping.empty:
            test_predictions = test_predictions.merge(
                sector_mapping,
                left_on=["societe", "annee_t"],
                right_on=["societe", "annee"],
                how="left",
            ).drop(columns=["annee"])
        else:
            test_predictions["secteur"] = "Non renseigné"

        test_predictions["secteur"] = (
            test_predictions["secteur"]
            .fillna("Non renseigné")
        )

        RESULTS_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        by_year = summarize_group(
            test_predictions,
            [
                "experience",
                "modele",
                "annee_cible",
            ],
        )

        by_company = summarize_group(
            test_predictions,
            [
                "experience",
                "modele",
                "societe",
            ],
        )

        by_sector = summarize_group(
            test_predictions,
            [
                "experience",
                "modele",
                "secteur",
            ],
        )

        top_errors = (
            test_predictions.sort_values(
                "erreur_absolue",
                ascending=False,
            )
            .reset_index(drop=True)
        )

        extreme_contribution = contribution_extreme_errors(
            test_predictions
        )

        size_buckets = size_bucket_analysis(
            test_predictions
        )

        sensitivity = largest_company_sensitivity(
            test_predictions
        )

        bootstrap = bootstrap_clustered_by_company(
            predictions=test_predictions,
            repetitions=max(100, args.bootstrap),
            random_seed=RANDOM_SEED,
        )

        comparison = compare_with_persistence(
            test_predictions
        )

        workbook = (
            RESULTS_DIR
            / "analyse_robustesse_modeles.xlsx"
        )

        with pd.ExcelWriter(
            workbook,
            engine="openpyxl",
        ) as writer:
            comparison.to_excel(
                writer,
                sheet_name="Comparaison_persistance",
                index=False,
            )
            by_year.to_excel(
                writer,
                sheet_name="Resultats_par_annee",
                index=False,
            )
            by_company.to_excel(
                writer,
                sheet_name="Resultats_par_entreprise",
                index=False,
            )
            by_sector.to_excel(
                writer,
                sheet_name="Resultats_par_secteur",
                index=False,
            )
            top_errors.to_excel(
                writer,
                sheet_name="Toutes_erreurs_test",
                index=False,
            )
            top_errors.head(50).to_excel(
                writer,
                sheet_name="Top_50_erreurs",
                index=False,
            )
            extreme_contribution.to_excel(
                writer,
                sheet_name="Contribution_extremes",
                index=False,
            )
            size_buckets.to_excel(
                writer,
                sheet_name="Tranches_taille_IS",
                index=False,
            )
            sensitivity.to_excel(
                writer,
                sheet_name="Sans_grandes_entreprises",
                index=False,
            )
            bootstrap.to_excel(
                writer,
                sheet_name="Bootstrap_entreprises",
                index=False,
            )

        comparison.to_csv(
            RESULTS_DIR / "comparaison_vs_persistance.csv",
            index=False,
            encoding="utf-8-sig",
        )

        by_year.to_csv(
            RESULTS_DIR / "resultats_par_annee.csv",
            index=False,
            encoding="utf-8-sig",
        )

        by_company.to_csv(
            RESULTS_DIR / "resultats_par_entreprise.csv",
            index=False,
            encoding="utf-8-sig",
        )

        by_sector.to_csv(
            RESULTS_DIR / "resultats_par_secteur.csv",
            index=False,
            encoding="utf-8-sig",
        )

        top_errors.head(50).to_csv(
            RESULTS_DIR / "top_50_erreurs.csv",
            index=False,
            encoding="utf-8-sig",
        )

        bootstrap.to_csv(
            RESULTS_DIR / "intervalles_bootstrap.csv",
            index=False,
            encoding="utf-8-sig",
        )

        save_plots(
            predictions=test_predictions,
            by_year=by_year,
            by_sector=by_sector,
            output_dir=RESULTS_DIR / "figures",
        )

        metadata = {
            "source_predictions": str(
                args.predictions
                or (
                    MODEL_DIR
                    / "resultats_modeles_prediction.xlsx"
                )
            ),
            "jeu_analyse": "test uniquement",
            "nombre_predictions": len(test_predictions),
            "experiences": sorted(
                test_predictions["experience"].unique()
            ),
            "modeles": sorted(
                test_predictions["modele"].unique()
            ),
            "bootstrap_repetitions": max(
                100,
                args.bootstrap,
            ),
            "bootstrap_unite": "entreprise",
            "nouvel_entrainement": False,
            "selection_sur_test": False,
        }

        with (
            RESULTS_DIR / "parametres_analyse.json"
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

        print_summary(
            comparison=comparison,
            top_errors=top_errors,
            bootstrap=bootstrap,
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