"""Prioriser la collecte historique qui augmente réellement l'échantillon t+1.

Le script part des 482 paires potentielles et identifie, pour chaque ligne t,
les cellules manquantes parmi les quatre variables structurelles. Il donne la
priorité aux paires auxquelles il ne manque qu'une seule valeur et indique si
un rapport de l'année t ou t+1 est déjà disponible localement.

Aucune donnée financière n'est modifiée ou imputée par cette étape.
"""

from __future__ import annotations

from pathlib import Path
import re
import unicodedata

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
PANEL_FILE = ROOT / "data" / "output" / "panel_historique_final_v27.csv"
REPORTS_DIR = ROOT / "reports" / "downloaded"
OUTPUT_DIR = ROOT / "data" / "output" / "priorisation_completion_paires_v27"
OUTPUT_XLSX = OUTPUT_DIR / "priorisation_completion_paires.xlsx"

KEY = ["societe", "annee", "type_comptes_resolu"]
FEATURES = [
    "is_mad",
    "chiffre_affaires",
    "capitaux_propres",
    "immobilisations_corporelles",
]


def slug(value: str) -> str:
    """Reproduire la forme générale des dossiers de rapports téléchargés."""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", text.lower())).strip("_")


def report_index() -> pd.DataFrame:
    """Indexer les PDF locaux par dossier société et année."""
    rows = []
    if not REPORTS_DIR.exists():
        return pd.DataFrame(columns=["dossier", "annee_rapport", "fichier"])
    for path in REPORTS_DIR.rglob("*.pdf"):
        try:
            relative = path.relative_to(REPORTS_DIR)
        except ValueError:
            continue
        parts = relative.parts
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        rows.append(
            {
                "dossier": parts[0],
                "annee_rapport": int(parts[1]),
                "fichier": str(path),
            }
        )
    return pd.DataFrame(rows)


def build_pairs(panel: pd.DataFrame) -> pd.DataFrame:
    """Conserver les lignes t qui possèdent un IS observé à t+1."""
    future = panel[["societe", "annee", "type_comptes_resolu", "is_mad"]].copy()
    future["annee"] -= 1
    future.rename(columns={"is_mad": "is_cible_t_plus_1"}, inplace=True)
    return panel.merge(future, on=KEY, how="inner")


def attach_reports(candidates: pd.DataFrame, reports: pd.DataFrame) -> pd.DataFrame:
    """Signaler les sources directes et comparatives déjà présentes."""
    result = candidates.copy()
    result["dossier_attendu"] = result["societe"].map(slug)
    lookup = (
        reports.groupby(["dossier", "annee_rapport"])["fichier"]
        .agg(lambda values: " | ".join(sorted(set(values))))
        .to_dict()
        if not reports.empty
        else {}
    )
    result["rapport_annee_t"] = [
        lookup.get((folder, int(year)), "")
        for folder, year in zip(result["dossier_attendu"], result["annee"])
    ]
    result["rapport_annee_t_plus_1"] = [
        lookup.get((folder, int(year) + 1), "")
        for folder, year in zip(result["dossier_attendu"], result["annee"])
    ]
    result["rapport_local_disponible"] = (
        result["rapport_annee_t"].ne("")
        | result["rapport_annee_t_plus_1"].ne("")
    )
    return result


def main() -> None:
    """Créer le registre de collecte et résumer les gains réalisables."""
    panel = pd.read_csv(PANEL_FILE, encoding="utf-8-sig")
    panel["annee"] = pd.to_numeric(panel["annee"], errors="raise").astype(int)
    for column in FEATURES:
        panel[column] = pd.to_numeric(panel[column], errors="coerce")

    pairs = build_pairs(panel)
    pairs["variables_manquantes"] = pairs[FEATURES].apply(
        lambda row: ", ".join(row.index[row.isna()]), axis=1
    )
    pairs["nombre_variables_manquantes"] = pairs[FEATURES].isna().sum(axis=1)
    blocked = pairs[pairs["nombre_variables_manquantes"].gt(0)].copy()
    blocked["gain_paires_si_complete"] = 1
    blocked["priorite_nombre_manquants"] = blocked["nombre_variables_manquantes"]
    blocked = attach_reports(blocked, report_index())
    blocked["priorite"] = (
        blocked["priorite_nombre_manquants"] * 10
        + (~blocked["rapport_local_disponible"]).astype(int)
    )
    blocked.sort_values(
        ["priorite", "annee", "societe"], inplace=True
    )

    single = blocked[blocked["nombre_variables_manquantes"].eq(1)].copy()
    single["variable_unique_manquante"] = single["variables_manquantes"]
    single_summary = (
        single.groupby(
            ["variable_unique_manquante", "rapport_local_disponible"],
            dropna=False,
        )
        .agg(paires_deblocables=("societe", "size"), societes=("societe", "nunique"))
        .reset_index()
        .sort_values("paires_deblocables", ascending=False)
    )

    distribution = (
        blocked.groupby("nombre_variables_manquantes")
        .agg(paires_bloquees=("societe", "size"), societes=("societe", "nunique"))
        .reset_index()
    )
    summary = pd.DataFrame(
        [
            ("Paires potentielles", len(pairs)),
            ("Paires structurelles déjà complètes", int((pairs["nombre_variables_manquantes"] == 0).sum())),
            ("Paires bloquées", len(blocked)),
            ("Paires à une seule valeur manquante", len(single)),
            ("Paires à une valeur avec rapport local", int(single["rapport_local_disponible"].sum())),
            ("Sociétés concernées par ces gains immédiats", single.loc[single["rapport_local_disponible"], "societe"].nunique()),
        ],
        columns=["indicateur", "valeur"],
    )

    # Liste longue : une ligne par cellule à rechercher, utile pour suivre la collecte.
    cells = blocked.melt(
        id_vars=[
            "societe", "secteur", "annee", "type_comptes_resolu",
            "nombre_variables_manquantes", "variables_manquantes",
            "rapport_local_disponible", "rapport_annee_t",
            "rapport_annee_t_plus_1", "priorite",
        ],
        value_vars=FEATURES,
        var_name="variable",
        value_name="valeur_actuelle",
    )
    cells = cells[cells["valeur_actuelle"].isna()].drop(columns="valeur_actuelle")
    cells["statut_collecte"] = "à extraire"
    cells["valeur_extraite_mad"] = pd.NA
    cells["source_page"] = pd.NA

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    blocked.to_csv(OUTPUT_DIR / "paires_bloquees.csv", index=False, encoding="utf-8-sig")
    single.to_csv(OUTPUT_DIR / "gains_immediats.csv", index=False, encoding="utf-8-sig")
    cells.to_csv(OUTPUT_DIR / "cellules_a_collecter.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Synthese", index=False)
        distribution.to_excel(writer, sheet_name="Distribution manquants", index=False)
        single_summary.to_excel(writer, sheet_name="Gain par variable", index=False)
        single.to_excel(writer, sheet_name="Gains immediats", index=False)
        cells.to_excel(writer, sheet_name="Cellules a collecter", index=False)
        blocked.to_excel(writer, sheet_name="Toutes paires bloquees", index=False)

    print(summary.to_string(index=False))
    print("\nPaires à une cellule manquante, par variable :")
    print(single_summary.to_string(index=False))
    print(f"\nCréé : {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
