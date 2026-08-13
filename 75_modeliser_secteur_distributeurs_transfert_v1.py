"""Teste si le signal de transfert (panel large) aide à prévoir l'IS du secteur Distributeurs.

Spécification UNIQUE choisie avant tout résultat :
- Cible : croissance log de l'IS firme (is_cible_t_plus_1 vs is_mad), transform
  "growth" -- cohérent avec l'hétérogénéité de taille du secteur (TOTAL MAROC,
  LABEL VIE >> STOKVIS, SRM), et avec la famille "Hybride_growth_*" déjà
  utilisée ailleurs dans le projet pour ce type de panel firme-année.
- Variables : les 4 variables structurelles de base (log), 3 ratios rapportés
  au chiffre d'affaires -- identiques à 27_validation_temporelle_glissante_v27,
  moins les dummies sectorielles (secteur unique ici, dummies dégénérées) --
  plus la variable testée : signal_transfert_pct (64, panel large, non
  ré-entraîné).
- Modèle : Ridge(alpha=30), même convention firme-année que le script 27
  (alpha non ré-ajusté sur ce secteur).
- Validation : LOOCV ligne par ligne (n=15) -- les années cible sont trop
  éparses (2009-2025, jusqu'à 6 sociétés seulement en 2025) pour un découpage
  par fenêtres temporelles comme 27 ; le LOOCV par ligne est la même logique
  que celle déjà utilisée pour la cible nationale à 9-20 observations (47_v2).
- Comparaison : naïf = is_mad courant, recalculé sur les MÊMES 15 lignes
  (pas les chiffres de 28_analyser_performance_par_segment_v27, qui reposent
  sur un régime d'entraînement différent -- pooled, fenêtres glissantes).
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

DATA = Path("data/output/base_secteur_distributeurs_avec_transfert_v1.csv")
OUTPUT = Path("data/output/resultats_secteur_distributeurs_transfert_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
FEATURES = [f"log_{c}" for c in BASE] + ["is_sur_ca", "cp_sur_ca", "immo_sur_ca", "signal_transfert_pct"]
RIDGE_ALPHA = 30  # convention firme-année du projet (script 27), non ré-ajustée ici.


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    x["signal_transfert_pct"] = df["signal_transfert_pct"]
    return x


def loocv_predictions(df: pd.DataFrame, x: pd.DataFrame, y_growth: pd.Series) -> pd.DataFrame:
    rows = []
    for idx in df.index:
        train_idx = df.index.difference([idx])
        lo, hi = np.quantile(y_growth.loc[train_idx], [0.01, 0.99])

        model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
        model.fit(x.loc[train_idx], y_growth.loc[train_idx])
        correction = float(np.clip(model.predict(x.loc[[idx]])[0], lo, hi))

        current = df.at[idx, "is_mad"]
        predicted = max(0.0, np.expm1(np.log1p(current) + correction))
        naive = current
        observed = df.at[idx, "is_cible_t_plus_1"]

        rows.append(
            {
                "societe": df.at[idx, "societe"],
                "annee_cible": int(df.at[idx, "annee_cible"]),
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
    usable = data.dropna(subset=["signal_transfert_pct", "is_cible_t_plus_1", "is_mad"]).reset_index(drop=True)

    x = make_features(usable)
    y_growth = np.log1p(usable["is_cible_t_plus_1"]) - np.log1p(usable["is_mad"])

    predictions = loocv_predictions(usable, x, y_growth)
    predictions["gain_mad"] = predictions["erreur_naif_mad"] - predictions["erreur_modele_mad"]

    mae_modele = predictions["erreur_modele_mad"].mean()
    mae_naif = predictions["erreur_naif_mad"].mean()
    gain_pct = 100 * (mae_naif - mae_modele) / mae_naif

    n_gagnantes = int((predictions["gain_mad"] > 0).sum())
    n_perdantes = int((predictions["gain_mad"] < 0).sum())
    sign_test = stats.binomtest(n_gagnantes, n_gagnantes + n_perdantes, p=0.5) if (n_gagnantes + n_perdantes) else None
    try:
        _, wilcoxon_p = stats.wilcoxon(predictions["erreur_modele_mad"], predictions["erreur_naif_mad"])
    except ValueError:
        wilcoxon_p = np.nan

    summary = pd.DataFrame(
        {
            "indicateur": [
                "Secteur cible", "Observations (LOOCV, une prévision par ligne)",
                "MAE naïf (MAD)", "MAE modèle (MAD)", "Gain vs naïf (%)",
                "Lignes où le modèle bat le naïf",
                "Test des signes, p-value",
                "Wilcoxon, p-value (indicatif)",
                "Mise en garde",
            ],
            "valeur": [
                "Distributeurs", len(predictions),
                round(mae_naif, 0), round(mae_modele, 0), round(gain_pct, 2),
                f"{n_gagnantes} / {len(predictions)}",
                round(sign_test.pvalue, 4) if sign_test else "n/a",
                round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else "n/a",
                "15 observations, secteur pré-choisi car le modèle pooled du projet n'y bat déjà pas le "
                "naïf ; une seule spécification testée, choisie avant tout résultat.",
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
