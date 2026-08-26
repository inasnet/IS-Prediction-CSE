"""Contrôles réutilisables pour les séries infra-annuelles d'IS.

Le module ne corrige aucune donnée automatiquement. Il détecte les anomalies
qui doivent être résolues à la source afin de préserver la traçabilité.
"""

from __future__ import annotations

import pandas as pd


COLONNES_MINIMALES = {"annee", "mois", "is_cumule_mdh"}


def valider_serie_is(serie: pd.DataFrame) -> list[str]:
    """Retourne la liste des erreurs bloquantes détectées dans une série."""
    erreurs: list[str] = []
    manquantes = sorted(COLONNES_MINIMALES - set(serie.columns))
    if manquantes:
        return [f"Colonnes obligatoires absentes : {', '.join(manquantes)}"]

    if serie[["annee", "mois", "is_cumule_mdh"]].isna().any().any():
        erreurs.append("Valeurs manquantes dans les colonnes obligatoires")
    if not serie["mois"].dropna().between(1, 12).all():
        erreurs.append("Mois hors de l'intervalle 1-12")
    if not serie["annee"].dropna().between(1900, 2100).all():
        erreurs.append("Année hors de l'intervalle plausible 1900-2100")
    if (serie["is_cumule_mdh"].dropna() < 0).any():
        erreurs.append("Montant cumulé d'IS négatif")
    if serie.duplicated(["annee", "mois"]).any():
        erreurs.append("Doublons année-mois")
    return erreurs


def auditer_regimes(serie: pd.DataFrame) -> pd.DataFrame:
    """Résume la couverture par régime de mesure sans les mélanger."""
    if "regime_montant" not in serie.columns:
        raise ValueError("La colonne 'regime_montant' est requise")
    return (
        serie.groupby("regime_montant", dropna=False)
        .agg(
            observations=("is_cumule_mdh", "size"),
            annee_min=("annee", "min"),
            annee_max=("annee", "max"),
            annees_distinctes=("annee", "nunique"),
        )
        .reset_index()
    )


def verifier_absence_fuite(annee_cible: int, annees_apprentissage: list[int]) -> bool:
    """Vrai si toutes les observations d'apprentissage précèdent la cible."""
    return all(int(annee) < int(annee_cible) for annee in annees_apprentissage)
