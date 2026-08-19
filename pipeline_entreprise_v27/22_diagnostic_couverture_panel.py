"""
22_diagnostic_couverture_panel.py

Diagnostic du tunnel de perte entre le panel historique complet et les
échantillons de modélisation t -> t+1 utilisés par les scripts 15 à 21.

Le panel complet compte 749 observations entreprise-année, alors que
l'échantillon de modélisation "étendu" n'en compte plus que 99. Ce script
décompose cette perte étape par étape pour distinguer ce qui relève :

1. de la contrainte de pairage temporel (même société, année consécutive,
   même type de comptes) ;
2. de la couverture réelle des variables comptables du panel, variable par
   variable, secteur par secteur et année par année.

Il ne modifie ni n'impute aucune donnée : il mesure uniquement, dans le même
esprit que 15_audit_historique_modelisation.py.

Sorties :
    data/output/diagnostic_couverture_panel_v27/
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT_ROOT / "data" / "output" / "panel_historique_final_v27.csv"
RESULTS_DIR = PROJECT_ROOT / "data" / "output" / "diagnostic_couverture_panel_v27"

TARGET = "is_mad"
KEY = ["societe", "annee", "type_comptes_resolu"]

# Même définition que 15_audit_historique_modelisation.py : les variables
# explicatives sont observées à la date t, la cible à t+1.
STRUCTURAL_FEATURES = [
    "is_mad",
    "chiffre_affaires",
    "capitaux_propres",
    "immobilisations_corporelles",
]
EXTENDED_FEATURES = STRUCTURAL_FEATURES + [
    "resultat_avant_impot",
    "resultat_net",
]
ALL_FINANCIAL_VARIABLES = [
    "is_mad",
    "chiffre_affaires",
    "ebit",
    "resultat_financier",
    "resultat_avant_impot",
    "resultat_net",
    "total_actif",
    "capitaux_propres",
    "total_dettes",
    "dettes_financieres",
    "tresorerie_equivalents",
    "ebitda",
    "immobilisations_corporelles",
    "impot_differe",
]


def load_panel() -> pd.DataFrame:
    """Charger le panel et convertir les variables financières en numérique."""
    panel = pd.read_csv(SOURCE, encoding="utf-8-sig")
    panel["annee"] = pd.to_numeric(panel["annee"], errors="raise").astype(int)
    for variable in ALL_FINANCIAL_VARIABLES:
        panel[variable] = pd.to_numeric(panel[variable], errors="coerce")
    return panel


def build_paired_sample(panel: pd.DataFrame) -> pd.DataFrame:
    """Apparier chaque ligne t à sa cible t+1, même société et même type de comptes."""
    current = panel.copy()
    future = panel[["societe", "annee", "type_comptes_resolu", TARGET]].copy()
    future["annee"] = future["annee"] - 1
    future = future.rename(columns={TARGET: "is_cible_t_plus_1"})
    return current.merge(future, on=KEY, how="inner")


def funnel_table(
    panel: pd.DataFrame,
    paired: pd.DataFrame,
    structural_sample: pd.DataFrame,
    extended_sample: pd.DataFrame,
) -> pd.DataFrame:
    """Décomposer la perte d'observations étape par étape."""
    rows = [
        ("1. Panel complet", panel),
        ("2. Après appariement t -> t+1 (même type de comptes)", paired),
        ("3. Échantillon structurel (4 variables complètes)", structural_sample),
        ("4. Échantillon étendu (+RCAI, +résultat net)", extended_sample),
    ]
    observations = [len(frame) for _, frame in rows]
    losses = [0] + [
        observations[i - 1] - observations[i] for i in range(1, len(observations))
    ]
    return pd.DataFrame(
        {
            "etape": [label for label, _ in rows],
            "observations": observations,
            "societes": [frame["societe"].nunique() for _, frame in rows],
            "perte_vs_etape_precedente": losses,
        }
    )


def unpaired_reason_by_year(panel: pd.DataFrame, paired: pd.DataFrame) -> pd.DataFrame:
    """Situer dans le temps les lignes sans paire t+1, en isolant la dernière année."""
    paired_keys = set(
        zip(paired["societe"], paired["annee"], paired["type_comptes_resolu"])
    )
    panel = panel.copy()
    panel["a_une_paire"] = [
        key in paired_keys
        for key in zip(panel["societe"], panel["annee"], panel["type_comptes_resolu"])
    ]
    unpaired = panel.loc[~panel["a_une_paire"]]
    last_year = panel["annee"].max()
    table = (
        unpaired.groupby("annee").size().rename("observations_sans_paire").reset_index()
    )
    table["cause_probable"] = np.where(
        table["annee"].eq(last_year),
        "Dernière année observée : pas encore de t+1 (perte mécanique)",
        "Trou d'historique ou changement de type de comptes",
    )
    return table


def missingness_on_paired(paired: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Mesurer, parmi les lignes déjà appariées, ce que coûte chaque variable."""
    n = len(paired)
    rows = []
    for feature in features:
        missing = int(paired[feature].isna().sum())
        rows.append(
            {
                "variable": feature,
                "lignes_manquantes": missing,
                "pct_lignes_appariees": round(100 * missing / n, 1) if n else 0.0,
            }
        )
    return pd.DataFrame(rows).sort_values("lignes_manquantes", ascending=False)


def extra_cost_of_fiscal_variables(paired: pd.DataFrame) -> pd.DataFrame:
    """Isoler le coût propre de RCAI/résultat net, au-delà du socle structurel."""
    structural_ok = paired.dropna(subset=STRUCTURAL_FEATURES)
    lost = structural_ok[
        structural_ok[["resultat_avant_impot", "resultat_net"]].isna().any(axis=1)
    ]
    return lost.groupby("annee").size().rename("lignes_perdues_en_plus").reset_index()


def coverage_by_variable(panel: pd.DataFrame) -> pd.DataFrame:
    """Mesurer la couverture globale de chaque variable financière du panel."""
    rows = []
    for variable in ALL_FINANCIAL_VARIABLES:
        available = int(panel[variable].notna().sum())
        rows.append(
            {
                "variable": variable,
                "taux_couverture_pct": round(100 * available / len(panel), 1),
                "valeurs_disponibles": available,
                "valeurs_manquantes": len(panel) - available,
            }
        )
    return pd.DataFrame(rows).sort_values("taux_couverture_pct", ascending=False)


def coverage_by_sector(panel: pd.DataFrame, variable: str) -> pd.DataFrame:
    """Vérifier si le manque d'une variable est sectoriel ou général."""
    table = panel.groupby("secteur").agg(
        observations=(variable, "size"),
        valeurs_disponibles=(variable, "count"),
    )
    table["pct_manquant"] = round(
        100 * (1 - table["valeurs_disponibles"] / table["observations"]), 1
    )
    return table.reset_index().sort_values("pct_manquant", ascending=False)


def coverage_by_year(panel: pd.DataFrame, variable: str) -> pd.DataFrame:
    """Vérifier si le manque d'une variable s'améliore sur les années récentes."""
    table = panel.groupby("annee").agg(
        observations=(variable, "size"),
        valeurs_disponibles=(variable, "count"),
    )
    table["pct_manquant"] = round(
        100 * (1 - table["valeurs_disponibles"] / table["observations"]), 1
    )
    return table.reset_index()


def alternative_structural_feature_set(paired: pd.DataFrame) -> pd.DataFrame:
    """Tester si remplacer chiffre_affaires par total_actif récupère des lignes."""
    variants = {
        "structurel actuel (chiffre_affaires)": STRUCTURAL_FEATURES,
        "variante (total_actif au lieu de chiffre_affaires)": [
            "is_mad",
            "total_actif",
            "capitaux_propres",
            "immobilisations_corporelles",
        ],
    }
    rows = []
    for label, features in variants.items():
        sample = paired.dropna(subset=[*features, "is_cible_t_plus_1"])
        rows.append(
            {
                "variante": label,
                "observations": len(sample),
                "societes": sample["societe"].nunique(),
            }
        )
    return pd.DataFrame(rows)


def build_recommendations() -> pd.DataFrame:
    return pd.DataFrame(
        [
            (
                1,
                "Ne pas assouplir le dropna des scripts 15/17 pour 'récupérer' des "
                "lignes : le déficit vient de la couverture d'extraction en amont, "
                "pas du filtre de pairage lui-même.",
            ),
            (
                2,
                "Traiter la perte liée à la dernière année observée comme mécanique "
                "et inévitable, pas comme une anomalie à corriger.",
            ),
            (
                3,
                "Ne pas exiger chiffre_affaires comme variable obligatoire pour les "
                "secteurs financiers (Banques, Sociétés de financement) : le concept "
                "ne s'y applique pas (elles publient un Produit Net Bancaire).",
            ),
            (
                4,
                "Documenter N=99/122 dans le rapport comme une conséquence mesurée "
                "de la couverture du panel (28,8% à 100% selon la variable), pas "
                "comme un choix arbitraire de modélisation.",
            ),
            (
                5,
                "Pour la tâche source du Transfer Learning, préférer des variables à "
                "forte couverture (is_mad 100%, resultat_net 76%) afin de maximiser "
                "le volume disponible en pré-entraînement.",
            ),
        ],
        columns=["ordre", "recommandation"],
    )


def main() -> None:
    panel = load_panel()
    paired = build_paired_sample(panel)

    structural_sample = paired.dropna(
        subset=[*STRUCTURAL_FEATURES, "is_cible_t_plus_1"]
    )
    extended_sample = paired.dropna(subset=[*EXTENDED_FEATURES, "is_cible_t_plus_1"])

    funnel = funnel_table(panel, paired, structural_sample, extended_sample)
    unpaired = unpaired_reason_by_year(panel, paired)
    missing_extended = missingness_on_paired(paired, EXTENDED_FEATURES)
    extra_cost = extra_cost_of_fiscal_variables(paired)
    variable_coverage = coverage_by_variable(panel)
    sector_coverage_ca = coverage_by_sector(panel, "chiffre_affaires")
    year_coverage_actif = coverage_by_year(panel, "total_actif")
    alternative = alternative_structural_feature_set(paired)
    recommendations = build_recommendations()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(
        RESULTS_DIR / "diagnostic_couverture_panel.xlsx", engine="openpyxl"
    ) as writer:
        funnel.to_excel(writer, sheet_name="Entonnoir", index=False)
        unpaired.to_excel(writer, sheet_name="Lignes sans paire", index=False)
        missing_extended.to_excel(writer, sheet_name="Manquants sur paires", index=False)
        extra_cost.to_excel(writer, sheet_name="Cout RCAI-resultat net", index=False)
        variable_coverage.to_excel(writer, sheet_name="Couverture variables", index=False)
        sector_coverage_ca.to_excel(writer, sheet_name="Couverture CA par secteur", index=False)
        year_coverage_actif.to_excel(writer, sheet_name="Couverture actif par annee", index=False)
        alternative.to_excel(writer, sheet_name="Variante total_actif", index=False)
        recommendations.to_excel(writer, sheet_name="Recommandations", index=False)

    funnel.to_csv(RESULTS_DIR / "entonnoir.csv", index=False, encoding="utf-8-sig")
    variable_coverage.to_csv(
        RESULTS_DIR / "couverture_variables.csv", index=False, encoding="utf-8-sig"
    )
    sector_coverage_ca.to_csv(
        RESULTS_DIR / "couverture_ca_par_secteur.csv", index=False, encoding="utf-8-sig"
    )

    print("=" * 100)
    print("DIAGNOSTIC DE COUVERTURE DU PANEL — ENTONNOIR t -> t+1")
    print("=" * 100)
    print(funnel.to_string(index=False))
    print("\nCouverture globale des variables financières :")
    print(variable_coverage.to_string(index=False))
    print(f"\nRésultats enregistrés dans : {RESULTS_DIR}")
    print("=" * 100)


if __name__ == "__main__":
    main()
