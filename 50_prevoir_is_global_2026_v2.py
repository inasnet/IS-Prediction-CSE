"""Prévision nationale d'IS 2026, version honnête (v2).

Différence essentielle avec 50_prevoir_is_global_2026.py (v1) : celui-ci
présentait le modèle Ridge combiné comme prévision centrale, la persistance
n'apparaissant qu'en comparaison. Or 47/48_v2 ont montré qu'aucune différence
stable entre le modèle et la persistance n'est démontrée sur ce jeu de
données (intervalle bootstrap incluant zéro, seulement 7 observations
hors échantillon). La prévision centrale doit donc être celle qui a le
mieux résisté à l'ensemble des tests menés dans ce projet, à tous les
niveaux (entreprise, secteur, national) : la persistance. Le modèle Ridge
est conservé, mais présenté comme estimation exploratoire secondaire.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

BASE = Path("data/output/base_modelisation_is_global_v2.xlsx")
RESULTS = Path("data/output/resultats_is_global_indicateurs_cotes_v2.xlsx")
OUTPUT = Path("data/output/prevision_is_global_2026_v2.xlsx")

FEATURES = [
    "croissance_is_global_t_pct",
    "croissance_somme_resultat_avant_impot_pct",
    "croissance_somme_chiffre_affaires_pct",
]
RIDGE_ALPHA = 1.0  # identique à 47_v2 : valeur fixée a priori, non ajustée.


def naive_interval(errors_mad: np.ndarray) -> float:
    """Rayon = plus grande erreur absolue observée en LOOCV (7 points : un
    quantile à 80% classique n'a pas de sens statistique fiable ici, on
    préfère être transparent plutôt que de calculer un intervalle faussement
    précis)."""
    return float(np.max(np.abs(errors_mad)))


def main() -> None:
    base = pd.read_excel(BASE, sheet_name="Base modelisation t+1")
    annual = pd.read_excel(BASE, sheet_name="IS global annuel (source TGR)")
    aggregates = pd.read_excel(BASE, sheet_name="Agregats panel fixe")
    predictions = pd.read_excel(RESULTS, sheet_name="Predictions LOOCV")

    is2025 = annual.loc[annual["annee"].eq(2025), "is_global_annuel_mad"].iloc[0]

    row2025 = aggregates[aggregates["annee_variables"].eq(2025)].copy()
    if len(row2025) != 1:
        raise ValueError("Indicateurs 2025 introuvables ou non uniques pour le panel fixe.")
    row2025["croissance_is_global_t_pct"] = annual.loc[
        annual["annee"].eq(2025), "croissance_is_global_pct"
    ].iloc[0]

    if row2025[FEATURES].isna().any(axis=None):
        raise ValueError("Indicateurs 2025 incomplets pour la spécification retenue.")

    usable = base.dropna(subset=FEATURES + ["delta_cible_mad"])
    model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
    model.fit(usable[FEATURES], usable["delta_cible_mad"] / 1e9)
    lo, hi = np.quantile(usable["delta_cible_mad"], [0.05, 0.95])
    correction = float(np.clip(model.predict(row2025[FEATURES])[0] * 1e9, lo, hi))
    pred_modele = max(0.0, is2025 + correction)
    pred_naif = is2025

    rayon_naif = naive_interval(predictions["erreur_naif_mad"].to_numpy())
    rayon_modele = naive_interval(predictions["erreur_modele_mad"].to_numpy())

    forecasts = pd.DataFrame(
        {
            "modele": ["Persistance (recommandé)", "Ridge combiné (exploratoire)"],
            "prevision_2026_mmdh": [pred_naif / 1e9, pred_modele / 1e9],
            "variation_vs_2025_pct": [
                0.0, 100 * (pred_modele - is2025) / is2025,
            ],
            "borne_basse_mmdh": [
                max(0.0, (pred_naif - rayon_naif) / 1e9),
                max(0.0, (pred_modele - rayon_modele) / 1e9),
            ],
            "borne_haute_mmdh": [
                (pred_naif + rayon_naif) / 1e9,
                (pred_modele + rayon_modele) / 1e9,
            ],
            "largeur_intervalle": [
                "plus grande erreur absolue observée en LOOCV (7 obs.) -- indicatif",
                "plus grande erreur absolue observée en LOOCV (7 obs.) -- indicatif",
            ],
        }
    )

    summary = pd.DataFrame(
        {
            "indicateur": [
                "IS global observé 2025 (MMDH)",
                "Prévision recommandée 2026 (MMDH)",
                "Justification",
                "Prévision alternative, modèle Ridge combiné (MMDH)",
                "Statut du modèle Ridge",
            ],
            "valeur": [
                round(is2025 / 1e9, 3),
                round(pred_naif / 1e9, 3),
                "Aucun modèle testé dans ce projet (niveau entreprise, sectoriel, "
                "national) n'a démontré d'avantage statistiquement stable sur la "
                "persistance ; elle est donc retenue comme prévision centrale.",
                round(pred_modele / 1e9, 3),
                "Exploratoire : différence non significative avec la persistance "
                "(cf. 48_robustesse_is_global_indicateurs_cotes_v2.py), fourni à "
                "titre indicatif seulement.",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        forecasts.to_excel(writer, sheet_name="Comparaison modeles", index=False)
        row2025.to_excel(writer, sheet_name="Indicateurs 2025", index=False)

    print(summary.to_string(index=False))
    print("\nComparaison :")
    print(forecasts.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
