"""Ajoute un indicateur de réforme du taux d'IS au modèle national corrigé (47_v2).

Motivé par la revue de littérature (toolkit FMI) : les changements de
politique fiscale doivent être intégrés explicitement, pas laissés à un
modèle qui ne peut pas les deviner depuis des ratios financiers d'entreprise
(le taux légal n'apparaît dans aucune variable comptable).

Limite assumée : le taux d'IS marocain dépend du secteur (banques/assurances
à part) et du palier de bénéfice, pas d'un taux national unique -- reconstruire
un taux effectif par entreprise-année serait un chantier à part entière. Ce
script teste une version volontairement simplifiée et pré-enregistrée : un
indicateur binaire "année de réforme", marquant les années où un changement
légal du barème est entré en vigueur, d'après la documentation publique :
- 2008 : taux standard 35% -> 30% (mentionné explicitement dans le bulletin
  TGR de juin 2009 : "réduction du taux de l'IS de 35 à 30%").
- 2023-2026 : transition graduelle vers les taux unifiés (20% / 35% / 40%),
  loi de finances 2023 (loi n°50-22).
Ces années sont fixées AVANT tout résultat, à partir de la seule
documentation publique -- pas choisies pour améliorer le score.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

DATA = Path("data/output/base_modelisation_is_global_v2.csv")
OUTPUT = Path("data/output/resultats_is_global_avec_regime_fiscal_v1.xlsx")

FEATURES_BASE = [
    "croissance_is_global_t_pct",
    "croissance_somme_resultat_avant_impot_pct",
    "croissance_somme_chiffre_affaires_pct",
]
FEATURES_AVEC_REGIME = FEATURES_BASE + ["reforme_taux_is"]
RIDGE_ALPHA = 1.0

ANNEES_REFORME = {2008, 2023, 2024, 2025, 2026}


def loocv_predictions(data: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    rows = []
    for holdout_idx in data.index:
        train = data.drop(index=holdout_idx)
        test = data.loc[[holdout_idx]]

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
                "predit_mad": predicted,
                "predit_naif_mad": naive,
                "erreur_mad": abs(observed - predicted),
                "erreur_naif_mad": abs(observed - naive),
            }
        )
    return pd.DataFrame(rows).sort_values("annee_cible")


def evaluer(label: str, data: pd.DataFrame, features: list[str]) -> tuple[pd.DataFrame, dict]:
    predictions = loocv_predictions(data, features)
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
        "MAE_naif_MMDH": round(mae_naif / 1e9, 3),
        "MAE_modele_MMDH": round(mae_modele / 1e9, 3),
        "gain_vs_naif_pct": round(gain_pct, 2),
        "gagnantes": f"{n_gagnantes}/{len(predictions)}",
        "sign_test_p": round(sign_p, 4),
        "wilcoxon_p": round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else None,
    }
    return predictions, resume


def main() -> None:
    data = pd.read_csv(DATA, encoding="utf-8-sig")
    data["reforme_taux_is"] = data["annee_cible"].isin(ANNEES_REFORME).astype(int)

    usable = data.dropna(subset=FEATURES_AVEC_REGIME + ["delta_cible_mad", "is_global_t_mad"]).copy()

    pred_base, resume_base = evaluer("Sans régime fiscal (47_v2, référence)", usable, FEATURES_BASE)
    pred_regime, resume_regime = evaluer("Avec indicateur de réforme du taux", usable, FEATURES_AVEC_REGIME)

    comparaison = pd.DataFrame([resume_base, resume_regime])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        comparaison.to_excel(writer, sheet_name="Comparaison", index=False)
        pred_base.to_excel(writer, sheet_name="Predictions sans regime", index=False)
        pred_regime.to_excel(writer, sheet_name="Predictions avec regime", index=False)
        pd.DataFrame({"annee_cible": sorted(usable["annee_cible"]), "reforme_taux_is": usable.sort_values("annee_cible")["reforme_taux_is"].to_numpy()}).to_excel(
            writer, sheet_name="Annees de reforme", index=False
        )

    print(comparaison.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
