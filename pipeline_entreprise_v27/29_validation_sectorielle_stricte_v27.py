"""Validation sectorielle séquentielle sans sélection sur la période évaluée."""

from pathlib import Path

import numpy as np
import pandas as pd


ROLLING = Path("data/output/validation_temporelle_glissante_v27.xlsx")
PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUTPUT = Path("data/output/validation_sectorielle_stricte_v27.xlsx")
MIN_HISTORY = 6
MIN_TEST = 2


def main():
    pred = pd.read_excel(ROLLING, sheet_name="Predictions")
    panel = pd.read_csv(PANEL).reset_index().rename(columns={"index": "index_source"})
    pred = pred.merge(panel[["index_source", "secteur"]], on="index_source", how="left",
                      validate="many_to_one")
    fold_order = {name: i for i, name in enumerate(sorted(pred["fenetre"].unique()))}
    pred["ordre_fenetre"] = pred["fenetre"].map(fold_order)
    models = sorted(pred["modele"].unique())
    decisions, evaluated = [], []

    for sector in sorted(pred["secteur"].dropna().unique()):
        sector_data = pred[pred["secteur"].eq(sector)]
        for fold, order in fold_order.items():
            if order == 0:
                continue
            history = sector_data[sector_data["ordre_fenetre"] < order]
            current = sector_data[sector_data["ordre_fenetre"] == order]
            history_counts = history.groupby("modele").size()
            eligible = history_counts[history_counts >= MIN_HISTORY].index
            current_n = current[current["modele"].eq("Naif_IS_t")].shape[0]
            if len(eligible) == 0 or current_n < MIN_TEST:
                continue
            past_mae = history[history["modele"].isin(eligible)].groupby("modele")["erreur_absolue"].mean()
            selected = past_mae.idxmin()
            chosen = current[current["modele"].eq(selected)].copy()
            naive = current[current["modele"].eq("Naif_IS_t")].copy()
            if len(chosen) != len(naive):
                continue
            decisions.append({"secteur": sector, "fenetre": fold, "modele_selectionne": selected,
                              "observations_historiques": int(history_counts[selected]),
                              "MAE_historique_selection": past_mae[selected], "observations_test": len(chosen)})
            chosen["strategie"] = "Selection_sectorielle_sequentielle"
            naive["strategie"] = "Naif_IS_t"
            evaluated.extend([chosen, naive])

    eval_df = pd.concat(evaluated, ignore_index=True)
    by_sector = eval_df.groupby(["secteur", "strategie"]).agg(
        observations=("erreur_absolue", "size"), MAE_MAD=("erreur_absolue", "mean"),
        mediane_erreur_MAD=("erreur_absolue", "median")).reset_index()
    wide = by_sector.pivot(index="secteur", columns="strategie", values=["observations", "MAE_MAD"]).reset_index()
    wide.columns = ["secteur" if c[0] == "secteur" else f"{c[0]}_{c[1]}" for c in wide.columns]
    wide["gain_vs_naif_pct"] = 100 * (
        wide["MAE_MAD_Naif_IS_t"]-wide["MAE_MAD_Selection_sectorielle_sequentielle"]
    ) / wide["MAE_MAD_Naif_IS_t"]
    wide["strategie_ml_meilleure"] = wide["gain_vs_naif_pct"] > 0
    wide = wide.sort_values("gain_vs_naif_pct", ascending=False)

    global_scores = eval_df.groupby("strategie").agg(
        observations=("erreur_absolue", "size"), MAE_MAD=("erreur_absolue", "mean")
    ).reset_index()
    naive_mae = global_scores.query("strategie=='Naif_IS_t'")["MAE_MAD"].iloc[0]
    ml_mae = global_scores.query("strategie=='Selection_sectorielle_sequentielle'")["MAE_MAD"].iloc[0]
    summary = pd.DataFrame({"indicateur": [
        "Règle de sélection", "Minimum historique par secteur", "Minimum test par fenêtre",
        "Secteurs évaluables", "Secteurs où la stratégie ML est meilleure", "Observations évaluées",
        "MAE naïve globale (MAD)", "MAE sélection sectorielle (MAD)", "Gain global (%)"],
        "valeur": ["Meilleure MAE sur les fenêtres passées uniquement", MIN_HISTORY, MIN_TEST,
                   len(wide), int(wide["strategie_ml_meilleure"].sum()),
                   int(global_scores["observations"].max()), naive_mae, ml_mae,
                   100*(naive_mae-ml_mae)/naive_mae]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        wide.to_excel(writer, sheet_name="Resultats secteurs", index=False)
        pd.DataFrame(decisions).to_excel(writer, sheet_name="Decisions temporelles", index=False)
        eval_df.to_excel(writer, sheet_name="Predictions evaluees", index=False)
    print(summary.to_string(index=False))
    print("\nRésultats sectoriels stricts :")
    print(wide[["secteur", "observations_Naif_IS_t", "gain_vs_naif_pct",
                "strategie_ml_meilleure"]].to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
