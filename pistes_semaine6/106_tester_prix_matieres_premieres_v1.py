"""Teste si des variables de marche externes (prix des matieres premieres)
ameliorent la prevision de l'IS, en plus -- pas a la place -- des variables
comptables deja utilisees.

Justification (revue de litterature) : le Tresor de l'Etat de Victoria
(Australie) montre que le ML n'aide a prevoir une recette fiscale volatile
que si le modele dispose de variables mecaniquement liees a l'assiette (le
prix de l'immobilier pour les droits de mutation) -- sans elles, meme une
recette volatile n'est pas mieux prevue. La litterature sur la prevision de
resultat d'entreprise (earnings) montre que les meilleurs resultats viennent
de la COMBINAISON variables comptables + variables de marche, pas d'un
remplacement. Enfin, l'IS de l'OCP (non cote, donc hors de ce panel, mais
illustratif) a triple en 2024 avec la hausse du prix des phosphates --
preuve marocaine concrete du lien prix des matieres premieres -> IS.

Deux tests, sur les deux population deja utilisees dans le projet :
- Agroalimentaire (test principal, deja engage) : indice compose sucre +
  ble + huile vegetale (moyenne simple des croissances, choix parcimonieux
  plutot que 3 variables separees et correlees).
- Mines (encadre exploratoire, comme convenu) : indice compose cuivre +
  argent.

Specification figee avant tout resultat :
- Croissance du prix (annee t-1 -> t, deja connue, aucune fuite temporelle),
  ajoutee comme UNE SEULE variable en plus du modele BASE deja etabli
  (niveau courant d'IS, chiffre d'affaires, capitaux propres,
  immobilisations corporelles).
- Ridge alpha=30 (repris tel quel des scripts precedents), LOOCV.
- Bootstrap 5000 reps, seed=42, sur agroalimentaire (BASE vs BASE+prix) et
  sur mines (meme protocole).
- Un seul passage, resultat rapporte quel qu'il soit -- dernier test de
  cette phase exploratoire.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import RobustScaler

COMMODITY = Path("data/input/CMO-Historical-Data-Monthly.xlsx")
PANEL_AGRO = Path("data/output/panel_agroalimentaire_mines_bloomberg_v1.xlsx")
PANEL_NATIONAL = Path("data/output/panel_national_enrichi_v1.csv")
OUTPUT = Path("data/output/resultats_prix_matieres_premieres_v1.xlsx")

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
    return pd.DataFrame({"erreur_naif": erreurs_naif, "erreur_modele": erreurs_modele})


def bootstrap_ci(diff: np.ndarray, reps: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(reps)])
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def resumer(erreurs: pd.DataFrame, label: str, n_societes: int) -> dict:
    mae_naif, mae_modele = erreurs["erreur_naif"].mean(), erreurs["erreur_modele"].mean()
    diff = erreurs["erreur_naif"].to_numpy() - erreurs["erreur_modele"].to_numpy()
    m, lo, hi = bootstrap_ci(diff)
    return {
        "specification": label, "observations": len(erreurs), "societes": n_societes,
        "MAE_naif": round(mae_naif, 2), "MAE_modele": round(mae_modele, 2),
        "gain_vs_naif_pct": round(100 * (mae_naif - mae_modele) / mae_naif, 1),
        "IC95_gain": f"[{lo:.2f} ; {hi:.2f}]",
        "IC95_exclut_zero": bool(lo > 0 or hi < 0),
    }


def main() -> None:
    prix = charger_prix_annuels()

    # --- Agroalimentaire (test principal) ---
    panel_agro = pd.read_excel(PANEL_AGRO, sheet_name="Panel")
    panel_agro = panel_agro.loc[panel_agro["secteur"].eq("Agroalimentaire")].rename(columns={"ticker": "societe"})
    paires_agro = construire_paires(panel_agro, "charge_impot_totale", prix, "croissance_indice_agro_pct")

    base_agro = loocv(paires_agro, avec_prix=False, colonne_prix="croissance_indice_agro_pct")
    etendu_agro = loocv(paires_agro, avec_prix=True, colonne_prix="croissance_indice_agro_pct")

    # --- Mines (encadre exploratoire) ---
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
        prix.to_excel(writer, sheet_name="Indices de prix annuels", index=False)

    print(f"Agroalimentaire : {len(paires_agro)} paires, {paires_agro['societe'].nunique()} societes")
    print(f"Mines : {len(paires_mines)} paires, {paires_mines['societe'].nunique()} societes")
    print()
    print(resume.to_string(index=False))
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
