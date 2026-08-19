"""Teste les embeddings de texte via PCA + Ridge en walk-forward, plutôt qu'un score fixé à la main.

Différence avec 80/81 (rejeté) : au lieu de résumer chaque rapport à un
score de similarité à des phrases-prototypes choisies à la main, on laisse
le modèle choisir quelles directions de l'embedding comptent, via une PCA
réduisant le vecteur (384 dimensions) à K composantes.

Discipline anti-fuite : la PCA est ré-ajustée à chaque itération du LOOCV,
sur les embeddings d'entraînement UNIQUEMENT (n-1 rapports) -- l'observation
laissée de côté n'intervient ni dans le choix des axes, ni dans leur
normalisation. C'est plus coûteux qu'une PCA globale unique, mais c'est la
seule version qui ne réutilise pas, même indirectement, l'observation testée.

Spécification fixée avant tout résultat :
- K = 5 composantes (moins que les 7 variables structurelles déjà utilisées
  ailleurs dans le projet à ce niveau -- pour rester dans le même ordre de
  grandeur avec un échantillon de 93 lignes, pas pour maximiser le gain).
- Mêmes variables structurelles, même cible (croissance log), même
  Ridge(alpha=30) que 27/75/80.
- Comparaison sur le même échantillon que 80 (93 lignes), face au naïf et
  face au structurel seul (déjà calculé en 80).
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler

PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
EMBEDDINGS = Path("data/output/embeddings_bruts_rapports_v1.npz")
META = Path("data/output/embeddings_bruts_rapports_v1_meta.csv")
STRUCTUREL_PREDICTIONS = Path("data/output/resultats_signal_textuel_rapports_v1.xlsx")
OUTPUT = Path("data/output/resultats_embeddings_pca_walkforward_v1.xlsx")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]
RIDGE_ALPHA = 30
N_COMPOSANTES = 5


def make_features_structurelles(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for col in BASE:
        x[f"log_{col}"] = np.sign(df[col]) * np.log1p(np.abs(df[col]))
    ca = df["chiffre_affaires"].abs().clip(lower=1)
    x["is_sur_ca"] = df["is_mad"] / ca
    x["cp_sur_ca"] = df["capitaux_propres"] / ca
    x["immo_sur_ca"] = df["immobilisations_corporelles"] / ca
    return x


def loocv_avec_pca(df: pd.DataFrame, x_struct: pd.DataFrame, embeddings: np.ndarray, y_growth: pd.Series) -> pd.DataFrame:
    rows = []
    positions = {idx: pos for pos, idx in enumerate(df.index)}
    for idx in df.index:
        pos = positions[idx]
        train_idx = df.index.difference([idx])
        train_positions = [positions[j] for j in train_idx]

        emb_train = embeddings[train_positions]
        emb_scaler = StandardScaler().fit(emb_train)
        pca = PCA(n_components=N_COMPOSANTES, random_state=42).fit(emb_scaler.transform(emb_train))

        emb_train_pca = pca.transform(emb_scaler.transform(emb_train))
        emb_test_pca = pca.transform(emb_scaler.transform(embeddings[[pos]]))

        x_train = pd.concat(
            [x_struct.loc[train_idx].reset_index(drop=True),
             pd.DataFrame(emb_train_pca, columns=[f"emb_pca_{k}" for k in range(N_COMPOSANTES)])],
            axis=1,
        )
        x_test = pd.concat(
            [x_struct.loc[[idx]].reset_index(drop=True),
             pd.DataFrame(emb_test_pca, columns=[f"emb_pca_{k}" for k in range(N_COMPOSANTES)])],
            axis=1,
        )

        lo, hi = np.quantile(y_growth.loc[train_idx], [0.01, 0.99])
        model = make_pipeline(RobustScaler(), Ridge(alpha=RIDGE_ALPHA))
        model.fit(x_train, y_growth.loc[train_idx].to_numpy())
        correction = float(np.clip(model.predict(x_test)[0], lo, hi))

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


def main() -> None:
    panel = pd.read_csv(PANEL)
    meta = pd.read_csv(META)
    embeddings = np.load(EMBEDDINGS)["embeddings"]
    assert embeddings.shape[0] == len(meta), "Désynchronisation embeddings/meta"

    fusion = meta.reset_index().merge(panel, on=["societe", "annee"], how="inner", suffixes=("", "_panel"))
    usable = fusion.dropna(subset=["is_cible_t_plus_1", "is_mad"]).reset_index(drop=True)
    emb_usable = embeddings[usable["index"].to_numpy()]

    x_struct = make_features_structurelles(usable)
    y_growth = np.log1p(usable["is_cible_t_plus_1"]) - np.log1p(usable["is_mad"])

    predictions = loocv_avec_pca(usable, x_struct, emb_usable, y_growth)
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

    structurel_seul = pd.read_excel(STRUCTUREL_PREDICTIONS, sheet_name="Comparaison").iloc[0]

    resume = pd.DataFrame(
        {
            "specification": ["Structurel seul (80, référence)", f"Structurel + embeddings PCA({N_COMPOSANTES}) walk-forward"],
            "observations": [structurel_seul["observations"], len(predictions)],
            "MAE_naif_MAD": [structurel_seul["MAE_naif_MAD"], round(mae_naif, 0)],
            "MAE_modele_MAD": [structurel_seul["MAE_modele_MAD"], round(mae_modele, 0)],
            "gain_vs_naif_pct": [structurel_seul["gain_vs_naif_pct"], round(gain_pct, 2)],
            "gagnantes": [structurel_seul["gagnantes"], f"{n_gagnantes}/{len(predictions)}"],
            "sign_test_p": [structurel_seul["sign_test_p"], round(sign_p, 4)],
            "wilcoxon_p": [structurel_seul["wilcoxon_p"], round(wilcoxon_p, 4) if not np.isnan(wilcoxon_p) else None],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Comparaison", index=False)
        predictions.to_excel(writer, sheet_name="Predictions PCA", index=False)

    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
