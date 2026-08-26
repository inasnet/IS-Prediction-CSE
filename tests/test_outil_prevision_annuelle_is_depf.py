"""Tests de non-régression de l'outil opérationnel de prévision annuelle."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

import outil_prevision_annuelle_is_depf as outil
from validation_donnees_is import (
    auditer_regimes,
    valider_serie_is,
    verifier_absence_fuite,
)


def construire_cumuls() -> pd.DataFrame:
    """Petit jeu synthétique dont les résultats sont calculables à la main."""
    index = list(range(2018, 2024))
    df = pd.DataFrame(index=index, columns=[1, 6, 12], dtype=float)
    decembres = {2018: 100, 2019: 110, 2020: 120, 2021: 130, 2022: 140}
    for annee, decembre in decembres.items():
        df.at[annee, 1] = decembre * 0.10
        df.at[annee, 6] = decembre * 0.50
        df.at[annee, 12] = decembre
    df.at[2023, 1] = 15
    df.at[2023, 6] = 75
    return df


class TestOutilPrevision(unittest.TestCase):
    def setUp(self) -> None:
        self.cumule = construire_cumuls()
        self.decembre = self.cumule[12].dropna()

    def test_detecte_derniere_annee_incomplete(self) -> None:
        self.assertEqual(outil.detecter_annee_en_cours(self.cumule), (2023, 6))

    def test_aucune_annee_incomplete(self) -> None:
        complet = self.cumule.drop(index=2023)
        self.assertEqual(outil.detecter_annee_en_cours(complet), (None, None))

    def test_nowcast_utilise_uniquement_les_trois_annees_anterieures(self) -> None:
        resultat = outil.prevoir_annee_en_cours(self.cumule, self.decembre, 2023, 6)
        # Les trois ratios historiques valent 0,5 : 75 / 0,5 = 150.
        self.assertAlmostEqual(resultat["nowcast_mdh"], 150.0)
        self.assertEqual(resultat["nowcast_mois_utilise"], 6)

    def test_une_valeur_future_ne_change_pas_le_nowcast_2023(self) -> None:
        reference = outil.prevoir_annee_en_cours(self.cumule, self.decembre, 2023, 6)["nowcast_mdh"]
        modifie = self.cumule.copy()
        modifie.loc[2024, [1, 6, 12]] = [999, 999, 999]
        obtenu = outil.prevoir_annee_en_cours(modifie, modifie[12].dropna(), 2023, 6)["nowcast_mdh"]
        self.assertAlmostEqual(reference, obtenu)

    def test_backtest_nowcast_retourne_des_metriques_finies(self) -> None:
        resume = outil.backtester_nowcast(self.cumule, self.decembre)
        self.assertFalse(resume.empty)
        self.assertTrue(np.isfinite(resume["MAE_nowcast_MMDH"]).all())
        self.assertTrue((resume["annees_evaluees"] > 0).all())

    def test_intervalle_nutilise_que_la_croissance_passee(self) -> None:
        decembre = pd.Series(
            [100, 110, 121, 133.1, 146.41, 161.051, 177.1561],
            index=[2010, 2011, 2012, 2013, 2014, 2015, 2016],
        )
        resultat = outil.backtester_intervalle(decembre)
        self.assertFalse(resultat.empty)
        # Croissance constante de 10 % : la réalisation doit être couverte.
        self.assertTrue(resultat["dans_intervalle_90pct"].all())

    def test_position_du_nowcast(self) -> None:
        prevision = {
            "nowcast_mdh": 115, "q5_mdh": 80, "q25_mdh": 90,
            "q50_mdh": 100, "q75_mdh": 110, "q95_mdh": 120,
        }
        self.assertEqual(
            outil.position_nowcast_dans_intervalle(prevision),
            "entre le 75e et le 95e percentile",
        )


class TestQualiteDonnees(unittest.TestCase):
    def serie_valide(self) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "annee": [2023, 2023, 2024, 2024],
                "mois": [6, 12, 6, 12],
                "is_cumule_mdh": [50, 100, 60, 120],
                "regime_montant": ["brut"] * 4,
            }
        )

    def test_serie_valide_sans_erreur(self) -> None:
        self.assertEqual(valider_serie_is(self.serie_valide()), [])

    def test_colonne_obligatoire_absente(self) -> None:
        erreurs = valider_serie_is(self.serie_valide().drop(columns="mois"))
        self.assertTrue(any("mois" in erreur for erreur in erreurs))

    def test_mois_hors_limites(self) -> None:
        serie = self.serie_valide()
        serie.loc[0, "mois"] = 13
        self.assertIn("Mois hors de l'intervalle 1-12", valider_serie_is(serie))

    def test_doublon_annee_mois(self) -> None:
        serie = pd.concat([self.serie_valide(), self.serie_valide().iloc[[0]]])
        self.assertIn("Doublons année-mois", valider_serie_is(serie))

    def test_montant_negatif(self) -> None:
        serie = self.serie_valide()
        serie.loc[0, "is_cumule_mdh"] = -1
        self.assertIn("Montant cumulé d'IS négatif", valider_serie_is(serie))

    def test_valeur_obligatoire_manquante(self) -> None:
        serie = self.serie_valide()
        serie.loc[0, "is_cumule_mdh"] = np.nan
        self.assertIn(
            "Valeurs manquantes dans les colonnes obligatoires",
            valider_serie_is(serie),
        )

    def test_audit_ne_fusionne_pas_les_regimes(self) -> None:
        serie = self.serie_valide()
        serie.loc[serie["annee"].eq(2023), "regime_montant"] = "net"
        audit = auditer_regimes(serie)
        self.assertEqual(set(audit["regime_montant"]), {"net", "brut"})

    def test_controle_anti_fuite(self) -> None:
        self.assertTrue(verifier_absence_fuite(2025, [2021, 2022, 2024]))
        self.assertFalse(verifier_absence_fuite(2025, [2021, 2025]))


if __name__ == "__main__":
    unittest.main()
