"""Teste si les nouvelles variables (EBITDA, impot differe, resultat avant impots)
ameliorent la prevision de l'IS au niveau firme, sur le secteur Agroalimentaire.

C'est le test central de la phase de collecte de nouvelles donnees aupres de
l'encadrante (cf. discussion -- secteur choisi pour sa puissance statistique,
regle d'arret pre-engagee : pas de nouveau secteur teste si celui-ci echoue).

Specification figee AVANT tout resultat (aucun choix fait apres inspection) :
- Cible : croissance log de la charge d'impot totale (t -> t+1), au sein de
  chaque societe, annees consecutives uniquement. Charge d'impot totale
  choisie plutot que impot actuel/differe separement car seule variable
  disponible pour les 8 societes (impot actuel/differe absents pour CRS et
  DRI chez Bloomberg).
- Modele BASE (replique la specification structurelle deja validee,
  scripts 25/47/92/95) : niveau courant de charge d'impot, chiffre
  d'affaires, capitaux propres, immobilisations corporelles (log signe +
  ratios sur CA).
- Modele ETENDU : BASE + EBITDA, resultat avant impots, impot differe (log
  signe + ratio EBITDA/CA). Echantillon restreint aux observations avec
  impot differe disponible (6/8 societes) -- BASE est recalcule sur ce MEME
  sous-echantillon pour une comparaison a donnees egales, en plus du calcul
  BASE sur l'echantillon complet a titre de reference.
- Ridge alpha=30 (fixe, repris tel quel des scripts precedents -- pas de
  tuning sur ces nouvelles donnees). LOOCV poolee sur toutes les societes.
- Bootstrap 5000 reps, seed=42, sur la difference d'erreur absolue vs le
  naif (persistance : charge d'impot inchangee).

Une seule execution, un seul resultat rapporte -- positif ou negatif.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import RobustScaler

PANEL = Path("data/output/panel_agroalimentaire_mines_bloomberg_v1.xlsx")
OUTPUT = Path("data/output/resultats_agroalimentaire_nouvelles_variables_v1.xlsx")

RIDGE_ALPHA = 30
BASE_COLS = ["charge_impot_totale", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
NOUVELLES_COLS = ["ebitda", "resultat_avant_impots", "impot_differe"]


def construire_paires(panel: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (societe, annee t) avec les variables en t et la cible (t+1)."""
    lignes = []
    for ticker, groupe in panel.groupby("ticker"):
        g = groupe.sort_values("annee").set_index("annee")
        for annee in g.index:
            if (annee + 1) not in g.index:
                continue
            ligne = {"ticker": ticker, "annee_t": annee}
            for col in BASE_COLS + NOUVELLES_COLS:
                ligne[col] = g.at[annee, col]
            ligne["charge_impot_t_plus_1"] = g.at[annee + 1, "charge_impot_totale"]
            lignes.append(ligne)
    return pd.DataFrame(lignes)


def signe_log(x: pd.Series) -> pd.Series:
    return np.sign(x) * np.log1p(np.abs(x))


def construire_features(df: pd.DataFrame, colonnes: list) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in colonnes:
        x[f"log_{col}"] = signe_log(df[col])
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["charge_impot_totale"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    if "ebitda" in colonnes:
        x["ebitda_sur_ca"] = df["ebitda"] / ca
    return x


def loocv(df: pd.DataFrame, colonnes_features: list) -> pd.DataFrame:
    x = construire_features(df, colonnes_features)
    y = np.log1p(df["charge_impot_t_plus_1"].clip(lower=0)) - np.log1p(df["charge_impot_totale"].clip(lower=0))
    y = y.to_numpy()

    rows = []
    for i in range(len(df)):
        mask = np.ones(len(df), dtype=bool)
        mask[i] = False
        scaler = RobustScaler().fit(x.iloc[mask.tolist()])
        modele = Ridge(alpha=RIDGE_ALPHA)
        modele.fit(scaler.transform(x.iloc[mask.tolist()]), y[mask])
        pred_log = modele.predict(scaler.transform(x.iloc[[i]]))[0]

        courant = df["charge_impot_totale"].iloc[i]
        observe = df["charge_impot_t_plus_1"].iloc[i]
        predit = max(0.0, np.expm1(np.log1p(max(courant, 0)) + pred_log))

        rows.append({
            "ticker": df["ticker"].iloc[i], "annee_t": int(df["annee_t"].iloc[i]),
            "observe": observe, "predit_naif": courant, "predit_modele": predit,
        })
    resultats = pd.DataFrame(rows)
    resultats["erreur_naif"] = (resultats["observe"] - resultats["predit_naif"]).abs()
    resultats["erreur_modele"] = (resultats["observe"] - resultats["predit_modele"]).abs()
    return resultats


def bootstrap_ci(diff: np.ndarray, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def resumer(resultats: pd.DataFrame, label: str) -> dict:
    mae_naif = resultats["erreur_naif"].mean()
    mae_modele = resultats["erreur_modele"].mean()
    diff = resultats["erreur_naif"].to_numpy() - resultats["erreur_modele"].to_numpy()
    mean_diff, ci_low, ci_high = bootstrap_ci(diff)
    return {
        "specification": label, "observations": len(resultats),
        "MAE_naif": round(mae_naif, 2), "MAE_modele": round(mae_modele, 2),
        "gain_vs_naif_pct": round(100 * (mae_naif - mae_modele) / mae_naif, 1),
        "IC95_gain_vs_naif": f"[{ci_low:.2f} ; {ci_high:.2f}]",
        "IC95_exclut_zero": bool(ci_low > 0 or ci_high < 0),
    }


def main() -> None:
    panel = pd.read_excel(PANEL, sheet_name="Panel")
    agro = panel.loc[panel["secteur"].eq("Agroalimentaire")].copy()
    paires = construire_paires(agro)

    base_complet = paires.dropna(subset=BASE_COLS + ["charge_impot_t_plus_1"]).reset_index(drop=True)
    etendu = paires.dropna(subset=BASE_COLS + NOUVELLES_COLS + ["charge_impot_t_plus_1"]).reset_index(drop=True)
    # BASE recalcule sur exactement les memes lignes que ETENDU, pour une comparaison a donnees egales.
    base_sous_echantillon = base_complet.merge(etendu[["ticker", "annee_t"]], on=["ticker", "annee_t"], how="inner")

    resumes = []
    resultats_detail = {}

    r_base_complet = loocv(base_complet, BASE_COLS)
    resumes.append(resumer(r_base_complet, "BASE (echantillon complet, 8 societes)"))
    resultats_detail["BASE complet"] = r_base_complet

    if len(base_sous_echantillon) >= 5:
        r_base_sous = loocv(base_sous_echantillon, BASE_COLS)
        resumes.append(resumer(r_base_sous, "BASE (sous-echantillon commun, 6 societes)"))
        resultats_detail["BASE sous-ech."] = r_base_sous

    if len(etendu) >= 5:
        r_etendu = loocv(etendu, BASE_COLS + NOUVELLES_COLS)
        resumes.append(resumer(r_etendu, "ETENDU = BASE + EBITDA/resultat/impot differe (6 societes)"))
        resultats_detail["ETENDU"] = r_etendu

    resume = pd.DataFrame(resumes)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Comparaison", index=False)
        for nom, det in resultats_detail.items():
            det.to_excel(writer, sheet_name=nom[:31], index=False)

    print(f"Paires (t, t+1) construites : {len(paires)} | BASE complet : {len(base_complet)} | ETENDU : {len(etendu)}")
    print(resume.to_string(index=False))
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
