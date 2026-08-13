"""Teste si la croissance récente (t vs t-1) des variables firme améliore la prévision de l'IS.

Spécification unique, fixée avant tout résultat, cohérente avec le reste du
projet (27/75/80) :
- Cible : croissance log de l'IS firme (is_cible_t_plus_1 vs is_mad).
- Variables : les 4 variables structurelles de base (log) + 3 ratios
  (comme d'habitude), PLUS les 4 variables de croissance t vs t-1 (86).
- Modèle : Ridge(alpha=30), LOOCV ligne par ligne.
- Comparaison sur le MÊME échantillon (celui où les 4 croissances sont
  disponibles) : naïf, structurel seul (sans lags), structurel + lags --
  pour isoler la contribution marginale des lags, pas choisir après coup.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

DATA = Path("data/output/base_structurelle_avec_lags_v1.csv")
OUTPUT = Path("data/output/resultats_avec_lags_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
CROISSANCE = [f"croissance_{c}_pct" for c in BASE]
RIDGE_ALPHA = 30


def make_features_structurelles(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    return x


def loocv(df: pd.DataFrame, x: pd.DataFrame, y_growth: pd.Series) -> pd.DataFrame:
    rows = []
    for idx in df.index:
        train_idx = df.index.difference([idx])
        lo, hi = np.quantile(y_growth.loc[train_idx], [0.01, 0.99])

        model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
        model.fit(x.loc[train_idx], y_growth.loc[train_idx])
        correction = float(np.clip(model.predict(x.loc[[idx]])[0], lo, hi))

        current = df.at[idx, "is_mad"]
        predicted = max(0.0, np.expm1(np.log1p(current) + correction))
        observed = df.at[idx, "is_cible_t_plus_1"]

        rows.append(
            {
                "societe": df.at[idx, "societe"],
                "annee_cible": int(df.at[idx, "annee_cible"]),
                "observe_mad": observed,
                "predit_mad": predicted,
                "predit_naif_mad": current,
                "erreur_mad": abs(observed - predicted),
                "erreur_naif_mad": abs(observed - current),
            }
        )
    return pd.DataFrame(rows).sort_values("annee_cible")


def evaluer(label: str, df: pd.DataFrame, x: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    y_growth = np.log1p(df["is_cible_t_plus_1"]) - np.log1p(df["is_mad"])
    predictions = loocv(df, x, y_growth)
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

    resume = {
        "specification": label,
        "observations": len(predictions),
        "MAE_naif_MAD": round(mae_naif, 0),
        "MAE_modele_MAD": round(mae_modele, 0),
        "gain_vs_naif_pct": round(gain_pct, 2),
        "gagnantes": f"{n_gagnantes}/{len(predictions)}",
        "sign_test_p": round(sign_p, 4),
        "wilcoxon_p": round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else None,
    }
    return predictions, resume


def main() -> None:
    data = pd.read_csv(DATA, encoding="utf-8-sig")
    usable = data.dropna(subset=CROISSANCE + ["is_cible_t_plus_1", "is_mad"]).reset_index(drop=True)

    x_structurel = make_features_structurelles(usable)
    x_avec_lags = x_structurel.copy()
    for c in CROISSANCE:
        x_avec_lags[c] = usable[c]

    pred_struct, resume_struct = evaluer("Structurel seul (sans lags)", usable, x_structurel)
    pred_lags, resume_lags = evaluer("Structurel + croissance t vs t-1", usable, x_avec_lags)

    comparaison = pd.DataFrame([resume_struct, resume_lags])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        pred_struct.to_excel(writer, sheet_name="Predictions structurel", index=False)
        pred_lags.to_excel(writer, sheet_name="Predictions avec lags", index=False)

    print(comparaison.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
