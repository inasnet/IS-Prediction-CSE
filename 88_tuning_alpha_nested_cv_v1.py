"""Règle alpha (Ridge) par validation croisée imbriquée, sur le modèle structurel de référence.

Répond à une suggestion de l'encadrant (chercher les bons hyperparamètres) en
évitant le biais qui a produit le résultat retiré du projet (43%, choisi en
comparant des spécifications directement sur l'échantillon de test).

Protocole : LOOCV externe (262 lignes, panel structurel complet, sans lags ni
texte pour tester le cas le plus général et le plus riche en données) ; à
CHAQUE itération externe, alpha est choisi par une validation croisée à 5
plis, exécutée uniquement sur les 261 lignes d'entraînement -- la ligne
testée n'intervient jamais dans le choix d'alpha. La grille de valeurs
testées est fixée avant tout résultat.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

DATA = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUTPUT = Path("data/output/resultats_tuning_alpha_nested_cv_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
GRILLE_ALPHA = [0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000]  # fixée avant tout résultat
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


def choisir_alpha(x_train: pd.DataFrame, y_train: np.ndarray) -> float:
    """CV interne à 5 plis sur les données d'entraînement uniquement."""
    kf = KFold(n_splits=N_PLIS_INTERNES, shuffle=True, random_state=GRAINE)
    erreurs = {a: [] for a in GRILLE_ALPHA}
    x_arr = x_train.to_numpy()
    for tr_idx, va_idx in kf.split(x_arr):
        for a in GRILLE_ALPHA:
            model = make_pipeline(RobustScaler(), Ridge(alpha=a))
            model.fit(x_arr[tr_idx], y_train[tr_idx])
            pred = model.predict(x_arr[va_idx])
            erreurs[a].append(np.mean(np.abs(pred - y_train[va_idx])))
    moyennes = {a: np.mean(v) for a, v in erreurs.items()}
    return min(moyennes, key=moyennes.get)


def loocv_nested(df: pd.DataFrame, x: pd.DataFrame, y_growth: pd.Series) -> pd.DataFrame:
    rows = []
    for idx in df.index:
        train_idx = df.index.difference([idx])
        x_train, y_train = x.loc[train_idx], y_growth.loc[train_idx].to_numpy()

        alpha_choisi = choisir_alpha(x_train, y_train)

        lo, hi = np.quantile(y_train, [0.01, 0.99])
        model = make_pipeline(RobustScaler(), Ridge(alpha=alpha_choisi))
        model.fit(x_train, y_train)
        correction = float(np.clip(model.predict(x.loc[[idx]])[0], lo, hi))

        current = df.at[idx, "is_mad"]
        predicted = max(0.0, np.expm1(np.log1p(current) + correction))
        observed = df.at[idx, "is_cible_t_plus_1"]

        rows.append(
            {
                "societe": df.at[idx, "societe"],
                "annee_cible": int(df.at[idx, "annee_cible"]),
                "alpha_choisi": alpha_choisi,
                "observe_mad": observed,
                "predit_mad": predicted,
                "predit_naif_mad": current,
                "erreur_mad": abs(observed - predicted),
                "erreur_naif_mad": abs(observed - current),
            }
        )
    return pd.DataFrame(rows).sort_values("annee_cible")


def bootstrap_ci(diff: np.ndarray, reps: int = 5000) -> tuple[float, float, float]:
    rng = np.random.default_rng(GRAINE)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def main() -> None:
    data = pd.read_csv(DATA, encoding="utf-8-sig")
    usable = data.dropna(subset=["is_cible_t_plus_1", "is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]).reset_index(drop=True)

    x = make_features(usable)
    y_growth = np.log1p(usable["is_cible_t_plus_1"]) - np.log1p(usable["is_mad"])

    predictions = loocv_nested(usable, x, y_growth)
    predictions["gain_mad"] = predictions["erreur_naif_mad"] - predictions["erreur_mad"]

    mae_modele = predictions["erreur_mad"].mean()
    mae_naif = predictions["erreur_naif_mad"].mean()
    gain_pct = 100 * (mae_naif - mae_modele) / mae_naif

    n_gagnantes = int((predictions["gain_mad"] > 0).sum())
    n_perdantes = int((predictions["gain_mad"] < 0).sum())
    sign_p = stats.binomtest(n_gagnantes, n_gagnantes + n_perdantes, p=0.5).pvalue
    try:
        _, wilcoxon_p = stats.wilcoxon(predictions["erreur_mad"], predictions["erreur_naif_mad"])
    except ValueError:
        wilcoxon_p = np.nan

    mean_diff, ci_low, ci_high = bootstrap_ci(predictions["gain_mad"].to_numpy())

    resume = pd.DataFrame(
        {
            "indicateur": [
                "Observations (LOOCV externe)", "Grille alpha testée", "Plis internes (choix d'alpha)",
                "Alphas choisis (distribution)",
                "MAE naïf (MAD)", "MAE modèle (MAD)", "Gain vs naïf (%)",
                "Lignes où le modèle bat le naïf", "Test des signes p-value", "Wilcoxon p-value",
                "IC95 bootstrap (naïf - modèle)", "IC95 exclut zéro",
            ],
            "valeur": [
                len(predictions), str(GRILLE_ALPHA), N_PLIS_INTERNES,
                predictions["alpha_choisi"].value_counts().to_dict(),
                round(mae_naif, 0), round(mae_modele, 0), round(gain_pct, 2),
                f"{n_gagnantes}/{len(predictions)}", round(sign_p, 4),
                round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else None,
                f"[{ci_low:.0f} ; {ci_high:.0f}]", bool(ci_low > 0 or ci_high < 0),
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Resume", index=False)
        predictions.to_excel(writer, sheet_name="Predictions", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
