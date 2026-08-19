"""Transfer Learning par a priori (fine-tuning), au lieu du transfert par feature (64-76, 92).

Différence avec le transfert par feature déjà testé : là où 64-76/92
ajoutaient la prédiction d'un modèle source comme UNE variable parmi
d'autres (le modèle cible restant régularisé vers zéro, "aucune variable ne
compte" par défaut), ce script réutilise les COEFFICIENTS du modèle source
comme point de départ du modèle cible -- la régularisation Ridge ne pousse
plus les coefficients vers zéro, mais vers ceux du panel large. C'est la
transposition directe du fine-tuning (réutiliser des poids pré-entraînés) à
une régression Ridge à petit échantillon.

Mécanique : Ridge(β) minimise ||y - Xβ||² + α||β - β_source||², résolu en
recentrant la cible (y' = y - X·β_source) et en appliquant un Ridge standard
sur le résidu -- β_final = β_source + δ̂, où δ̂ est appris sur les données du
secteur cible uniquement.

Discipline anti-fuite : le modèle source est entraîné sur le panel large
SANS les sociétés du secteur cible (exclues entièrement, pas seulement
minoritaires comme pour le signal de transfert 64-68) -- aucune ligne du
secteur testé ne contribue, même indirectement, à son propre a priori. Le
RobustScaler est ajusté une seule fois sur le panel source et réutilisé tel
quel sur la cible, pour que l'espace des coefficients reste cohérent.

Secteurs testés : Distributeurs et Mines (les deux déjà comparés en 75/92),
même spécification (Ridge alpha=30, LOOCV, cible = croissance log de l'IS).
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.preprocessing import RobustScaler

PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUTPUT = Path("data/output/resultats_transfert_a_priori_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
FINANCIAL_SECTORS = ["Banques", "Sociétés de financement"]
SECTEURS_CIBLES = ["Distributeurs", "Mines"]
RIDGE_ALPHA = 30


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    return x


def entrainer_source(panel: pd.DataFrame, secteur_exclu: str) -> tuple[RobustScaler, Ridge]:
    source = panel.loc[
        panel["secteur"].ne(secteur_exclu) & ~panel["secteur"].isin(FINANCIAL_SECTORS)
    ].dropna(subset=["is_cible_t_plus_1", "is_mad"] + BASE)

    x_source = make_features(source)
    y_source = np.log1p(source["is_cible_t_plus_1"]) - np.log1p(source["is_mad"])

    scaler = RobustScaler().fit(x_source)
    modele_source = Ridge(alpha=RIDGE_ALPHA)
    modele_source.fit(scaler.transform(x_source), y_source)
    return scaler, modele_source


def loocv_avec_a_priori(cible: pd.DataFrame, scaler: RobustScaler, modele_source: Ridge) -> pd.DataFrame:
    x_cible = make_features(cible)
    y_cible = np.log1p(cible["is_cible_t_plus_1"]) - np.log1p(cible["is_mad"])
    x_scaled = scaler.transform(x_cible)

    beta0_source, beta_source = modele_source.intercept_, modele_source.coef_

    rows = []
    for i in range(len(cible)):
        mask = np.ones(len(cible), dtype=bool)
        mask[i] = False

        # --- Sans a priori (référence : régularisation vers zéro) ---
        modele_sans_a_priori = Ridge(alpha=RIDGE_ALPHA)
        modele_sans_a_priori.fit(x_scaled[mask], y_cible.to_numpy()[mask])
        pred_sans_a_priori = modele_sans_a_priori.predict(x_scaled[[i]])[0]

        # --- Avec a priori (fine-tuning : régularisation vers le modèle source) ---
        residu_train = y_cible.to_numpy()[mask] - (beta0_source + x_scaled[mask] @ beta_source)
        modele_delta = Ridge(alpha=RIDGE_ALPHA)
        modele_delta.fit(x_scaled[mask], residu_train)
        pred_avec_a_priori = (
            beta0_source + x_scaled[[i]] @ beta_source
            + modele_delta.intercept_ + x_scaled[[i]] @ modele_delta.coef_
        )[0]

        current = cible["is_mad"].iloc[i]
        observed = cible["is_cible_t_plus_1"].iloc[i]

        rows.append(
            {
                "societe": cible["societe"].iloc[i], "annee_cible": int(cible["annee_cible"].iloc[i]),
                "observe_mad": observed,
                "predit_naif_mad": current,
                "predit_sans_a_priori_mad": max(0.0, np.expm1(np.log1p(current) + pred_sans_a_priori)),
                "predit_avec_a_priori_mad": max(0.0, np.expm1(np.log1p(current) + pred_avec_a_priori)),
            }
        )
    resultats = pd.DataFrame(rows)
    resultats["erreur_naif_mad"] = (resultats["observe_mad"] - resultats["predit_naif_mad"]).abs()
    resultats["erreur_sans_a_priori_mad"] = (resultats["observe_mad"] - resultats["predit_sans_a_priori_mad"]).abs()
    resultats["erreur_avec_a_priori_mad"] = (resultats["observe_mad"] - resultats["predit_avec_a_priori_mad"]).abs()
    return resultats.sort_values("annee_cible")


def bootstrap_ci(diff: np.ndarray, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def resumer(resultats: pd.DataFrame, secteur: str) -> dict:
    mae_naif = resultats["erreur_naif_mad"].mean()
    mae_sans = resultats["erreur_sans_a_priori_mad"].mean()
    mae_avec = resultats["erreur_avec_a_priori_mad"].mean()

    diff = resultats["erreur_naif_mad"].to_numpy() - resultats["erreur_avec_a_priori_mad"].to_numpy()
    mean_diff, ci_low, ci_high = bootstrap_ci(diff)

    return {
        "secteur": secteur, "observations": len(resultats),
        "MAE_naif": round(mae_naif, 0),
        "MAE_sans_a_priori": round(mae_sans, 0),
        "MAE_avec_a_priori_fine_tuning": round(mae_avec, 0),
        "gain_sans_a_priori_vs_naif_pct": round(100 * (mae_naif - mae_sans) / mae_naif, 1),
        "gain_avec_a_priori_vs_naif_pct": round(100 * (mae_naif - mae_avec) / mae_naif, 1),
        "IC95_avec_a_priori_vs_naif": f"[{ci_low:.0f} ; {ci_high:.0f}]",
        "IC95_exclut_zero": bool(ci_low > 0 or ci_high < 0),
    }


def main() -> None:
    panel = pd.read_csv(PANEL)

    resumes = []
    toutes_predictions = {}
    for secteur in SECTEURS_CIBLES:
        cible = panel.loc[panel["secteur"].eq(secteur)].dropna(subset=["is_cible_t_plus_1", "is_mad"] + BASE).reset_index(drop=True)
        scaler, modele_source = entrainer_source(panel, secteur_exclu=secteur)
        resultats = loocv_avec_a_priori(cible, scaler, modele_source)
        resumes.append(resumer(resultats, secteur))
        toutes_predictions[secteur] = resultats

    resume = pd.DataFrame(resumes)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Comparaison", index=False)
        for secteur, resultats in toutes_predictions.items():
            resultats.to_excel(writer, sheet_name=f"Predictions {secteur}"[:31], index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
