"""Élargit la validation du Transfer Learning sans mélanger IS net et brut.

Deux évaluations complémentaires sont produites :

1. transfert direct (zéro-shot) : le taux prédit au niveau des entreprises est
   appliqué à l'IS national de l'année précédente, sans calibration nationale ;
2. transfert calibré : une Ridge à un seul prédicteur apprend, en fenêtre
   expansive, le lien entre signal transféré et croissance nationale. Elle est
   comparée à une moyenne historique calculée sur les mêmes années.

Les régimes 2007-2016 (net) et 2017-2025 (brut) sont toujours séparés.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


SERIE_NATIONALE = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
SIGNAL_TRANSFERT = Path("data/output/signal_transfert_entreprise_v2.xlsx")
OUTPUT = Path("data/output/validation_elargie_transfert_par_regime_v1.xlsx")


def construire_base() -> tuple[pd.DataFrame, pd.DataFrame]:
    serie = pd.read_excel(SERIE_NATIONALE, sheet_name="Serie consolidee")
    annuel = serie.loc[serie["mois"].eq(12)].copy()
    annuel["regime_montant"] = np.select(
        [
            annuel["niveau_confiance"].eq("2_bulletin_pdf_fourni_net"),
            annuel["niveau_confiance"].eq("1_url_bulletin_brut"),
        ],
        ["net", "brut"],
        default="non_documente",
    )
    annuel = annuel.loc[annuel["regime_montant"].isin(["net", "brut"])].copy()
    annuel = annuel.rename(columns={"annee": "annee_cible", "is_cumule_mdh": "is_national_mdh"})

    signal = pd.read_excel(SIGNAL_TRANSFERT, sheet_name="Signal transfert")
    base = annuel[["annee_cible", "is_national_mdh", "regime_montant", "niveau_confiance"]].merge(
        signal[["annee_cible", "signal_transfert_pct", "n_train", "n_entreprises_predites", "statut"]],
        on="annee_cible",
        how="left",
    )
    base = base.sort_values("annee_cible").reset_index(drop=True)

    # Les variations et retards sont calculés à l'intérieur de chaque régime.
    base["is_precedent_mdh"] = base.groupby("regime_montant")["is_national_mdh"].shift(1)
    base["croissance_nationale_pct"] = base.groupby("regime_montant")["is_national_mdh"].pct_change() * 100

    inventaire = (
        base.groupby("regime_montant")
        .agg(
            annee_min=("annee_cible", "min"),
            annee_max=("annee_cible", "max"),
            annees_cible=("annee_cible", "size"),
            annees_avec_signal=("signal_transfert_pct", "count"),
        )
        .reset_index()
    )
    return base, inventaire


def evaluer_transfert_direct(base: pd.DataFrame) -> pd.DataFrame:
    """Applique directement le taux micro à la cible nationale de l'année passée."""
    test = base.dropna(subset=["is_precedent_mdh", "signal_transfert_pct"]).copy()
    test["prediction_persistance_mdh"] = test["is_precedent_mdh"]
    test["prediction_transfert_direct_mdh"] = test["is_precedent_mdh"] * (
        1 + test["signal_transfert_pct"] / 100
    )
    test["erreur_persistance_mdh"] = abs(test["prediction_persistance_mdh"] - test["is_national_mdh"])
    test["erreur_transfert_direct_mdh"] = abs(
        test["prediction_transfert_direct_mdh"] - test["is_national_mdh"]
    )
    return test[
        [
            "regime_montant", "annee_cible", "n_train", "n_entreprises_predites",
            "signal_transfert_pct", "is_precedent_mdh", "is_national_mdh",
            "prediction_persistance_mdh", "prediction_transfert_direct_mdh",
            "erreur_persistance_mdh", "erreur_transfert_direct_mdh",
        ]
    ]


def evaluer_transfert_calibre(base: pd.DataFrame) -> pd.DataFrame:
    """Teste si le TL corrige utilement une moyenne historique expansive.

    Toutes les croissances nationales antérieures alimentent la référence,
    y compris 2008-2012 dans le régime net. La Ridge apprend uniquement la
    correction résiduelle associée au signal TL disponible depuis 2013.
    """
    lignes: list[dict] = []
    minimum = {"net": 2, "brut": 3}
    for regime in ["net", "brut"]:
        regime_complet = base.loc[base["regime_montant"].eq(regime)].copy()
        # Référence calculée uniquement avec les croissances nationales passées.
        regime_complet["croissance_reference_pct"] = [
            regime_complet.loc[
                regime_complet["annee_cible"].lt(annee), "croissance_nationale_pct"
            ].dropna().mean()
            for annee in regime_complet["annee_cible"]
        ]
        regime_complet["residu_vs_reference_pct"] = (
            regime_complet["croissance_nationale_pct"]
            - regime_complet["croissance_reference_pct"]
        )
        donnees = regime_complet.dropna(
            subset=["croissance_nationale_pct", "croissance_reference_pct", "signal_transfert_pct"]
        ).copy()
        donnees = donnees.sort_values("annee_cible").reset_index(drop=True)

        for position in range(minimum[regime], len(donnees)):
            train = donnees.iloc[:position]
            test = donnees.iloc[[position]]
            modele = Pipeline(
                [("echelle", StandardScaler()), ("ridge", Ridge(alpha=1.0))]
            )
            modele.fit(train[["signal_transfert_pct"]], train["residu_vs_reference_pct"])
            correction_tl = float(modele.predict(test[["signal_transfert_pct"]])[0])
            croissance_sans_tl = float(test["croissance_reference_pct"].iloc[0])
            croissance_tl = croissance_sans_tl + correction_tl
            precedent = float(test["is_precedent_mdh"].iloc[0])
            reel = float(test["is_national_mdh"].iloc[0])
            pred_sans = precedent * (1 + croissance_sans_tl / 100)
            pred_avec = precedent * (1 + croissance_tl / 100)
            lignes.append(
                {
                    "regime_montant": regime,
                    "annee_cible": int(test["annee_cible"].iloc[0]),
                    "n_annees_apprentissage": len(train),
                    "annees_apprentissage": ", ".join(map(str, train["annee_cible"].astype(int))),
                    "signal_transfert_pct": float(test["signal_transfert_pct"].iloc[0]),
                    "croissance_predite_sans_tl_pct": croissance_sans_tl,
                    "croissance_predite_avec_tl_pct": croissance_tl,
                    "is_national_mdh": reel,
                    "prediction_sans_tl_mdh": pred_sans,
                    "prediction_avec_tl_mdh": pred_avec,
                    "erreur_sans_tl_mdh": abs(pred_sans - reel),
                    "erreur_avec_tl_mdh": abs(pred_avec - reel),
                }
            )
    return pd.DataFrame(lignes)


def resumer(direct: pd.DataFrame, calibre: pd.DataFrame) -> pd.DataFrame:
    lignes: list[dict] = []
    comparaisons = [
        ("Transfert direct", direct, "erreur_persistance_mdh", "erreur_transfert_direct_mdh", "Persistance", "Transfert direct"),
        ("Transfert calibré", calibre, "erreur_sans_tl_mdh", "erreur_avec_tl_mdh", "Sans TL", "Avec TL"),
    ]
    for experience, detail, col_ref, col_tl, nom_ref, nom_tl in comparaisons:
        for regime, groupe in detail.groupby("regime_montant"):
            mae_ref = groupe[col_ref].mean()
            mae_tl = groupe[col_tl].mean()
            lignes.append(
                {
                    "experience": experience,
                    "regime_montant": regime,
                    "annees_evaluees": len(groupe),
                    "annee_test_min": int(groupe["annee_cible"].min()),
                    "annee_test_max": int(groupe["annee_cible"].max()),
                    "modele_reference": nom_ref,
                    "MAE_reference_MMDH": round(mae_ref / 1000, 3),
                    "modele_transfert": nom_tl,
                    "MAE_transfert_MMDH": round(mae_tl / 1000, 3),
                    "gain_transfert_pct": round(100 * (mae_ref - mae_tl) / mae_ref, 1),
                    "annees_gagnees_par_tl": int((groupe[col_tl] < groupe[col_ref]).sum()),
                }
            )
    return pd.DataFrame(lignes)


def main() -> None:
    base, inventaire = construire_base()
    direct = evaluer_transfert_direct(base)
    calibre = evaluer_transfert_calibre(base)
    resume = resumer(direct, calibre)
    interpretation = pd.DataFrame(
        {
            "principe": [
                "Les années 2007-2012 alimentent l'historique national mais ne disposent pas d'un signal TL validé.",
                "Les erreurs nettes et brutes sont rapportées séparément ; aucune MAE globale net-brut n'est calculée.",
                "Le transfert direct teste le signal micro sans ajustement sur la cible nationale.",
                "Le transfert calibré isole l'apport du signal face à une référence utilisant la moyenne historique.",
                "Les résultats nets calibrés reposent sur deux tests seulement et restent purement exploratoires.",
            ]
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        inventaire.to_excel(writer, sheet_name="Inventaire", index=False)
        base.to_excel(writer, sheet_name="Base regimes", index=False)
        direct.to_excel(writer, sheet_name="Transfert direct", index=False)
        calibre.to_excel(writer, sheet_name="Transfert calibre", index=False)
        interpretation.to_excel(writer, sheet_name="Interpretation", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
