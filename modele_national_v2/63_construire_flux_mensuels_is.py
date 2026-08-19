"""Construire les flux mensuels d'IS brut a partir des cumuls TGR.

La transformation est realisee separement pour chaque annee :
- janvier : flux = cumul de janvier ;
- fevrier a decembre : flux = cumul du mois - cumul du mois precedent.

Un flux n'est jamais calcule si le mois courant ou le mois precedent manque.
Cette regle evite d'imputer implicitement une observation non publiee.
"""

from pathlib import Path

import numpy as np
import pandas as pd


SOURCE = Path("data/input/is_tgr_mensuel_valide_v1.csv")
OUTPUT_CSV = Path("data/output/is_tgr_flux_mensuels_2018_2025.csv")
OUTPUT_XLSX = Path("data/output/is_tgr_flux_mensuels_2018_2025.xlsx")


def construire_flux(cumuls: pd.DataFrame) -> pd.DataFrame:
    """Retourner une grille 2018-2025 avec cumul, flux et indicateurs qualite."""
    grille = pd.MultiIndex.from_product(
        [range(2018, 2026), range(1, 13)], names=["annee", "mois"]
    ).to_frame(index=False)

    donnees = cumuls[["annee", "mois", "is_cumule_brut_mdh", "source_url", "statut"]].copy()
    donnees = donnees.sort_values(["annee", "mois"]).drop_duplicates(
        ["annee", "mois"], keep="last"
    )
    serie = grille.merge(donnees, on=["annee", "mois"], how="left")

    # Le decalage est limite a l'annee courante pour ne jamais soustraire
    # le cumul de decembre d'une annee au cumul de janvier de l'annee suivante.
    serie["cumul_mois_precedent_mdh"] = serie.groupby("annee")[
        "is_cumule_brut_mdh"
    ].shift(1)
    serie["is_flux_mensuel_brut_mdh"] = np.where(
        serie["mois"].eq(1),
        serie["is_cumule_brut_mdh"],
        serie["is_cumule_brut_mdh"] - serie["cumul_mois_precedent_mdh"],
    )

    serie["flux_calculable"] = serie["is_flux_mensuel_brut_mdh"].notna()
    serie["alerte_flux_negatif"] = serie["is_flux_mensuel_brut_mdh"].lt(0)

    # Signal exploratoire robuste et saisonnier. Un mois de mars est compare
    # aux autres mois de mars, et non aux mois ordinaires : les echeances des
    # acomptes d'IS produisent une saisonnalite forte mais economiquement normale.
    # Le signal ne supprime aucune observation.
    flux = serie["is_flux_mensuel_brut_mdh"]
    mediane_saisonniere = serie.groupby("mois")["is_flux_mensuel_brut_mdh"].transform("median")
    ecart_absolu = (flux - mediane_saisonniere).abs()
    mad_saisonnier = ecart_absolu.groupby(serie["mois"]).transform("median")
    serie["score_robuste"] = np.where(
        mad_saisonnier.gt(0),
        0.6745 * (flux - mediane_saisonniere) / mad_saisonnier,
        np.nan,
    )
    serie["alerte_flux_atypique"] = serie["score_robuste"].abs().gt(3.5)
    return serie


def controles_annuels(serie: pd.DataFrame) -> pd.DataFrame:
    """Verifier que la somme des flux reproduit exactement le cumul de decembre."""
    controles = serie.groupby("annee", as_index=False).agg(
        mois_cumules_disponibles=("is_cumule_brut_mdh", "count"),
        mois_flux_calculables=("is_flux_mensuel_brut_mdh", "count"),
        somme_flux_mdh=("is_flux_mensuel_brut_mdh", "sum"),
        cumul_decembre_mdh=(
            "is_cumule_brut_mdh",
            lambda valeurs: valeurs.iloc[-1] if len(valeurs) else np.nan,
        ),
        nombre_flux_negatifs=("alerte_flux_negatif", "sum"),
        nombre_flux_atypiques=("alerte_flux_atypique", "sum"),
    )
    controles["ecart_reconciliation_mdh"] = (
        controles["somme_flux_mdh"] - controles["cumul_decembre_mdh"]
    )
    controles["reconciliation_exacte"] = controles["ecart_reconciliation_mdh"].abs().lt(1e-9)
    return controles


def main() -> None:
    cumuls = pd.read_csv(SOURCE)
    serie = construire_flux(cumuls)
    controles = controles_annuels(serie)

    resume = pd.DataFrame(
        [
            ["Periode d'entrainement", "janvier 2018-decembre 2025"],
            ["Mois attendus", len(serie)],
            ["Cumuls bruts disponibles", int(serie["is_cumule_brut_mdh"].notna().sum())],
            ["Flux mensuels calculables", int(serie["flux_calculable"].sum())],
            ["Flux negatifs", int(serie["alerte_flux_negatif"].sum())],
            ["Flux atypiques a verifier", int(serie["alerte_flux_atypique"].sum())],
            ["Annees reconciliees exactement", int(controles["reconciliation_exacte"].sum())],
        ],
        columns=["indicateur", "valeur"],
    )

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    serie.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        serie.to_excel(writer, sheet_name="Flux mensuels", index=False)
        controles.to_excel(writer, sheet_name="Controles annuels", index=False)

    print(resume.to_string(index=False))
    print("\nControles annuels")
    print(controles.to_string(index=False))
    print(f"\nFichiers crees : {OUTPUT_CSV} ; {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
