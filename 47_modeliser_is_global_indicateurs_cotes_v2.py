"""Prévoit l'IS global à partir d'indicateurs avancés des sociétés cotées (version 2).

Version corrigée après audit de 47_modeliser_is_global_indicateurs_cotes_v1.py,
qui comparait ~17 spécifications (3 familles x 2 modèles, puis des variantes
dans les scripts 48-49) directement sur les mêmes 10 années de test et
retenait celle qui gagnait sur cet échantillon -- un cas classique de
sur-ajustement de sélection (data snooping). Le résultat affiché (gain de
43 %, "significatif") ne survivait pas à un examen indépendant : il
s'effondrait dès qu'on retirait les deux années de choc du test, et la
composition du panel coté variait avec le calendrier de collecte du stage.

Ce script corrige les deux problèmes :

1. UNE SEULE spécification est évaluée, choisie AVANT de regarder le moindre
   résultat, pour des raisons économiques et non par comparaison :
   - la croissance passée de l'IS national (autocorrélation / inertie) ;
   - la croissance médiane du résultat avant impôt des sociétés cotées du
     panel fixe (proxy de la base taxable réelle) ;
   - la croissance médiane du chiffre d'affaires du même panel (activité
     économique réelle).
   La croissance de l'IS des sociétés cotées elles-mêmes est délibérément
   exclue : une partie de l'IS nationale est mécaniquement la somme de ce que
   paient ces mêmes sociétés, donc "l'IS des cotées prédit l'IS national"
   serait en partie circulaire plutôt qu'un vrai signal avancé.
2. Avec seulement 9 observations annuelles (base_modelisation_is_global_v2),
   aucun découpage apprentissage/validation/test n'a de sens. La validation
   utilise donc une validation croisée leave-one-out (LOOCV) : chaque année
   est prédite une fois, à partir des 8 autres uniquement. Aucune comparaison
   de modèles n'a lieu sur ces prédictions -- elles servent uniquement à
   évaluer, une fois, la spécification déjà choisie.

Le résultat doit être lu comme exploratoire : 9 observations ne permettent de
"confirmer" aucune capacité prédictive au sens statistique usuel.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler


DATA = Path("data/output/base_modelisation_is_global_v2.csv")
OUTPUT = Path("data/output/resultats_is_global_indicateurs_cotes_v2.xlsx")

# Spécification unique, fixée avant tout résultat (voir docstring).
FEATURES = [
    "croissance_is_global_t_pct",
    "croissance_somme_resultat_avant_impot_pct",
    "croissance_somme_chiffre_affaires_pct",
]
RIDGE_ALPHA = 1.0  # valeur par défaut raisonnable, non ajustée sur les données.


def loocv_predictions(data: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Prédit chaque année à partir des 8 autres uniquement (leave-one-out)."""
    rows = []
    for holdout_idx in data.index:
        train = data.drop(index=holdout_idx)
        test = data.loc[[holdout_idx]]

        # Bornes de clip de la correction déterminées sur l'apprentissage seul.
        lo, hi = np.quantile(train["delta_cible_mad"], [0.05, 0.95])

        model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
        model.fit(train[features], train["delta_cible_mad"] / 1e9)
        correction = model.predict(test[features])[0] * 1e9
        correction = float(np.clip(correction, lo, hi))

        predicted = max(0.0, test["is_global_t_mad"].iloc[0] + correction)
        naive = test["is_global_t_mad"].iloc[0]
        observed = test["is_global_annuel_mad"].iloc[0]

        rows.append(
            {
                "annee_cible": int(test["annee_cible"].iloc[0]),
                "observe_mad": observed,
                "predit_modele_mad": predicted,
                "predit_naif_mad": naive,
                "erreur_modele_mad": abs(observed - predicted),
                "erreur_naif_mad": abs(observed - naive),
            }
        )
    return pd.DataFrame(rows).sort_values("annee_cible")


def main() -> None:
    data = pd.read_csv(DATA, encoding="utf-8-sig")
    usable = data.dropna(subset=FEATURES + ["delta_cible_mad", "is_global_t_mad"]).copy()

    predictions = loocv_predictions(usable, FEATURES)
    predictions["gain_annuel_mad"] = predictions["erreur_naif_mad"] - predictions["erreur_modele_mad"]

    mae_modele = predictions["erreur_modele_mad"].mean()
    mae_naif = predictions["erreur_naif_mad"].mean()
    gain_pct = 100 * (mae_naif - mae_modele) / mae_naif

    # Deux tests appariés, pour ne pas se fier à un seul test sur si peu de
    # points : test des signes (ne suppose que l'indépendance des signes,
    # pas des magnitudes) et Wilcoxon (plus puissant mais plus fragile aux
    # dépendances temporelles entre années -- reporté à titre indicatif).
    n_gagnantes = int((predictions["gain_annuel_mad"] > 0).sum())
    n_perdantes = int((predictions["gain_annuel_mad"] < 0).sum())
    sign_test = stats.binomtest(n_gagnantes, n_gagnantes + n_perdantes, p=0.5)
    try:
        wilcoxon_stat, wilcoxon_p = stats.wilcoxon(
            predictions["erreur_modele_mad"], predictions["erreur_naif_mad"]
        )
    except ValueError:
        wilcoxon_stat, wilcoxon_p = np.nan, np.nan

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Observations (LOOCV, une prévision par année)",
                "MAE naïf (MMDH)",
                "MAE modèle (MMDH)",
                "Gain vs naïf (%)",
                "Années où le modèle bat le naïf",
                "Test des signes, p-value",
                "Wilcoxon, p-value (indicatif -- dépendance temporelle non garantie)",
                "Mise en garde",
            ],
            "valeur": [
                len(predictions),
                round(mae_naif / 1e9, 3),
                round(mae_modele / 1e9, 3),
                round(gain_pct, 2),
                f"{n_gagnantes} / {len(predictions)}",
                round(sign_test.pvalue, 4),
                round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else "n/a",
                "9 observations ne permettent pas de conclure formellement à une "
                "capacité prédictive ; résultat exploratoire, une seule spécification "
                "testée, choisie avant tout résultat.",
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        predictions.to_excel(writer, sheet_name="Predictions LOOCV", index=False)
        pd.DataFrame({"variable_retenue": FEATURES}).to_excel(
            writer, sheet_name="Specification pre-enregistree", index=False
        )

    print(summary.to_string(index=False))
    print("\nPrédictions LOOCV :")
    print(predictions.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
