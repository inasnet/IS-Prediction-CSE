"""Reprend le test 106_v1 (prix des matieres premieres) avec un bootstrap
groupe par entreprise, en plus du bootstrap individuel deja calcule.

Motivation (relecture methodologique) : le bootstrap individuel rééchantillonne
chaque observation (societe, annee) independamment, en supposant
l'independance entre lignes -- hypothese discutable puisque plusieurs annees
d'une meme societe partagent des effets propres a cette societe (non
independance intra-entreprise). Le bootstrap groupe rééchantillonne des
ENTREPRISES entieres (avec toutes leurs annees), une methode standard pour
les donnees de panel en presence de dependance intra-cluster.

Les predictions LOOCV elles-memes sont identiques a la version 1 (le
probleme souleve porte sur l'incertitude estimee, pas sur les predictions).
Seule la methode de calcul de l'intervalle change. Les deux intervalles
(individuel et groupe) sont rapportes cote a cote pour comparaison directe.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import RobustScaler

COMMODITY = Path("data/input/CMO-Historical-Data-Monthly.xlsx")
PANEL_AGRO = Path("data/output/panel_agroalimentaire_mines_bloomberg_v1.xlsx")
PANEL_NATIONAL = Path("data/output/panel_national_enrichi_v1.csv")
OUTPUT = Path("data/output/resultats_prix_matieres_premieres_v2_bootstrap_groupe.xlsx")

RIDGE_ALPHA = 30
BASE_COLS = ["chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]

AGRO_COMMODITIES = ["Sugar, world", "Wheat, US SRW", "Soybean oil"]
MINES_COMMODITIES = ["Copper", "Silver"]


def charger_prix_annuels() -> pd.DataFrame:
    brut = pd.read_excel(COMMODITY, sheet_name="Monthly Prices", header=[3, 4])
    brut.columns = [c[1] if isinstance(c, tuple) else c for c in brut.columns]
    brut = brut.rename(columns={brut.columns[0]: "periode"}).dropna(subset=["periode"])
    brut["annee"] = brut["periode"].astype(str).str.extract(r"(\d{4})").astype(int)
    colonnes = ["annee"] + AGRO_COMMODITIES + MINES_COMMODITIES
    for c in AGRO_COMMODITIES + MINES_COMMODITIES:
        brut[c] = pd.to_numeric(brut[c], errors="coerce")
    annuel = brut[colonnes].groupby("annee").mean().reset_index()

    annuel["indice_agro"] = annuel[AGRO_COMMODITIES].mean(axis=1)
    annuel["indice_mines"] = annuel[MINES_COMMODITIES].mean(axis=1)
    annuel = annuel.sort_values("annee")
    annuel["croissance_indice_agro_pct"] = annuel["indice_agro"].pct_change() * 100
    annuel["croissance_indice_mines_pct"] = annuel["indice_mines"].pct_change() * 100
    return annuel[["annee", "croissance_indice_agro_pct", "croissance_indice_mines_pct"]]


def signe_log(x: pd.Series) -> pd.Series:
    return np.sign(x) * np.log1p(np.abs(x))


def construire_features(df: pd.DataFrame, avec_prix: bool, colonne_prix: str) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    x["log_impot_t"] = signe_log(df["impot_t"])
    for c in BASE_COLS:
        x[f"log_{c}"] = signe_log(df[c])
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["impot_sur_ca"] = df["impot_t"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    if avec_prix:
        x["croissance_prix_matiere_premiere"] = df[colonne_prix]
    return x


def construire_paires(df: pd.DataFrame, colonne_cible: str, prix: pd.DataFrame, colonne_prix: str) -> pd.DataFrame:
    lignes = []
    for soc, g in df.groupby("societe"):
        g = g.sort_values("annee").set_index("annee")
        for an in g.index:
            if (an + 1) not in g.index:
                continue
            ligne = {"societe": soc, "annee_t": int(an)}
            ligne["impot_t"] = g.at[an, colonne_cible]
            for c in BASE_COLS:
                ligne[c] = g.at[an, c]
            ligne["impot_t_plus_1"] = g.at[an + 1, colonne_cible]
            lignes.append(ligne)
    paires = pd.DataFrame(lignes)
    paires = paires.merge(prix, left_on="annee_t", right_on="annee", how="left").drop(columns=["annee"])
    return paires.dropna(subset=["impot_t", "impot_t_plus_1", colonne_prix] + BASE_COLS).reset_index(drop=True)


def loocv(paires: pd.DataFrame, avec_prix: bool, colonne_prix: str) -> pd.DataFrame:
    """Identique a la v1 -- memes predictions -- mais conserve la societe de chaque ligne."""
    x = construire_features(paires, avec_prix, colonne_prix).to_numpy()
    y = (np.log1p(paires["impot_t_plus_1"].clip(lower=0)) - np.log1p(paires["impot_t"].clip(lower=0))).to_numpy()
    n = len(paires)
    erreurs_naif, erreurs_modele = np.empty(n), np.empty(n)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        scaler = RobustScaler().fit(x[mask])
        modele = Ridge(alpha=RIDGE_ALPHA)
        modele.fit(scaler.transform(x[mask]), y[mask])
        pred_log = float(np.clip(modele.predict(scaler.transform(x[[i]]))[0], -5, 5))
        courant = paires["impot_t"].iloc[i]
        observe = paires["impot_t_plus_1"].iloc[i]
        predit = max(0.0, np.expm1(np.log1p(max(courant, 0)) + pred_log))
        erreurs_naif[i] = abs(observe - courant)
        erreurs_modele[i] = abs(observe - predit)
    return pd.DataFrame({
        "societe": paires["societe"].to_numpy(),
        "erreur_naif": erreurs_naif,
        "erreur_modele": erreurs_modele,
    })


def bootstrap_ci_individuel(diff: np.ndarray, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """v1 : rééchantillonne chaque ligne independamment."""
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def bootstrap_ci_groupe(erreurs: pd.DataFrame, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """v2 : rééchantillonne des ENTREPRISES entieres (toutes leurs annees ensemble)."""
    rng = np.random.default_rng(seed)
    societes = erreurs["societe"].unique()
    diff_totale = (erreurs["erreur_naif"] - erreurs["erreur_modele"]).to_numpy()
    moyenne_observee = float(diff_totale.mean())

    par_societe = {s: erreurs.loc[erreurs["societe"].eq(s)] for s in societes}
    means = []
    for _ in range(reps):
        tirage = rng.choice(societes, size=len(societes), replace=True)
        lignes = pd.concat([par_societe[s] for s in tirage], ignore_index=True)
        diff = (lignes["erreur_naif"] - lignes["erreur_modele"]).to_numpy()
        means.append(diff.mean())
    means = np.array(means)
    return moyenne_observee, float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def resumer(erreurs: pd.DataFrame, label: str, n_societes: int) -> dict:
    mae_naif, mae_modele = erreurs["erreur_naif"].mean(), erreurs["erreur_modele"].mean()
    diff = (erreurs["erreur_naif"] - erreurs["erreur_modele"]).to_numpy()

    _, lo_i, hi_i = bootstrap_ci_individuel(diff)
    _, lo_g, hi_g = bootstrap_ci_groupe(erreurs)

    return {
        "specification": label, "observations": len(erreurs), "societes": n_societes,
        "MAE_naif": round(mae_naif, 2), "MAE_modele": round(mae_modele, 2),
        "gain_vs_naif_pct": round(100 * (mae_naif - mae_modele) / mae_naif, 1),
        "IC95_individuel": f"[{lo_i:.2f} ; {hi_i:.2f}]",
        "IC95_individuel_exclut_zero": bool(lo_i > 0 or hi_i < 0),
        "IC95_groupe_entreprise": f"[{lo_g:.2f} ; {hi_g:.2f}]",
        "IC95_groupe_exclut_zero": bool(lo_g > 0 or hi_g < 0),
    }


def main() -> None:
    prix = charger_prix_annuels()

    panel_agro = pd.read_excel(PANEL_AGRO, sheet_name="Panel")
    panel_agro = panel_agro.loc[panel_agro["secteur"].eq("Agroalimentaire")].rename(columns={"ticker": "societe"})
    paires_agro = construire_paires(panel_agro, "charge_impot_totale", prix, "croissance_indice_agro_pct")

    base_agro = loocv(paires_agro, avec_prix=False, colonne_prix="croissance_indice_agro_pct")
    etendu_agro = loocv(paires_agro, avec_prix=True, colonne_prix="croissance_indice_agro_pct")

    panel_national = pd.read_csv(PANEL_NATIONAL)
    panel_mines = panel_national.loc[panel_national["secteur"].eq("Mines")]
    paires_mines = construire_paires(panel_mines, "is_mad", prix, "croissance_indice_mines_pct")

    base_mines = loocv(paires_mines, avec_prix=False, colonne_prix="croissance_indice_mines_pct")
    etendu_mines = loocv(paires_mines, avec_prix=True, colonne_prix="croissance_indice_mines_pct")

    resume = pd.DataFrame([
        resumer(base_agro, "Agroalimentaire -- BASE (sans prix)", paires_agro["societe"].nunique()),
        resumer(etendu_agro, "Agroalimentaire -- BASE + indice sucre/ble/huile", paires_agro["societe"].nunique()),
        resumer(base_mines, "Mines -- BASE (sans prix)", paires_mines["societe"].nunique()),
        resumer(etendu_mines, "Mines -- BASE + indice cuivre/argent", paires_mines["societe"].nunique()),
    ])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Comparaison", index=False)

    pd.set_option("display.width", 160)
    print(resume.to_string(index=False))
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
