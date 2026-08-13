"""Construit et audite l'échantillon final utilisé pour prévoir l'IS à t+1.

Le script conserve uniquement les paires entreprise--année consécutives et les
quatre variables structurelles retenues. Il ne réalise aucune imputation : les
valeurs observées et les alertes restent donc traçables.
"""

from pathlib import Path

import numpy as np
import pandas as pd


SOURCE = Path("data/output/panel_historique_final_v27.csv")
OUT_CSV = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUT_XLSX = Path("data/output/audit_echantillon_structurel_v27.xlsx")
KEY = ["societe", "annee", "type_comptes_resolu"]
FEATURES = [
    "is_mad",
    "chiffre_affaires",
    "capitaux_propres",
    "immobilisations_corporelles",
]


def main() -> None:
    panel = pd.read_csv(SOURCE)
    numeric = FEATURES + ["annee"]
    panel[numeric] = panel[numeric].apply(pd.to_numeric, errors="coerce")

    # La cible est l'IS observé exactement l'année suivante, pour la même
    # entreprise et le même périmètre comptable (social ou consolidé).
    cible = panel[KEY + ["is_mad"]].copy()
    cible["annee"] -= 1
    cible = cible.rename(columns={"is_mad": "is_cible_t_plus_1"})
    base = panel.merge(cible, on=KEY, how="left", validate="many_to_one")

    required = FEATURES + ["is_cible_t_plus_1"]
    sample = base.dropna(subset=required).copy()
    sample = sample[np.isfinite(sample[required]).all(axis=1)].copy()
    sample["annee_cible"] = sample["annee"] + 1

    # Découpage strictement chronologique, sans fuite d'information future.
    sample["echantillon"] = np.select(
        [sample["annee_cible"] <= 2019, sample["annee_cible"] <= 2022],
        ["entrainement", "validation"],
        default="test",
    )

    # Les anomalies sont signalées, et non supprimées automatiquement.
    alerts = []
    rules = {
        "IS courant négatif": sample["is_mad"] < 0,
        "IS cible négatif": sample["is_cible_t_plus_1"] < 0,
        "Chiffre d'affaires non positif": sample["chiffre_affaires"] <= 0,
        "Immobilisations corporelles négatives": sample["immobilisations_corporelles"] < 0,
        "Capitaux propres négatifs": sample["capitaux_propres"] < 0,
    }
    for label, mask in rules.items():
        flagged = sample.loc[mask, KEY + required + ["annee_cible"]].copy()
        flagged.insert(0, "alerte", label)
        alerts.append(flagged)
    alerts = pd.concat(alerts, ignore_index=True) if alerts else pd.DataFrame()

    duplicates_panel = int(panel.duplicated(KEY).sum())
    duplicates_sample = int(sample.duplicated(KEY).sum())
    summary = pd.DataFrame(
        {
            "indicateur": [
                "Lignes du panel V27", "Entreprises du panel", "Paires potentielles t vers t+1",
                "Paires structurelles complètes", "Entreprises dans l'échantillon ML",
                "Année cible minimale", "Année cible maximale", "Doublons panel",
                "Doublons échantillon", "Alertes métier (non exclusives)",
            ],
            "valeur": [
                len(panel), panel["societe"].nunique(), base["is_cible_t_plus_1"].notna().sum(),
                len(sample), sample["societe"].nunique(), sample["annee_cible"].min(),
                sample["annee_cible"].max(), duplicates_panel, duplicates_sample, len(alerts),
            ],
        }
    )

    by_year = sample.groupby("annee_cible").agg(
        observations=("societe", "size"), entreprises=("societe", "nunique")
    ).reset_index()
    by_sector = sample.groupby("secteur", dropna=False).agg(
        observations=("societe", "size"), entreprises=("societe", "nunique")
    ).reset_index().sort_values("observations", ascending=False)
    by_scope = sample.groupby("type_comptes_resolu", dropna=False).agg(
        observations=("societe", "size"), entreprises=("societe", "nunique")
    ).reset_index()
    controls = sample[required].describe(percentiles=[.01, .05, .25, .5, .75, .95, .99]).T.reset_index()

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        sample.to_excel(writer, sheet_name="Echantillon ML", index=False)
        alerts.to_excel(writer, sheet_name="Alertes", index=False)
        by_year.to_excel(writer, sheet_name="Par annee", index=False)
        by_sector.to_excel(writer, sheet_name="Par secteur", index=False)
        by_scope.to_excel(writer, sheet_name="Par perimetre", index=False)
        controls.to_excel(writer, sheet_name="Statistiques", index=False)

    print(summary.to_string(index=False))
    print("\nRépartition chronologique :")
    print(sample["echantillon"].value_counts().to_string())
    print(f"\nCréés : {OUT_CSV} et {OUT_XLSX}")


if __name__ == "__main__":
    main()
