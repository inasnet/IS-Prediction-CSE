"""Analyse exploratoire des erreurs hors échantillon par secteur et taille."""

from pathlib import Path

import numpy as np
import pandas as pd


PREDICTIONS = Path("data/output/validation_temporelle_glissante_v27.xlsx")
PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUTPUT = Path("data/output/analyse_performance_par_segment_v27.xlsx")
MIN_SECTOR = 8
MIN_SIZE = 15


def build_comparison(pred, group, minimum):
    """Compare les MAE sur les mêmes observations à l'intérieur de chaque groupe."""
    scores = pred.groupby([group, "modele"], dropna=False).agg(
        observations=("erreur_absolue", "size"),
        MAE_MAD=("erreur_absolue", "mean"),
        mediane_erreur_MAD=("erreur_absolue", "median"),
    ).reset_index()
    naive = scores[scores["modele"].eq("Naif_IS_t")][[group, "MAE_MAD"]].rename(
        columns={"MAE_MAD": "MAE_naive_MAD"})
    scores = scores.merge(naive, on=group, how="left")
    scores["gain_vs_naif_pct"] = 100 * (scores["MAE_naive_MAD"]-scores["MAE_MAD"])/scores["MAE_naive_MAD"]
    eligible = scores[scores["observations"] >= minimum].copy()
    best = eligible.loc[eligible.groupby(group)["MAE_MAD"].idxmin()].copy()
    best["ML_ameliore_naif"] = ~best["modele"].eq("Naif_IS_t")
    return scores.sort_values([group, "MAE_MAD"]), best.sort_values("gain_vs_naif_pct", ascending=False)


def main():
    pred = pd.read_excel(PREDICTIONS, sheet_name="Predictions")
    panel = pd.read_csv(PANEL).reset_index().rename(columns={"index": "index_source"})
    context = panel[["index_source", "secteur", "chiffre_affaires", "capitaux_propres",
                     "type_comptes_resolu"]]
    pred = pred.merge(context, on="index_source", how="left", validate="many_to_one")

    # Les quartiles sont déterminés par le chiffre d'affaires courant.
    labels = ["Q1-Petites", "Q2", "Q3", "Q4-Grandes"]
    unique_context = context.drop_duplicates("index_source").copy()
    unique_context["classe_taille"] = pd.qcut(unique_context["chiffre_affaires"], 4,
                                               labels=labels, duplicates="drop")
    pred = pred.merge(unique_context[["index_source", "classe_taille"]], on="index_source", how="left")

    sector_all, sector_best = build_comparison(pred, "secteur", MIN_SECTOR)
    size_all, size_best = build_comparison(pred, "classe_taille", MIN_SIZE)

    # Comparaison préspécifiée du modèle le plus stable avec le naïf.
    stable = pred[pred["modele"].isin(["Naif_IS_t", "Hybride_delta_Huber"])].copy()
    stable_sector, _ = build_comparison(stable, "secteur", MIN_SECTOR)
    stable_size, _ = build_comparison(stable, "classe_taille", MIN_SIZE)

    eligible_sectors = sector_best["secteur"].nunique()
    improved_sectors = int(sector_best["ML_ameliore_naif"].sum())
    improved_sizes = int(size_best["ML_ameliore_naif"].sum())
    summary = pd.DataFrame({"indicateur": [
        "Seuil minimal par secteur", "Secteurs analysables", "Secteurs où un ML est exploratoirement meilleur",
        "Classes de taille analysables", "Classes où un ML est exploratoirement meilleur",
        "Nature de l'analyse"],
        "valeur": [MIN_SECTOR, eligible_sectors, improved_sectors, size_best["classe_taille"].nunique(),
                   improved_sizes, "Exploratoire - à confirmer hors échantillon"]})

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        sector_best.to_excel(writer, sheet_name="Meilleur par secteur", index=False)
        sector_all.to_excel(writer, sheet_name="Tous modeles secteurs", index=False)
        size_best.to_excel(writer, sheet_name="Meilleur par taille", index=False)
        size_all.to_excel(writer, sheet_name="Tous modeles tailles", index=False)
        stable_sector.to_excel(writer, sheet_name="Huber vs naif secteurs", index=False)
        stable_size.to_excel(writer, sheet_name="Huber vs naif tailles", index=False)
    print(summary.to_string(index=False))
    print("\nMeilleur modèle par classe de taille :")
    print(size_best[["classe_taille", "modele", "observations", "MAE_MAD", "gain_vs_naif_pct"]].to_string(index=False))
    print("\nSecteurs avec amélioration ML exploratoire :")
    cols = ["secteur", "modele", "observations", "MAE_MAD", "gain_vs_naif_pct"]
    print(sector_best[sector_best["ML_ameliore_naif"]][cols].to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
