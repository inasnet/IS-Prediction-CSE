"""Prédit la DIRECTION (hausse/baisse) de l'IS plutôt que son ampleur.

Idée testée : même si l'ampleur du changement d'IS est imprévisible (résultat
constant de tout ce qui précède), la direction seule pourrait l'être un peu
moins -- une tendance économique générale (croissance ou déclin de
l'activité) peut transparaître même quand le montant exact ne l'est pas.

Niveau principal : firme (262 lignes, panel structurel complet -- échantillon
assez grand pour une évaluation fiable, contrairement au niveau national).
Niveau secondaire : national (8 observations seulement, LOOCV réalisée par
souci de complétude mais quasiment sans puissance statistique -- à traiter
comme purement indicatif).

Spécification fixée avant tout résultat :
- Cible : IS(t+1) > IS(t) (1 = hausse, 0 = baisse ou stagnation).
- Variables : identiques au modèle structurel de régression (27/75/80/87) --
  4 variables de base en log + 3 ratios.
- Modèle : LogisticRegression, régularisation L2 choisie par validation
  croisée imbriquée (grille C = [0.01, 0.1, 1, 10, 100], choix uniquement
  sur les données d'entraînement de chaque pli -- même discipline que 88).
- Naïf de comparaison : classe majoritaire (toujours prédire "hausse", qui
  est la classe la plus fréquente historiquement).
- Validation : LOOCV ligne par ligne.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
NATIONAL = Path("data/output/base_modelisation_is_global_v2.csv")
OUTPUT = Path("data/output/resultats_prediction_direction_is_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
GRILLE_C = [0.01, 0.1, 1, 10, 100]
N_PLIS_INTERNES = 5
GRAINE = 42


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    return x


def choisir_c(x_train: np.ndarray, y_train: np.ndarray) -> float:
    if len(np.unique(y_train)) < 2 or min(np.bincount(y_train)) < N_PLIS_INTERNES:
        return 1.0  # repli neutre si le pli d'entraînement est dégénéré
    skf = StratifiedKFold(n_splits=N_PLIS_INTERNES, shuffle=True, random_state=GRAINE)
    scores = {c: [] for c in GRILLE_C}
    for tr_idx, va_idx in skf.split(x_train, y_train):
        for c in GRILLE_C:
            model = make_pipeline(RobustScaler(), LogisticRegression(C=c, max_iter=2000))
            model.fit(x_train[tr_idx], y_train[tr_idx])
            scores[c].append(model.score(x_train[va_idx], y_train[va_idx]))
    moyennes = {c: np.mean(v) for c, v in scores.items()}
    return max(moyennes, key=moyennes.get)


def loocv_classification(x: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    x_arr, y_arr = x.to_numpy(), y.to_numpy()
    rows = []
    for i in range(len(x_arr)):
        mask = np.ones(len(x_arr), dtype=bool)
        mask[i] = False
        c_choisi = choisir_c(x_arr[mask], y_arr[mask])

        model = make_pipeline(RobustScaler(), LogisticRegression(C=c_choisi, max_iter=2000))
        model.fit(x_arr[mask], y_arr[mask])
        pred = int(model.predict(x_arr[[i]])[0])

        rows.append({"index": i, "c_choisi": c_choisi, "observe": int(y_arr[i]), "predit": pred, "correct": pred == y_arr[i]})
    return pd.DataFrame(rows)


def main() -> None:
    # --- Niveau firme (principal) ---
    panel = pd.read_csv(PANEL)
    usable = panel.dropna(subset=["is_cible_t_plus_1", "is_mad"] + BASE).reset_index(drop=True)
    x_firme = make_features(usable)
    y_firme = (usable["is_cible_t_plus_1"] > usable["is_mad"]).astype(int)

    resultats_firme = loocv_classification(x_firme, y_firme)
    accuracy_firme = resultats_firme["correct"].mean()
    naif_firme = max(y_firme.mean(), 1 - y_firme.mean())

    # --- Niveau national (secondaire, indicatif) ---
    national = pd.read_csv(NATIONAL, encoding="utf-8-sig")
    national_usable = national.dropna(
        subset=["croissance_is_global_t_pct", "croissance_somme_resultat_avant_impot_pct",
                "croissance_somme_chiffre_affaires_pct", "delta_cible_mad"]
    ).reset_index(drop=True)
    x_national = national_usable[
        ["croissance_is_global_t_pct", "croissance_somme_resultat_avant_impot_pct", "croissance_somme_chiffre_affaires_pct"]
    ]
    y_national = (national_usable["delta_cible_mad"] > 0).astype(int)
    resultats_national = loocv_classification(x_national, y_national)
    accuracy_national = resultats_national["correct"].mean()
    naif_national = max(y_national.mean(), 1 - y_national.mean())

    resume = pd.DataFrame(
        {
            "niveau": ["Firme (principal)", "National (indicatif, n petit)"],
            "observations": [len(resultats_firme), len(resultats_national)],
            "accuracy_naif_classe_majoritaire": [round(naif_firme, 3), round(naif_national, 3)],
            "accuracy_modele": [round(accuracy_firme, 3), round(accuracy_national, 3)],
            "gain_points_pct": [
                round(100 * (accuracy_firme - naif_firme), 1),
                round(100 * (accuracy_national - naif_national), 1),
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        resultats_firme.to_excel(writer, sheet_name="Predictions firme", index=False)
        resultats_national.to_excel(writer, sheet_name="Predictions national", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
