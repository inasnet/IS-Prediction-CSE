"""Tests confirmatoires de la contribution des entreprises cotées et du TL.

Deux questions sont évaluées sans recherche opportuniste de variables :
1. Le signal de Transfer Learning améliore-t-il le modèle annuel national ?
2. Les indicateurs des sociétés améliorent-ils le nowcast TGR de juin ?

La validation est strictement chronologique (fenêtre expansive). Les faibles
effectifs sont explicitement signalés : ce script est un test de faisabilité,
pas une preuve de supériorité statistique.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler


BASE_NATIONALE = Path("data/output/base_modelisation_is_global_avec_transfert_v2.xlsx")
SERIE_TGR = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT = Path("data/output/evaluation_confirmatoire_tgr_entreprises_transfert_v1.xlsx")

VARIABLES_ENTREPRISES = [
    "croissance_somme_resultat_avant_impot_pct",
    "croissance_somme_chiffre_affaires_pct",
]
VARIABLE_TRANSFERT = "signal_transfert_pct"


def modele_ridge() -> Pipeline:
    return Pipeline(
        [
            ("imputation", SimpleImputer(strategy="median")),
            ("echelle", RobustScaler()),
            ("modele", Ridge(alpha=1.0)),
        ]
    )


def evaluation_annuelle(base: pd.DataFrame) -> pd.DataFrame:
    """Compare sans/avec TL sur exactement les mêmes années de test."""
    base = base.dropna(subset=["delta_cible_mad", "is_global_t_mad"]).sort_values("annee_cible")
    lignes = []
    for position in range(3, len(base)):
        train = base.iloc[:position]
        test = base.iloc[[position]]
        commun = ["croissance_is_global_t_pct", *VARIABLES_ENTREPRISES]
        predictions = {}
        for nom, variables in {
            "entreprises_sans_TL": commun,
            "entreprises_avec_TL": [*commun, VARIABLE_TRANSFERT],
        }.items():
            estimateur = modele_ridge()
            estimateur.fit(train[variables], train["delta_cible_mad"])
            delta = float(estimateur.predict(test[variables])[0])
            predictions[nom] = float(test["is_global_t_mad"].iloc[0] + delta)
        reel = float(test["is_global_annuel_mad"].iloc[0])
        naif = float(test["is_global_t_mad"].iloc[0])
        lignes.append(
            {
                "annee": int(test["annee_cible"].iloc[0]),
                "n_train": len(train),
                "reel_mad": reel,
                "naif_mad": naif,
                **{f"prediction_{k}_mad": v for k, v in predictions.items()},
                "erreur_naif_mad": abs(naif - reel),
                "erreur_sans_TL_mad": abs(predictions["entreprises_sans_TL"] - reel),
                "erreur_avec_TL_mad": abs(predictions["entreprises_avec_TL"] - reel),
            }
        )
    return pd.DataFrame(lignes)


def construire_nowcasts_bruts() -> pd.DataFrame:
    serie = pd.read_excel(SERIE_TGR, sheet_name="Serie consolidee")
    serie = serie.loc[
        serie["niveau_confiance"].eq("1_url_bulletin_brut") & serie["mois"].isin([6, 12])
    ]
    tableau = serie.pivot(index="annee", columns="mois", values="is_cumule_mdh")
    annees = sorted(tableau.dropna(subset=[6, 12]).index)
    lignes = []
    for annee in annees:
        historique = [a for a in annees if a < annee][-3:]
        if len(historique) < 3:
            continue
        ratio = (tableau.loc[historique, 6] / tableau.loc[historique, 12]).mean()
        lignes.append(
            {
                "annee_cible": annee,
                "nowcast_tgr_mad": float(tableau.at[annee, 6] / ratio * 1_000_000),
                "reel_mad": float(tableau.at[annee, 12] * 1_000_000),
            }
        )
    return pd.DataFrame(lignes)


def evaluation_challenger_tgr(base: pd.DataFrame) -> pd.DataFrame:
    """Teste une correction du résidu TGR par signaux d'entreprises disponibles."""
    donnees = construire_nowcasts_bruts().merge(
        base[["annee_cible", *VARIABLES_ENTREPRISES, VARIABLE_TRANSFERT]],
        on="annee_cible",
        how="inner",
    )
    donnees["residu_tgr_mad"] = donnees["reel_mad"] - donnees["nowcast_tgr_mad"]
    variables = [*VARIABLES_ENTREPRISES, VARIABLE_TRANSFERT]
    lignes = []
    for position in range(3, len(donnees)):
        train = donnees.iloc[:position]
        test = donnees.iloc[[position]]
        estimateur = modele_ridge()
        estimateur.fit(train[variables], train["residu_tgr_mad"])
        correction = float(estimateur.predict(test[variables])[0])
        tgr = float(test["nowcast_tgr_mad"].iloc[0])
        reel = float(test["reel_mad"].iloc[0])
        challenger = tgr + correction
        lignes.append(
            {
                "annee": int(test["annee_cible"].iloc[0]),
                "n_train": len(train),
                "reel_mad": reel,
                "nowcast_tgr_mad": tgr,
                "challenger_tgr_entreprises_mad": challenger,
                "erreur_tgr_mad": abs(tgr - reel),
                "erreur_challenger_mad": abs(challenger - reel),
            }
        )
    return pd.DataFrame(lignes)


def resume_metriques(annuel: pd.DataFrame, challenger: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    for famille, detail, erreurs in [
        (
            "Modèle annuel",
            annuel,
            {"Naïf": "erreur_naif_mad", "Entreprises sans TL": "erreur_sans_TL_mad", "Entreprises avec TL": "erreur_avec_TL_mad"},
        ),
        (
            "Nowcast juin brut",
            challenger,
            {"TGR seul": "erreur_tgr_mad", "TGR + entreprises + TL": "erreur_challenger_mad"},
        ),
    ]:
        for modele, colonne in erreurs.items():
            lignes.append(
                {
                    "famille": famille,
                    "modele": modele,
                    "annees_evaluees": len(detail),
                    "annee_min": detail["annee"].min() if not detail.empty else np.nan,
                    "annee_max": detail["annee"].max() if not detail.empty else np.nan,
                    "MAE_MMDH": round(detail[colonne].mean() / 1e9, 3) if not detail.empty else np.nan,
                }
            )
    return pd.DataFrame(lignes)


def main() -> None:
    base = pd.read_excel(BASE_NATIONALE, sheet_name="Base modelisation t+1")
    annuel = evaluation_annuelle(base)
    challenger = evaluation_challenger_tgr(base)
    resume = resume_metriques(annuel, challenger)
    limites = pd.DataFrame(
        {
            "limite": [
                "Validation chronologique obligatoire : aucune année future n'entre dans l'apprentissage.",
                "Le nombre d'années communes reste faible ; les résultats ne prouvent pas une supériorité statistique.",
                "Le challenger ne remplace le nowcast TGR que s'il le bat hors échantillon de manière stable.",
                "Le Transfer Learning est conservé comme expérimentation si son gain n'est pas confirmé.",
            ]
        }
    )
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        annuel.to_excel(writer, sheet_name="Validation annuelle", index=False)
        challenger.to_excel(writer, sheet_name="Challenger TGR", index=False)
        limites.to_excel(writer, sheet_name="Interpretation", index=False)
    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
