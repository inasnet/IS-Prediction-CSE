"""
21_prediction_2026.py

Prévision opérationnelle de l'IS 2026 à partir des données comptables 2025.

Deux prévisions sont produites :
1. Persistance :
       IS_2026 = IS_2025

2. Régression linéaire structurelle :
       IS_2026 = f(IS_2025, chiffre_affaires_2025,
                   capitaux_propres_2025,
                   immobilisations_corporelles_2025)

Méthodologie :
- le modèle de régression est entraîné sur toutes les paires structurelles
  historiques disponibles ;
- les données 2025 sont extraites de la dernière base Excel disponible ;
- variation_is_cible et toute variable future sont exclues ;
- aucune valeur manquante n'est imputée pour les observations 2025 :
  une entreprise incomplète est exclue et documentée ;
- les prédictions négatives de la régression sont ramenées à zéro ;
- les deux méthodes sont comparées entreprise par entreprise.

Sorties :
    data/output/prediction_2026_v27/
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

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"
RESULTS_DIR = OUTPUT_DIR / "prediction_2026_v27"

STRUCTURAL_PATTERN = "echantillon_t_plus_1_structurel_v*.csv"
BASE_PATTERN = "base_is_financiere_finale_v*.xlsx"

# En dessous de ce seuil, l'IS 2025 est trop proche de zéro pour qu'une
# variation en % soit interprétable (un écart de quelques millions de MAD,
# banal à l'échelle du panel, produit alors des pourcentages de plusieurs
# ordres de grandeur). Utilisé uniquement pour le classement des variations
# extrêmes du résumé, pas pour les prévisions elles-mêmes.
MATERIALITY_FLOOR_MAD = 1_000_000.0

TARGET_CANDIDATES = [
    "is_cible_t_plus_1",
    "is_t_plus_1",
    "is_t1",
]

COMPANY_CANDIDATES = [
    "societe",
    "entreprise",
    "company",
    "raison_sociale",
]

SECTOR_CANDIDATES = [
    "secteur",
    "sector",
]

YEAR_CANDIDATES = [
    "annee",
    "annee_t",
    "year",
]

FEATURE_CANDIDATES = {
    "is_mad": [
        "is_mad",
        "is",
        "impot_societes",
        "impot_sur_les_societes",
    ],
    "chiffre_affaires": [
        "chiffre_affaires",
        "ca",
    ],
    "capitaux_propres": [
        "capitaux_propres",
        "fonds_propres",
    ],
    "immobilisations_corporelles": [
        "immobilisations_corporelles",
        "immobilisations",
    ],
}


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char)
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
    explicit_path: str | None = None,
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
    mapping = {
        normalize_name(column): column
        for column in columns
    }

    for candidate in candidates:
        key = normalize_name(candidate)

        if key in mapping:
            return mapping[key]

    for candidate in candidates:
        key = normalize_name(candidate)

        for normalized_column, original_column in mapping.items():
            if key and (
                key in normalized_column
                or normalized_column in key
            ):
                return original_column

    if required:
        raise KeyError(
            "Colonne introuvable. Candidats testés : "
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


def read_best_excel_sheet(path: Path) -> tuple[pd.DataFrame, str]:
    """
    Sélectionne automatiquement la feuille contenant le plus de colonnes utiles.
    """
    workbook = pd.ExcelFile(path)

    best_dataframe: pd.DataFrame | None = None
    best_sheet = ""
    best_score = -1

    for sheet_name in workbook.sheet_names:
        try:
            dataframe = pd.read_excel(
                path,
                sheet_name=sheet_name,
            )
        except Exception:
            continue

        normalized_columns = {
            normalize_name(column)
            for column in dataframe.columns
        }

        score = 0

        for candidates in [
            COMPANY_CANDIDATES,
            YEAR_CANDIDATES,
            *FEATURE_CANDIDATES.values(),
        ]:
            if any(
                normalize_name(candidate)
                in normalized_columns
                for candidate in candidates
            ):
                score += 1

        score += min(
            dataframe.shape[1],
            50,
        ) / 100

        if score > best_score:
            best_score = score
            best_dataframe = dataframe
            best_sheet = sheet_name

    if best_dataframe is None:
        raise RuntimeError(
            f"Aucune feuille exploitable dans {path}"
        )

    return best_dataframe, best_sheet


def resolve_feature_columns(
    columns: Iterable[str],
) -> dict[str, str]:
    resolved: dict[str, str] = {}

    for canonical_name, candidates in (
        FEATURE_CANDIDATES.items()
    ):
        resolved[canonical_name] = find_column(
            columns,
            candidates,
            required=True,
        )

    return resolved


def prepare_training_data(
    structural_file: Path,
) -> tuple[
    pd.DataFrame,
    pd.Series,
    list[str],
    dict[str, object],
]:
    dataframe = coerce_numeric_columns(
        read_csv_robust(structural_file)
    )

    target = find_column(
        dataframe.columns,
        TARGET_CANDIDATES,
        required=True,
    )

    feature_mapping = resolve_feature_columns(
        dataframe.columns
    )

    feature_columns = [
        feature_mapping["is_mad"],
        feature_mapping["chiffre_affaires"],
        feature_mapping["capitaux_propres"],
        feature_mapping[
            "immobilisations_corporelles"
        ],
    ]

    for column in feature_columns + [target]:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    usable = dataframe[
        feature_columns + [target]
    ].dropna()

    if usable.empty:
        raise ValueError(
            "Aucune observation complète pour entraîner la régression."
        )

    x = usable[feature_columns]
    y = usable[target]

    metadata = {
        "target": target,
        "feature_mapping": feature_mapping,
        "observations_initiales": len(dataframe),
        "observations_utilisees": len(usable),
        "observations_exclues": (
            len(dataframe) - len(usable)
        ),
    }

    return x, y, feature_columns, metadata


def prepare_2025_data(
    base_file: Path,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    dict[str, object],
]:
    raw_dataframe, sheet_name = read_best_excel_sheet(
        base_file
    )

    dataframe = coerce_numeric_columns(
        raw_dataframe
    )

    company_column = find_column(
        dataframe.columns,
        COMPANY_CANDIDATES,
        required=True,
    )
    sector_column = find_column(
        dataframe.columns,
        SECTOR_CANDIDATES,
    )
    year_column = find_column(
        dataframe.columns,
        YEAR_CANDIDATES,
        required=True,
    )

    feature_mapping = resolve_feature_columns(
        dataframe.columns
    )

    dataframe[year_column] = pd.to_numeric(
        dataframe[year_column],
        errors="coerce",
    )

    observations_2025 = dataframe.loc[
        dataframe[year_column].eq(2025)
    ].copy()

    if observations_2025.empty:
        raise ValueError(
            "Aucune observation 2025 n'a été trouvée "
            f"dans la feuille {sheet_name!r}."
        )

    duplicate_mask = observations_2025.duplicated(
        subset=[company_column],
        keep=False,
    )

    duplicates = observations_2025.loc[
        duplicate_mask
    ].copy()

    clean_candidates = observations_2025.loc[
        ~duplicate_mask
    ].copy()

    output = pd.DataFrame(
        {
            "societe": clean_candidates[
                company_column
            ],
            "secteur": (
                clean_candidates[sector_column]
                if sector_column
                else "Non renseigné"
            ),
            "annee_source": 2025,
            "is_2025": pd.to_numeric(
                clean_candidates[
                    feature_mapping["is_mad"]
                ],
                errors="coerce",
            ),
            "chiffre_affaires_2025": pd.to_numeric(
                clean_candidates[
                    feature_mapping[
                        "chiffre_affaires"
                    ]
                ],
                errors="coerce",
            ),
            "capitaux_propres_2025": pd.to_numeric(
                clean_candidates[
                    feature_mapping[
                        "capitaux_propres"
                    ]
                ],
                errors="coerce",
            ),
            "immobilisations_corporelles_2025": (
                pd.to_numeric(
                    clean_candidates[
                        feature_mapping[
                            "immobilisations_corporelles"
                        ]
                    ],
                    errors="coerce",
                )
            ),
        }
    )

    reasons: list[dict[str, object]] = []

    for _, row in duplicates.iterrows():
        reasons.append(
            {
                "societe": row[company_column],
                "raison_exclusion": (
                    "plusieurs observations 2025"
                ),
            }
        )

    required_columns = [
        "is_2025",
        "chiffre_affaires_2025",
        "capitaux_propres_2025",
        "immobilisations_corporelles_2025",
    ]

    for index, row in output.iterrows():
        missing = [
            column
            for column in required_columns
            if pd.isna(row[column])
        ]

        if missing:
            reasons.append(
                {
                    "societe": row["societe"],
                    "raison_exclusion": (
                        "valeurs manquantes : "
                        + ", ".join(missing)
                    ),
                }
            )

    exclusions = pd.DataFrame(reasons)

    excluded_companies = set(
        exclusions["societe"]
        if not exclusions.empty
        else []
    )

    usable = output.loc[
        ~output["societe"].isin(
            excluded_companies
        )
    ].copy()

    metadata = {
        "feuille_excel": sheet_name,
        "observations_2025_initiales": (
            len(observations_2025)
        ),
        "entreprises_exclues": (
            len(excluded_companies)
        ),
        "entreprises_utilisables": len(usable),
        "feature_mapping": feature_mapping,
        "company_column": company_column,
        "sector_column": sector_column,
        "year_column": year_column,
    }

    return usable, exclusions, metadata


def build_regression_pipeline() -> Pipeline:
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
                LinearRegression(),
            ),
        ]
    )


def confidence_label(
    divergence_pct: float,
) -> str:
    if pd.isna(divergence_pct):
        return "Non calculable"

    if divergence_pct < 5:
        return "Élevée"

    if divergence_pct <= 15:
        return "Moyenne"

    return "Faible"


def create_predictions(
    training_x: pd.DataFrame,
    training_y: pd.Series,
    training_features: list[str],
    data_2025: pd.DataFrame,
) -> tuple[pd.DataFrame, Pipeline]:
    model = build_regression_pipeline()
    model.fit(training_x, training_y)

    prediction_features = pd.DataFrame(
        {
            training_features[0]: (
                data_2025["is_2025"]
            ),
            training_features[1]: (
                data_2025[
                    "chiffre_affaires_2025"
                ]
            ),
            training_features[2]: (
                data_2025[
                    "capitaux_propres_2025"
                ]
            ),
            training_features[3]: (
                data_2025[
                    "immobilisations_corporelles_2025"
                ]
            ),
        }
    )

    regression_prediction = np.maximum(
        model.predict(prediction_features),
        0.0,
    )

    result = data_2025.copy()

    result[
        "prediction_2026_persistance"
    ] = result["is_2025"]

    result[
        "prediction_2026_regression"
    ] = regression_prediction

    result[
        "ecart_regression_persistance"
    ] = (
        result["prediction_2026_regression"]
        - result["prediction_2026_persistance"]
    )

    result[
        "ecart_absolu_modeles"
    ] = result[
        "ecart_regression_persistance"
    ].abs()

    denominator = result[
        "prediction_2026_persistance"
    ].abs()

    result[
        "divergence_modeles_pct"
    ] = np.where(
        denominator > 0,
        100
        * result["ecart_absolu_modeles"]
        / denominator,
        np.nan,
    )

    result[
        "variation_regression_vs_2025_pct"
    ] = np.where(
        result["is_2025"].abs() > 0,
        100
        * (
            result[
                "prediction_2026_regression"
            ]
            - result["is_2025"]
        )
        / result["is_2025"].abs(),
        np.nan,
    )

    result["niveau_confiance"] = result[
        "divergence_modeles_pct"
    ].apply(confidence_label)

    return result, model


def add_uncertainty_bands(
    predictions: pd.DataFrame,
    mae_reference: float,
) -> pd.DataFrame:
    """
    Bande indicative fondée sur la MAE de test observée.
    Ce n'est pas un intervalle probabiliste formel.
    """
    result = predictions.copy()

    result[
        "borne_basse_indicative_regression"
    ] = np.maximum(
        result["prediction_2026_regression"]
        - mae_reference,
        0.0,
    )

    result[
        "borne_haute_indicative_regression"
    ] = (
        result["prediction_2026_regression"]
        + mae_reference
    )

    return result


def save_figures(
    predictions: pd.DataFrame,
    output_dir: Path,
) -> None:
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(
        predictions[
            "prediction_2026_persistance"
        ],
        predictions[
            "prediction_2026_regression"
        ],
        alpha=0.75,
    )

    maximum = max(
        predictions[
            "prediction_2026_persistance"
        ].max(),
        predictions[
            "prediction_2026_regression"
        ].max(),
    )

    ax.plot(
        [0, maximum],
        [0, maximum],
        linestyle="--",
    )
    ax.set_title(
        "Prévisions 2026 : persistance vs régression"
    )
    ax.set_xlabel(
        "Prévision 2026 par persistance"
    )
    ax.set_ylabel(
        "Prévision 2026 par régression"
    )
    fig.tight_layout()
    fig.savefig(
        output_dir
        / "comparaison_persistance_regression.png",
        dpi=180,
    )
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(
        predictions[
            "prediction_2026_regression"
        ],
        bins="auto",
        edgecolor="black",
        alpha=0.75,
    )
    ax.set_title(
        "Distribution des prévisions de l'IS 2026"
    )
    ax.set_xlabel(
        "IS 2026 prédit par régression"
    )
    ax.set_ylabel("Fréquence")
    fig.tight_layout()
    fig.savefig(
        output_dir
        / "distribution_predictions_2026.png",
        dpi=180,
    )
    plt.close(fig)

    top_increases = (
        predictions.sort_values(
            "variation_regression_vs_2025_pct",
            ascending=False,
        )
        .head(10)
        .sort_values(
            "variation_regression_vs_2025_pct",
            ascending=True,
        )
    )

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(
        top_increases["societe"],
        top_increases[
            "variation_regression_vs_2025_pct"
        ],
    )
    ax.set_title(
        "Top 10 des hausses prévues en 2026"
    )
    ax.set_xlabel(
        "Variation prévue par rapport à 2025 (%)"
    )
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(
        output_dir / "top_10_hausses.png",
        dpi=180,
    )
    plt.close(fig)

    top_decreases = (
        predictions.sort_values(
            "variation_regression_vs_2025_pct",
            ascending=True,
        )
        .head(10)
        .sort_values(
            "variation_regression_vs_2025_pct",
            ascending=False,
        )
    )

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(
        top_decreases["societe"],
        top_decreases[
            "variation_regression_vs_2025_pct"
        ],
    )
    ax.set_title(
        "Top 10 des baisses prévues en 2026"
    )
    ax.set_xlabel(
        "Variation prévue par rapport à 2025 (%)"
    )
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(
        output_dir / "top_10_baisses.png",
        dpi=180,
    )
    plt.close(fig)


def build_summary(
    predictions: pd.DataFrame,
    exclusions: pd.DataFrame,
    training_metadata: dict[str, object],
    base_metadata: dict[str, object],
    mae_reference: float,
) -> str:
    material = predictions[
        predictions["is_2025"].abs().ge(MATERIALITY_FLOOR_MAD)
    ]
    if material.empty:
        material = predictions
    excluded_for_materiality = len(predictions) - len(material)

    highest_increase = material.loc[
        material[
            "variation_regression_vs_2025_pct"
        ].idxmax()
    ]

    highest_decrease = material.loc[
        material[
            "variation_regression_vs_2025_pct"
        ].idxmin()
    ]

    confidence_counts = (
        predictions["niveau_confiance"]
        .value_counts()
        .to_dict()
    )

    lines = [
        "PRÉVISION OPÉRATIONNELLE DE L'IS 2026",
        "=" * 48,
        "",
        (
            f"Entreprises prédites : "
            f"{len(predictions)}"
        ),
        (
            f"Entreprises exclues : "
            f"{len(exclusions)}"
        ),
        (
            f"Observations historiques utilisées : "
            f"{training_metadata['observations_utilisees']}"
        ),
        (
            f"Feuille Excel 2025 utilisée : "
            f"{base_metadata['feuille_excel']}"
        ),
        "",
        "Prévisions agrégées :",
        (
            f"- Total persistance 2026 : "
            f"{predictions['prediction_2026_persistance'].sum():,.2f} MAD"
        ),
        (
            f"- Total régression 2026 : "
            f"{predictions['prediction_2026_regression'].sum():,.2f} MAD"
        ),
        (
            f"- Moyenne par entreprise, régression : "
            f"{predictions['prediction_2026_regression'].mean():,.2f} MAD"
        ),
        (
            f"- Médiane par entreprise, régression : "
            f"{predictions['prediction_2026_regression'].median():,.2f} MAD"
        ),
        "",
        "Divergence entre modèles :",
        (
            f"- Divergence médiane : "
            f"{predictions['divergence_modeles_pct'].median():,.2f} %"
        ),
        (
            f"- Confiance élevée : "
            f"{confidence_counts.get('Élevée', 0)} entreprises"
        ),
        (
            f"- Confiance moyenne : "
            f"{confidence_counts.get('Moyenne', 0)} entreprises"
        ),
        (
            f"- Confiance faible : "
            f"{confidence_counts.get('Faible', 0)} entreprises"
        ),
        "",
        (
            f"Variations extrêmes prévues (entreprises avec IS 2025 "
            f"≥ {MATERIALITY_FLOOR_MAD:,.0f} MAD ; "
            f"{excluded_for_materiality} entreprise(s) écartée(s) de ce "
            f"classement car leur IS 2025 est trop proche de zéro pour "
            f"qu'un pourcentage de variation soit interprétable) :"
        ),
        (
            f"- Plus forte hausse : "
            f"{highest_increase['societe']} "
            f"({highest_increase['variation_regression_vs_2025_pct']:.2f} %)"
        ),
        (
            f"- Plus forte baisse : "
            f"{highest_decrease['societe']} "
            f"({highest_decrease['variation_regression_vs_2025_pct']:.2f} %)"
        ),
        "",
        (
            f"Bande indicative utilisée : "
            f"prévision ± {mae_reference:,.2f} MAD."
        ),
        (
            "Cette bande repose sur la MAE de test observée et ne constitue "
            "pas un intervalle de prédiction probabiliste formel."
        ),
        "",
        (
            "La persistance est une baseline. La régression est présentée "
            "comme modèle complémentaire interprétable."
        ),
    ]

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Prévision de l'IS 2026 par persistance "
            "et régression linéaire."
        )
    )

    parser.add_argument(
        "--structural",
        help=(
            "Chemin explicite du CSV structurel. "
            "Sinon, détection automatique."
        ),
    )

    parser.add_argument(
        "--base",
        help=(
            "Chemin explicite de la base Excel finale. "
            "Sinon, détection automatique."
        ),
    )

    parser.add_argument(
        "--mae-reference",
        type=float,
        default=43_207_644.486,
        help=(
            "MAE de référence utilisée pour la bande "
            "indicative de la régression. "
            "Défaut : MAE de la persistance sur le test structurel."
        ),
    )

    args = parser.parse_args()

    try:
        structural_file = find_latest_file(
            STRUCTURAL_PATTERN,
            args.structural,
        )
        base_file = find_latest_file(
            BASE_PATTERN,
            args.base,
        )

        (
            training_x,
            training_y,
            training_features,
            training_metadata,
        ) = prepare_training_data(
            structural_file
        )

        (
            data_2025,
            exclusions,
            base_metadata,
        ) = prepare_2025_data(
            base_file
        )

        if data_2025.empty:
            raise ValueError(
                "Aucune entreprise 2025 complète et unique "
                "n'est disponible pour la prédiction."
            )

        predictions, model = create_predictions(
            training_x=training_x,
            training_y=training_y,
            training_features=training_features,
            data_2025=data_2025,
        )

        predictions = add_uncertainty_bands(
            predictions=predictions,
            mae_reference=args.mae_reference,
        )

        predictions = predictions.sort_values(
            "prediction_2026_regression",
            ascending=False,
            ignore_index=True,
        )

        RESULTS_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        figures_dir = RESULTS_DIR / "figures"

        save_figures(
            predictions=predictions,
            output_dir=figures_dir,
        )

        coefficient_table = pd.DataFrame(
            {
                "variable": training_features,
                "coefficient_standardise": (
                    model.named_steps[
                        "model"
                    ].coef_
                ),
            }
        )

        summary = build_summary(
            predictions=predictions,
            exclusions=exclusions,
            training_metadata=training_metadata,
            base_metadata=base_metadata,
            mae_reference=args.mae_reference,
        )

        workbook = (
            RESULTS_DIR
            / "predictions_is_2026.xlsx"
        )

        with pd.ExcelWriter(
            workbook,
            engine="openpyxl",
        ) as writer:
            predictions.to_excel(
                writer,
                sheet_name="Predictions_2026",
                index=False,
            )
            exclusions.to_excel(
                writer,
                sheet_name="Entreprises_exclues",
                index=False,
            )
            coefficient_table.to_excel(
                writer,
                sheet_name="Coefficients_regression",
                index=False,
            )
            pd.DataFrame(
                [
                    {
                        "indicateur": line
                    }
                    for line in summary.splitlines()
                ]
            ).to_excel(
                writer,
                sheet_name="Resume",
                index=False,
            )

        predictions.to_csv(
            RESULTS_DIR
            / "predictions_is_2026.csv",
            index=False,
            encoding="utf-8-sig",
        )

        exclusions.to_csv(
            RESULTS_DIR
            / "entreprises_exclues_2026.csv",
            index=False,
            encoding="utf-8-sig",
        )

        (
            RESULTS_DIR
            / "resume_prediction_2026.txt"
        ).write_text(
            summary,
            encoding="utf-8",
        )

        metadata = {
            "fichier_structurel": str(
                structural_file
            ),
            "base_excel": str(base_file),
            "observations_historiques": (
                training_metadata
            ),
            "donnees_2025": base_metadata,
            "entreprises_predites": (
                len(predictions)
            ),
            "mae_reference": (
                args.mae_reference
            ),
            "modeles": [
                "persistance",
                "regression_lineaire",
            ],
            "predictions_negatives_regression": (
                "ramenees_a_zero"
            ),
            "annee_predite": 2026,
        }

        with (
            RESULTS_DIR
            / "parametres_prediction_2026.json"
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

        print("\n" + "=" * 100)
        print("PRÉVISION DE L'IS 2026 TERMINÉE")
        print("=" * 100)
        print(
            f"Entreprises prédites : "
            f"{len(predictions)}"
        )
        print(
            f"Entreprises exclues : "
            f"{len(exclusions)}"
        )
        print(
            f"Total 2026 — persistance : "
            f"{predictions['prediction_2026_persistance'].sum():,.2f} MAD"
        )
        print(
            f"Total 2026 — régression : "
            f"{predictions['prediction_2026_regression'].sum():,.2f} MAD"
        )
        print(
            f"Résultats : {RESULTS_DIR}"
        )
        print("=" * 100 + "\n")

        return 0

    except Exception as error:
        print(
            f"\nERREUR : {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())