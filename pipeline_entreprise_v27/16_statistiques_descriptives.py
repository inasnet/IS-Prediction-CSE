"""
16_analyse_descriptive.py

Analyse descriptive définitive des deux échantillons de prévision de l'IS à t+1 :

1. Scénario structurel :
   data/output/echantillon_t_plus_1_structurel_v*.csv

2. Scénario étendu :
   data/output/echantillon_t_plus_1_etendu_v*.csv

Le script :
- détecte automatiquement la version la plus récente des deux fichiers ;
- décrit séparément les deux scénarios ;
- exclut les colonnes causant une fuite de cible ;
- calcule les statistiques descriptives ;
- analyse les valeurs manquantes, les valeurs infinies et les outliers IQR ;
- calcule les corrélations de Pearson et de Spearman ;
- compare les 122 observations structurelles aux 99 observations étendues ;
- compare les variables structurelles sur l'échantillon commun ;
- produit des graphiques utiles à l'analyse scientifique ;
- exporte les résultats dans data/output/analyse_descriptive_v27/.

Aucun traitement, aucune winsorisation, aucune imputation et aucune
transformation n'est appliqué aux données d'origine.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"
RESULTS_DIR = OUTPUT_DIR / "analyse_descriptive_v27"

STRUCTURAL_PATTERN = "echantillon_t_plus_1_structurel_v*.csv"
EXTENDED_PATTERN = "echantillon_t_plus_1_etendu_v*.csv"

TARGET_CANDIDATES = [
    "is_cible_t_plus_1",
    "is_t_plus_1",
    "is_t1",
    "is_t+1",
    "is_annee_suivante",
    "cible_is_t_plus_1",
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

# Colonnes interdites comme prédicteurs.
# variation_is_cible dépend de la cible future et ne doit jamais entrer dans X.
LEAKAGE_PATTERNS = (
    r"^is_cible_t_plus_1$",
    r"^variation_is_cible$",
    r"^annee_cible$",
    r"cible",
    r"target",
)

# Colonnes d'identification ou de contexte non numériques à conserver pour les
# regroupements, mais à exclure des corrélations financières.
NON_FEATURE_PATTERNS = (
    r"^index$",
    r"^id$",
    r"identifiant",
    r"version",
    r"scenario",
    r"decoupage",
    r"split",
    r"cible_disponible",
    r"manquant$",
)


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower().strip()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def latest_version_key(path: Path) -> tuple[int, float]:
    match = re.search(r"_v(\d+)", path.stem, flags=re.IGNORECASE)
    version = int(match.group(1)) if match else -1
    return version, path.stat().st_mtime


def find_latest_file(pattern: str, explicit_path: str | None = None) -> Path:
    if explicit_path:
        path = Path(explicit_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        if not path.exists():
            raise FileNotFoundError(f"Fichier introuvable : {path}")
        return path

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
            df = pd.read_csv(path, **kwargs)
            if df.shape[1] > 1:
                return df
        except Exception as exc:
            errors.append(f"{kwargs}: {exc}")

    raise RuntimeError(
        f"Impossible de lire {path}.\n" + "\n".join(errors)
    )


def find_column(
    columns: Iterable[str],
    candidates: Iterable[str],
    required: bool = False,
) -> str | None:
    normalized = {normalize_name(column): column for column in columns}

    for candidate in candidates:
        candidate_key = normalize_name(candidate)
        if candidate_key in normalized:
            return normalized[candidate_key]

    for candidate in candidates:
        candidate_key = normalize_name(candidate)
        for normalized_name, original_name in normalized.items():
            if candidate_key and (
                candidate_key in normalized_name
                or normalized_name in candidate_key
            ):
                return original_name

    if required:
        raise KeyError(
            "Colonne requise introuvable. Candidats testés : "
            + ", ".join(candidates)
        )
    return None


def coerce_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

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
            .str.replace(r"^\((.*)\)$", r"-\1", regex=True)
            .replace(
                {
                    "": pd.NA,
                    "nan": pd.NA,
                    "None": pd.NA,
                    "-": pd.NA,
                }
            )
        )

        converted = pd.to_numeric(cleaned, errors="coerce")
        non_missing_original = series.notna().sum()

        if non_missing_original == 0:
            continue

        conversion_rate = converted.notna().sum() / non_missing_original

        if conversion_rate >= 0.90:
            result[column] = converted

    return result


def is_leakage_column(column: str, target: str) -> bool:
    normalized = normalize_name(column)

    if column == target:
        return True

    return any(
        re.search(pattern, normalized)
        for pattern in LEAKAGE_PATTERNS
    )


def select_numeric_features(
    df: pd.DataFrame,
    target: str,
    year_t: str | None,
    year_target: str | None,
) -> list[str]:
    numeric_columns = list(
        df.select_dtypes(include=[np.number, "bool"]).columns
    )

    excluded = {target}
    if year_t:
        excluded.add(year_t)
    if year_target:
        excluded.add(year_target)

    features: list[str] = []

    for column in numeric_columns:
        normalized = normalize_name(column)

        if column in excluded:
            continue

        if is_leakage_column(column, target):
            continue

        if any(
            re.search(pattern, normalized)
            for pattern in NON_FEATURE_PATTERNS
        ):
            continue

        features.append(column)

    return features


def safe_cv(mean: float, std: float) -> float:
    if pd.isna(mean) or abs(mean) < 1e-12:
        return np.nan
    return std / abs(mean)


def descriptive_statistics(
    df: pd.DataFrame,
    columns: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    total_rows = len(df)

    for column in columns:
        raw = pd.to_numeric(df[column], errors="coerce")
        positive_inf = int(np.isposinf(raw).sum())
        negative_inf = int(np.isneginf(raw).sum())

        series = raw.replace([np.inf, -np.inf], np.nan).dropna()

        n = int(series.count())
        missing = total_rows - n
        mean = series.mean() if n else np.nan
        std = series.std(ddof=1) if n > 1 else np.nan

        rows.append(
            {
                "variable": column,
                "n": n,
                "valeurs_manquantes": missing,
                "taux_manquant_pct": (
                    100 * missing / total_rows
                    if total_rows
                    else np.nan
                ),
                "moyenne": mean,
                "mediane": series.median() if n else np.nan,
                "ecart_type": std,
                "coefficient_variation": safe_cv(mean, std),
                "minimum": series.min() if n else np.nan,
                "q1": series.quantile(0.25) if n else np.nan,
                "q3": series.quantile(0.75) if n else np.nan,
                "maximum": series.max() if n else np.nan,
                "asymetrie": series.skew() if n >= 3 else np.nan,
                "kurtosis_exces": series.kurt() if n >= 4 else np.nan,
                "valeurs_uniques": int(series.nunique()) if n else 0,
                "plus_infini": positive_inf,
                "moins_infini": negative_inf,
            }
        )

    return pd.DataFrame(rows)


def iqr_outlier_diagnostics(
    df: pd.DataFrame,
    columns: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for column in columns:
        series = (
            pd.to_numeric(df[column], errors="coerce")
            .replace([np.inf, -np.inf], np.nan)
            .dropna()
        )

        if series.empty:
            continue

        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr

        if iqr == 0:
            mask = (series < q1) | (series > q3)
        else:
            mask = (series < lower) | (series > upper)

        rows.append(
            {
                "variable": column,
                "n_valide": int(series.size),
                "q1": q1,
                "q3": q3,
                "iqr": iqr,
                "borne_basse": lower,
                "borne_haute": upper,
                "nombre_outliers_iqr": int(mask.sum()),
                "taux_outliers_pct": 100 * mask.mean(),
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        result = result.sort_values(
            ["taux_outliers_pct", "nombre_outliers_iqr"],
            ascending=False,
            ignore_index=True,
        )

    return result


def correlations_with_target(
    df: pd.DataFrame,
    feature_columns: list[str],
    target: str,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for feature in feature_columns:
        pair = (
            df[[feature, target]]
            .apply(pd.to_numeric, errors="coerce")
            .replace([np.inf, -np.inf], np.nan)
            .dropna()
        )

        if (
            len(pair) < 3
            or pair[feature].nunique() < 2
            or pair[target].nunique() < 2
        ):
            pearson = np.nan
            spearman = np.nan
        else:
            pearson = pair[feature].corr(
                pair[target],
                method="pearson",
            )
            spearman = pair[feature].corr(
                pair[target],
                method="spearman",
            )

        rows.append(
            {
                "variable": feature,
                "n_paires": len(pair),
                "correlation_pearson": pearson,
                "correlation_spearman": spearman,
                "abs_pearson": (
                    abs(pearson)
                    if pd.notna(pearson)
                    else np.nan
                ),
                "abs_spearman": (
                    abs(spearman)
                    if pd.notna(spearman)
                    else np.nan
                ),
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        result = result.sort_values(
            ["abs_spearman", "abs_pearson"],
            ascending=False,
            ignore_index=True,
        )

    return result


def strong_correlation_pairs(
    correlation_matrix: pd.DataFrame,
    threshold: float = 0.90,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    columns = list(correlation_matrix.columns)

    for index, first in enumerate(columns):
        for second in columns[index + 1:]:
            value = correlation_matrix.loc[first, second]

            if pd.notna(value) and abs(value) >= threshold:
                rows.append(
                    {
                        "variable_1": first,
                        "variable_2": second,
                        "correlation": value,
                        "correlation_absolue": abs(value),
                    }
                )

    result = pd.DataFrame(rows)

    if not result.empty:
        result = result.sort_values(
            "correlation_absolue",
            ascending=False,
            ignore_index=True,
        )

    return result


def sample_summary(
    df: pd.DataFrame,
    file_path: Path,
    scenario_name: str,
    target: str,
    company: str | None,
    year_t: str | None,
    year_target: str | None,
    split: str | None,
) -> pd.DataFrame:
    target_series = pd.to_numeric(
        df[target],
        errors="coerce",
    )

    values: list[tuple[str, object]] = [
        ("scenario", scenario_name),
        ("fichier_source", file_path.name),
        ("observations", len(df)),
        ("colonnes", df.shape[1]),
        ("cible", target),
        ("cibles_non_manquantes", int(target_series.notna().sum())),
        ("cibles_manquantes", int(target_series.isna().sum())),
        ("cibles_negatives", int((target_series < 0).sum())),
        ("cibles_nulles", int((target_series == 0).sum())),
        ("cibles_positives", int((target_series > 0).sum())),
        ("doublons_lignes_completes", int(df.duplicated().sum())),
    ]

    if company:
        values.append(
            (
                "nombre_entreprises",
                int(df[company].nunique(dropna=True)),
            )
        )

    selected_year = year_target or year_t

    if selected_year:
        years = pd.to_numeric(
            df[selected_year],
            errors="coerce",
        ).dropna()

        values.extend(
            [
                ("colonne_annee_analysee", selected_year),
                (
                    "annee_min",
                    int(years.min())
                    if not years.empty
                    else np.nan,
                ),
                (
                    "annee_max",
                    int(years.max())
                    if not years.empty
                    else np.nan,
                ),
                (
                    "nombre_annees",
                    int(years.nunique())
                    if not years.empty
                    else 0,
                ),
            ]
        )

    if company and year_t:
        values.append(
            (
                "doublons_entreprise_annee_t",
                int(
                    df.duplicated(
                        [company, year_t],
                        keep=False,
                    ).sum()
                ),
            )
        )

    if split:
        split_counts = df[split].value_counts(dropna=False)

        for split_name, count in split_counts.items():
            values.append(
                (
                    f"observations_{split_name}",
                    int(count),
                )
            )

    return pd.DataFrame(
        values,
        columns=["indicateur", "valeur"],
    )


def sector_summary(
    df: pd.DataFrame,
    sector: str | None,
    target: str,
) -> pd.DataFrame:
    if not sector:
        return pd.DataFrame()

    working = df[[sector, target]].copy()
    working[target] = pd.to_numeric(
        working[target],
        errors="coerce",
    )

    result = (
        working.groupby(sector, dropna=False)[target]
        .agg(
            observations="count",
            moyenne="mean",
            mediane="median",
            ecart_type="std",
            minimum="min",
            maximum="max",
        )
        .reset_index()
        .sort_values(
            "observations",
            ascending=False,
            ignore_index=True,
        )
    )

    return result


def year_summary(
    df: pd.DataFrame,
    year_target: str | None,
    target: str,
) -> pd.DataFrame:
    if not year_target:
        return pd.DataFrame()

    working = df[[year_target, target]].copy()
    working[year_target] = pd.to_numeric(
        working[year_target],
        errors="coerce",
    )
    working[target] = pd.to_numeric(
        working[target],
        errors="coerce",
    )

    result = (
        working.groupby(year_target, dropna=False)[target]
        .agg(
            observations="count",
            moyenne="mean",
            mediane="median",
            ecart_type="std",
            minimum="min",
            maximum="max",
        )
        .reset_index()
        .sort_values(
            year_target,
            ignore_index=True,
        )
    )

    return result


def save_target_figures(
    df: pd.DataFrame,
    target: str,
    output_dir: Path,
    scenario_label: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    series = (
        pd.to_numeric(df[target], errors="coerce")
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )

    if series.empty:
        return

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(
        series,
        bins="auto",
        edgecolor="black",
        alpha=0.75,
    )
    ax.axvline(
        series.mean(),
        linestyle="--",
        linewidth=1.5,
        label="Moyenne",
    )
    ax.axvline(
        series.median(),
        linestyle=":",
        linewidth=1.8,
        label="Médiane",
    )
    ax.set_title(
        f"Distribution de {target} — {scenario_label}"
    )
    ax.set_xlabel("Montant de l'IS à t+1")
    ax.set_ylabel("Fréquence")
    ax.legend()
    fig.tight_layout()
    fig.savefig(
        output_dir / "distribution_cible_brute.png",
        dpi=180,
    )
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 3.5))
    ax.boxplot(series, vert=False, showfliers=True)
    ax.set_title(
        f"Boxplot de {target} — {scenario_label}"
    )
    ax.set_xlabel("Montant de l'IS à t+1")
    fig.tight_layout()
    fig.savefig(
        output_dir / "boxplot_cible.png",
        dpi=180,
    )
    plt.close(fig)

    logged = np.log1p(series)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(
        logged,
        bins="auto",
        edgecolor="black",
        alpha=0.75,
    )
    ax.set_title(
        f"Distribution de log(1 + {target}) — {scenario_label}"
    )
    ax.set_xlabel("log(1 + IS à t+1)")
    ax.set_ylabel("Fréquence")
    fig.tight_layout()
    fig.savefig(
        output_dir / "distribution_cible_log1p.png",
        dpi=180,
    )
    plt.close(fig)


def save_correlation_barplot(
    correlations: pd.DataFrame,
    output_path: Path,
    title: str,
) -> None:
    plot_data = (
        correlations
        .dropna(subset=["correlation_spearman"])
        .sort_values(
            "correlation_spearman",
            ascending=True,
        )
    )

    if plot_data.empty:
        return

    height = max(4.5, 0.6 * len(plot_data))

    fig, ax = plt.subplots(figsize=(10, height))
    ax.barh(
        plot_data["variable"],
        plot_data["correlation_spearman"],
    )
    ax.axvline(0, linewidth=1)
    ax.set_title(title)
    ax.set_xlabel("Corrélation de Spearman")
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_scatterplots(
    df: pd.DataFrame,
    target: str,
    correlations: pd.DataFrame,
    output_dir: Path,
    max_plots: int = 8,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    selected = (
        correlations
        .dropna(subset=["abs_spearman"])
        .head(max_plots)
    )

    for _, row in selected.iterrows():
        feature = str(row["variable"])

        pair = (
            df[[feature, target]]
            .apply(pd.to_numeric, errors="coerce")
            .replace([np.inf, -np.inf], np.nan)
            .dropna()
        )

        if len(pair) < 3:
            continue

        x = pair[feature].to_numpy(dtype=float)
        y = pair[target].to_numpy(dtype=float)

        fig, ax = plt.subplots(figsize=(7.5, 5))
        ax.scatter(x, y, alpha=0.75)

        if (
            np.unique(x).size >= 2
            and np.isfinite(x).all()
            and np.isfinite(y).all()
        ):
            try:
                slope, intercept = np.polyfit(x, y, 1)
                x_line = np.linspace(x.min(), x.max(), 100)
                y_line = intercept + slope * x_line
                ax.plot(x_line, y_line, linestyle="--")
            except (
                np.linalg.LinAlgError,
                ValueError,
                FloatingPointError,
            ):
                pass

        ax.set_title(
            f"{feature} et {target}\n"
            f"Spearman = "
            f"{row['correlation_spearman']:.3f}"
        )
        ax.set_xlabel(feature)
        ax.set_ylabel(target)
        fig.tight_layout()

        safe_name = re.sub(
            r"[^A-Za-z0-9_.-]+",
            "_",
            feature,
        )

        fig.savefig(
            output_dir / f"{safe_name}_vs_cible.png",
            dpi=180,
        )
        plt.close(fig)


def save_heatmap(
    correlation_matrix: pd.DataFrame,
    output_path: Path,
    title: str,
) -> None:
    if correlation_matrix.empty:
        return

    size = max(7, 0.8 * len(correlation_matrix.columns))

    fig, ax = plt.subplots(figsize=(size, size))
    image = ax.imshow(
        correlation_matrix,
        vmin=-1,
        vmax=1,
        aspect="auto",
    )

    ax.set_xticks(
        range(len(correlation_matrix.columns))
    )
    ax.set_xticklabels(
        correlation_matrix.columns,
        rotation=90,
    )
    ax.set_yticks(
        range(len(correlation_matrix.index))
    )
    ax.set_yticklabels(
        correlation_matrix.index,
    )
    ax.set_title(title)
    fig.colorbar(image, ax=ax)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def analyze_scenario(
    df: pd.DataFrame,
    file_path: Path,
    scenario_name: str,
    scenario_dir: Path,
    top_scatter: int,
) -> dict[str, object]:
    scenario_dir.mkdir(parents=True, exist_ok=True)
    figures_dir = scenario_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    target = find_column(
        df.columns,
        TARGET_CANDIDATES,
        required=True,
    )
    company = find_column(
        df.columns,
        COMPANY_CANDIDATES,
    )
    sector = find_column(
        df.columns,
        SECTOR_CANDIDATES,
    )
    year_t = find_column(
        df.columns,
        YEAR_T_CANDIDATES,
    )
    year_target = find_column(
        df.columns,
        YEAR_TARGET_CANDIDATES,
    )
    split = find_column(
        df.columns,
        SPLIT_CANDIDATES,
    )

    df[target] = pd.to_numeric(
        df[target],
        errors="coerce",
    )

    feature_columns = select_numeric_features(
        df=df,
        target=target,
        year_t=year_t,
        year_target=year_target,
    )

    analysis_columns = feature_columns + [target]

    summary = sample_summary(
        df=df,
        file_path=file_path,
        scenario_name=scenario_name,
        target=target,
        company=company,
        year_t=year_t,
        year_target=year_target,
        split=split,
    )

    descriptives = descriptive_statistics(
        df=df,
        columns=analysis_columns,
    )

    outliers = iqr_outlier_diagnostics(
        df=df,
        columns=analysis_columns,
    )

    correlations = correlations_with_target(
        df=df,
        feature_columns=feature_columns,
        target=target,
    )

    clean_numeric = (
        df[analysis_columns]
        .apply(pd.to_numeric, errors="coerce")
        .replace([np.inf, -np.inf], np.nan)
    )

    pearson_matrix = clean_numeric.corr(
        method="pearson",
    )
    spearman_matrix = clean_numeric.corr(
        method="spearman",
    )

    predictor_spearman = spearman_matrix.loc[
        feature_columns,
        feature_columns,
    ]

    strong_pairs_090 = strong_correlation_pairs(
        predictor_spearman,
        threshold=0.90,
    )
    strong_pairs_095 = strong_correlation_pairs(
        predictor_spearman,
        threshold=0.95,
    )

    sectors = sector_summary(
        df=df,
        sector=sector,
        target=target,
    )

    years = year_summary(
        df=df,
        year_target=year_target,
        target=target,
    )

    workbook_path = (
        scenario_dir
        / f"analyse_descriptive_{scenario_name}.xlsx"
    )

    with pd.ExcelWriter(
        workbook_path,
        engine="openpyxl",
    ) as writer:
        summary.to_excel(
            writer,
            sheet_name="Resume",
            index=False,
        )
        descriptives.to_excel(
            writer,
            sheet_name="Descriptives",
            index=False,
        )
        outliers.to_excel(
            writer,
            sheet_name="Outliers_IQR",
            index=False,
        )
        correlations.to_excel(
            writer,
            sheet_name="Correlations_cible",
            index=False,
        )
        pearson_matrix.to_excel(
            writer,
            sheet_name="Matrice_Pearson",
        )
        spearman_matrix.to_excel(
            writer,
            sheet_name="Matrice_Spearman",
        )
        strong_pairs_090.to_excel(
            writer,
            sheet_name="Paires_corr_090",
            index=False,
        )
        strong_pairs_095.to_excel(
            writer,
            sheet_name="Paires_corr_095",
            index=False,
        )

        if not sectors.empty:
            sectors.to_excel(
                writer,
                sheet_name="Analyse_secteurs",
                index=False,
            )

        if not years.empty:
            years.to_excel(
                writer,
                sheet_name="Analyse_annees",
                index=False,
            )

    descriptives.to_csv(
        scenario_dir / "descriptives.csv",
        index=False,
        encoding="utf-8-sig",
    )

    correlations.to_csv(
        scenario_dir / "correlations_avec_cible.csv",
        index=False,
        encoding="utf-8-sig",
    )

    outliers.to_csv(
        scenario_dir / "outliers_iqr.csv",
        index=False,
        encoding="utf-8-sig",
    )

    save_target_figures(
        df=df,
        target=target,
        output_dir=figures_dir / "cible",
        scenario_label=scenario_name,
    )

    save_correlation_barplot(
        correlations=correlations,
        output_path=figures_dir
        / "correlations_spearman_avec_cible.png",
        title=(
            f"Corrélations avec IS à t+1 — "
            f"{scenario_name}"
        ),
    )

    save_scatterplots(
        df=df,
        target=target,
        correlations=correlations,
        output_dir=figures_dir / "relations_cible",
        max_plots=top_scatter,
    )

    save_heatmap(
        correlation_matrix=spearman_matrix,
        output_path=figures_dir
        / "heatmap_spearman.png",
        title=(
            f"Matrice de Spearman — "
            f"{scenario_name}"
        ),
    )

    metadata = {
        "scenario": scenario_name,
        "fichier": str(file_path),
        "cible": target,
        "societe": company,
        "secteur": sector,
        "annee_t": year_t,
        "annee_cible": year_target,
        "split": split,
        "variables_explicatives": feature_columns,
        "variables_interdites": [
            column
            for column in df.columns
            if is_leakage_column(column, target)
        ],
    }

    with (
        scenario_dir / "parametres.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(
            metadata,
            file,
            ensure_ascii=False,
            indent=2,
        )

    return {
        "df": df,
        "target": target,
        "company": company,
        "sector": sector,
        "year_t": year_t,
        "year_target": year_target,
        "split": split,
        "feature_columns": feature_columns,
        "summary": summary,
        "descriptives": descriptives,
        "correlations": correlations,
        "outliers": outliers,
        "strong_pairs_090": strong_pairs_090,
    }


def compare_samples(
    structural: dict[str, object],
    extended: dict[str, object],
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    structural_df = structural["df"]
    extended_df = extended["df"]

    structural_target = structural["target"]
    extended_target = extended["target"]

    structural_company = structural["company"]
    structural_year_t = structural["year_t"]
    extended_company = extended["company"]
    extended_year_t = extended["year_t"]

    if not (
        structural_company
        and structural_year_t
        and extended_company
        and extended_year_t
    ):
        return

    structural_keys = structural_df[
        [structural_company, structural_year_t]
    ].copy()
    structural_keys.columns = ["societe_cle", "annee_cle"]

    extended_keys = extended_df[
        [extended_company, extended_year_t]
    ].copy()
    extended_keys.columns = ["societe_cle", "annee_cle"]

    structural_key_set = set(
        map(tuple, structural_keys.to_numpy())
    )
    extended_key_set = set(
        map(tuple, extended_keys.to_numpy())
    )

    common_keys = structural_key_set & extended_key_set
    only_structural = structural_key_set - extended_key_set
    only_extended = extended_key_set - structural_key_set

    sample_comparison = pd.DataFrame(
        [
            {
                "indicateur": "observations_structurelles",
                "valeur": len(structural_df),
            },
            {
                "indicateur": "observations_etendues",
                "valeur": len(extended_df),
            },
            {
                "indicateur": "paires_communes",
                "valeur": len(common_keys),
            },
            {
                "indicateur": "paires_uniquement_structurelles",
                "valeur": len(only_structural),
            },
            {
                "indicateur": "paires_uniquement_etendues",
                "valeur": len(only_extended),
            },
        ]
    )

    structural_common_features = set(
        structural["feature_columns"]
    )
    extended_common_features = set(
        extended["feature_columns"]
    )

    common_features = sorted(
        structural_common_features
        & extended_common_features
    )

    structural_common = structural_df.merge(
        pd.DataFrame(
            list(common_keys),
            columns=["societe_cle", "annee_cle"],
        ),
        left_on=[
            structural_company,
            structural_year_t,
        ],
        right_on=[
            "societe_cle",
            "annee_cle",
        ],
        how="inner",
    )

    extended_common = extended_df.merge(
        pd.DataFrame(
            list(common_keys),
            columns=["societe_cle", "annee_cle"],
        ),
        left_on=[
            extended_company,
            extended_year_t,
        ],
        right_on=[
            "societe_cle",
            "annee_cle",
        ],
        how="inner",
    )

    common_variable_rows: list[dict[str, object]] = []

    for variable in common_features:
        struct_series = pd.to_numeric(
            structural_common[variable],
            errors="coerce",
        )
        ext_series = pd.to_numeric(
            extended_common[variable],
            errors="coerce",
        )

        common_variable_rows.append(
            {
                "variable": variable,
                "n_structurel_commun": int(
                    struct_series.notna().sum()
                ),
                "moyenne_structurel_commun": (
                    struct_series.mean()
                ),
                "mediane_structurel_commun": (
                    struct_series.median()
                ),
                "n_etendu_commun": int(
                    ext_series.notna().sum()
                ),
                "moyenne_etendu_commun": (
                    ext_series.mean()
                ),
                "mediane_etendu_commun": (
                    ext_series.median()
                ),
            }
        )

    common_variable_comparison = pd.DataFrame(
        common_variable_rows
    )

    structural_target_series = pd.to_numeric(
        structural_common[structural_target],
        errors="coerce",
    )
    extended_target_series = pd.to_numeric(
        extended_common[extended_target],
        errors="coerce",
    )

    target_comparison = pd.DataFrame(
        [
            {
                "scenario": "structurel_sur_paires_communes",
                "n": int(
                    structural_target_series.notna().sum()
                ),
                "moyenne": structural_target_series.mean(),
                "mediane": structural_target_series.median(),
                "ecart_type": structural_target_series.std(),
                "minimum": structural_target_series.min(),
                "maximum": structural_target_series.max(),
                "asymetrie": structural_target_series.skew(),
                "kurtosis_exces": structural_target_series.kurt(),
            },
            {
                "scenario": "etendu_sur_paires_communes",
                "n": int(
                    extended_target_series.notna().sum()
                ),
                "moyenne": extended_target_series.mean(),
                "mediane": extended_target_series.median(),
                "ecart_type": extended_target_series.std(),
                "minimum": extended_target_series.min(),
                "maximum": extended_target_series.max(),
                "asymetrie": extended_target_series.skew(),
                "kurtosis_exces": extended_target_series.kurt(),
            },
        ]
    )

    dropped_rows = pd.DataFrame(
        sorted(only_structural),
        columns=["societe", "annee"],
    )

    added_rows = pd.DataFrame(
        sorted(only_extended),
        columns=["societe", "annee"],
    )

    workbook_path = (
        output_dir
        / "comparaison_structurel_etendu.xlsx"
    )

    with pd.ExcelWriter(
        workbook_path,
        engine="openpyxl",
    ) as writer:
        sample_comparison.to_excel(
            writer,
            sheet_name="Resume_comparaison",
            index=False,
        )
        target_comparison.to_excel(
            writer,
            sheet_name="Comparaison_cible",
            index=False,
        )
        common_variable_comparison.to_excel(
            writer,
            sheet_name="Variables_communes",
            index=False,
        )
        dropped_rows.to_excel(
            writer,
            sheet_name="Absentes_etendu",
            index=False,
        )
        added_rows.to_excel(
            writer,
            sheet_name="Uniquement_etendu",
            index=False,
        )

    fig, ax = plt.subplots(figsize=(9, 5))

    struct_target = pd.to_numeric(
        structural_df[structural_target],
        errors="coerce",
    ).dropna()

    ext_target = pd.to_numeric(
        extended_df[extended_target],
        errors="coerce",
    ).dropna()

    ax.hist(
        struct_target,
        bins="auto",
        alpha=0.5,
        label="Structurel",
    )
    ax.hist(
        ext_target,
        bins="auto",
        alpha=0.5,
        label="Étendu",
    )
    ax.set_title(
        "Comparaison des distributions de IS à t+1"
    )
    ax.set_xlabel("Montant de l'IS à t+1")
    ax.set_ylabel("Fréquence")
    ax.legend()
    fig.tight_layout()
    fig.savefig(
        output_dir
        / "comparaison_distribution_cible_brute.png",
        dpi=180,
    )
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(
        np.log1p(struct_target),
        bins="auto",
        alpha=0.5,
        label="Structurel",
    )
    ax.hist(
        np.log1p(ext_target),
        bins="auto",
        alpha=0.5,
        label="Étendu",
    )
    ax.set_title(
        "Comparaison de log(1 + IS à t+1)"
    )
    ax.set_xlabel("log(1 + IS à t+1)")
    ax.set_ylabel("Fréquence")
    ax.legend()
    fig.tight_layout()
    fig.savefig(
        output_dir
        / "comparaison_distribution_cible_log1p.png",
        dpi=180,
    )
    plt.close(fig)


def print_scenario_results(
    scenario_name: str,
    analysis: dict[str, object],
) -> None:
    summary = dict(
        zip(
            analysis["summary"]["indicateur"],
            analysis["summary"]["valeur"],
        )
    )

    descriptives = analysis["descriptives"]
    target = analysis["target"]

    target_stats = descriptives.loc[
        descriptives["variable"].eq(target)
    ].iloc[0]

    print("\n" + "=" * 78)
    print(
        f"ANALYSE DESCRIPTIVE — "
        f"{scenario_name.upper()}"
    )
    print("=" * 78)
    print(
        f"Observations : "
        f"{summary.get('observations')}"
    )
    print(
        f"Entreprises : "
        f"{summary.get('nombre_entreprises')}"
    )
    print(
        f"Période cible : "
        f"{summary.get('annee_min')}–"
        f"{summary.get('annee_max')}"
    )
    print(
        "Variables explicatives : "
        + ", ".join(
            analysis["feature_columns"]
        )
    )

    print("\nCible IS à t+1")

    for label, key in [
        ("N", "n"),
        ("Moyenne", "moyenne"),
        ("Médiane", "mediane"),
        ("Écart-type", "ecart_type"),
        ("Minimum", "minimum"),
        ("Maximum", "maximum"),
        ("Asymétrie", "asymetrie"),
        ("Kurtosis", "kurtosis_exces"),
    ]:
        value = target_stats.get(key, np.nan)

        if (
            isinstance(value, (float, np.floating))
            and pd.notna(value)
        ):
            print(
                f"  {label:<20}: "
                f"{value:,.4f}"
            )
        else:
            print(
                f"  {label:<20}: "
                f"{value}"
            )

    print(
        "\nCorrélations de Spearman "
        "avec la cible"
    )

    display_columns = [
        "variable",
        "n_paires",
        "correlation_spearman",
    ]

    print(
        analysis["correlations"][
            display_columns
        ].to_string(
            index=False,
            float_format=lambda value: f"{value:.3f}",
        )
    )

    print(
        "\nCouples de prédicteurs avec "
        "|corrélation| ≥ 0,90 : "
        f"{len(analysis['strong_pairs_090'])}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Analyse descriptive des scénarios "
            "structurel et étendu."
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
        "--extended",
        help=(
            "Chemin explicite du CSV étendu. "
            "Sinon, détection automatique."
        ),
    )

    parser.add_argument(
        "--top-scatter",
        type=int,
        default=8,
        help=(
            "Nombre maximal de nuages de points "
            "par scénario."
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

        RESULTS_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        structural_analysis = analyze_scenario(
            df=structural_df,
            file_path=structural_file,
            scenario_name="structurel",
            scenario_dir=RESULTS_DIR / "structurel",
            top_scatter=max(0, args.top_scatter),
        )

        extended_analysis = analyze_scenario(
            df=extended_df,
            file_path=extended_file,
            scenario_name="etendu",
            scenario_dir=RESULTS_DIR / "etendu",
            top_scatter=max(0, args.top_scatter),
        )

        compare_samples(
            structural=structural_analysis,
            extended=extended_analysis,
            output_dir=RESULTS_DIR / "comparaison",
        )

        print_scenario_results(
            scenario_name="structurel",
            analysis=structural_analysis,
        )

        print_scenario_results(
            scenario_name="étendu",
            analysis=extended_analysis,
        )

        print("\n" + "=" * 78)
        print(
            "ANALYSE TERMINÉE"
        )
        print(
            f"Résultats : {RESULTS_DIR}"
        )
        print("=" * 78 + "\n")

        return 0

    except Exception as exc:
        print(
            f"\nERREUR : {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())