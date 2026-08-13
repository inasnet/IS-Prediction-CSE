"""Transfer Learning sectoriel sur le secteur Mines -- choisi pour sa VOLATILITÉ, pas sa difficulté.

Contrairement au choix du secteur Distributeurs (74-76, choisi parce que
"difficile" dans une analyse antérieure), ce script applique un critère
suggéré par la littérature (étude du Trésor de l'État de Victoria, Australie) :
le ML n'apporte un gain que pour les impôts/segments volatils et sensibles
aux cycles économiques -- jamais pour les segments stables portés par leur
propre inertie. Les Mines marocaines (Managem, SMI, Minière Touissit,
Sonasid) sont exposées aux cours mondiaux des métaux, avec des variations
d'IS d'une année sur l'autre parmi les plus fortes du panel (ex. SMI
2024->2025 : 77M -> 191M MAD). C'est un test du même signal de transfert que
74-76 (panel large, non ré-entraîné), sur un secteur choisi a priori pour sa
volatilité économique plutôt que sa difficulté ou sa taille.

Même protocole que 75 (Ridge growth, alpha=30, LOOCV ligne par ligne,
comparaison structurel seul vs structurel + signal transfert).
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
SIGNAL = Path("data/output/signal_transfert_entreprise_v1.xlsx")
OUTPUT = Path("data/output/resultats_secteur_mines_transfert_v1.xlsx")

SECTEUR_CIBLE = "Mines"
BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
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
    sign_p = stats.binomtest(n_gagnantes, n_gagnantes + n_perdantes, p=0.5).pvalue if (n_gagnantes + n_perdantes) else np.nan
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
        "sign_test_p": round(sign_p, 4) if not np.isnan(sign_p) else None,
        "wilcoxon_p": round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else None,
    }
    return predictions, resume


def bootstrap_ci(diff: np.ndarray, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def main() -> None:
    panel = pd.read_csv(PANEL)
    cible = panel.loc[panel["secteur"].eq(SECTEUR_CIBLE)].copy()

    signal = pd.read_excel(SIGNAL, sheet_name="Signal transfert")
    fusion = cible.merge(signal[["annee_cible", "signal_transfert_pct"]], on="annee_cible", how="left")
    usable = fusion.dropna(subset=["signal_transfert_pct", "is_cible_t_plus_1", "is_mad"]).reset_index(drop=True)

    x_structurel = make_features_structurelles(usable)
    x_avec_signal = x_structurel.copy()
    x_avec_signal["signal_transfert_pct"] = usable["signal_transfert_pct"]

    pred_struct, resume_struct = evaluer("Structurel seul", usable, x_structurel)
    pred_signal, resume_signal = evaluer("Structurel + signal transfert (panel large)", usable, x_avec_signal)

    diff = (pred_struct["erreur_mad"].to_numpy() - pred_signal["erreur_mad"].to_numpy())
    mean_diff, ci_low, ci_high = bootstrap_ci(diff)

    diff_naif = (pred_signal["erreur_naif_mad"] - pred_signal["erreur_mad"]).to_numpy()
    mean_naif, ci_low_naif, ci_high_naif = bootstrap_ci(diff_naif)

    comparaison = pd.DataFrame([resume_struct, resume_signal])
    robustesse = pd.DataFrame(
        {
            "test": ["Avec signal vs naïf", "Structurel seul vs avec signal (contribution marginale)"],
            "difference_moyenne_MAD": [mean_naif, mean_diff],
            "IC95_bas_MAD": [ci_low_naif, ci_low],
            "IC95_haut_MAD": [ci_high_naif, ci_high],
            "IC95_exclut_zero": [bool(ci_low_naif > 0 or ci_high_naif < 0), bool(ci_low > 0 or ci_high < 0)],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        robustesse.to_excel(writer, sheet_name="Robustesse bootstrap", index=False)
        pred_struct.to_excel(writer, sheet_name="Predictions structurel", index=False)
        pred_signal.to_excel(writer, sheet_name="Predictions avec signal", index=False)

    print(comparaison.to_string(index=False))
    print("\n", robustesse.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
