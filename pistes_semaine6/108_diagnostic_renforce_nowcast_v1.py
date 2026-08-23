"""Diagnostics complémentaires du nowcast national, sans modifier l'outil actif.

Le script compare des fenêtres historiques de trois et cinq ans, calcule MAE,
médiane des erreurs absolues, RMSE et biais, puis produit des tableaux et des
figures versionnés dans un nouveau dossier de sortie.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DATA = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT_DIR = Path("data/output/diagnostic_nowcast_v1")
OUTPUT_XLSX = OUTPUT_DIR / "diagnostic_renforce_nowcast_v1.xlsx"
ANNEE_MIN_MENSUELLE = 2018
FENETRES = (3, 5)


def charger_donnees() -> tuple[pd.DataFrame, pd.Series]:
    """Charge les cumuls mensuels et les réalisations de décembre."""
    serie = pd.read_excel(DATA, sheet_name="Serie consolidee")
    cumule = serie.pivot_table(
        index="annee", columns="mois", values="is_cumule_mdh", aggfunc="last"
    ).sort_index()
    decembre = cumule[12].dropna().sort_index()
    return cumule, decembre


def backtest_detail(cumule: pd.DataFrame, decembre: pd.Series, fenetre: int) -> pd.DataFrame:
    """Backtest walk-forward : seuls les ratios antérieurs à l'année cible sont utilisés."""
    annees = sorted(a for a in cumule.index if a >= ANNEE_MIN_MENSUELLE)
    lignes = []
    for mois in range(1, 12):
        if mois not in cumule.columns:
            continue
        for annee in annees:
            passe = [a for a in annees if a < annee]
            if len(passe) < fenetre:
                continue
            historique = passe[-fenetre:]
            ratios = cumule.loc[historique, mois] / cumule.loc[historique, 12]
            valeur_mois = cumule.at[annee, mois]
            observe = cumule.at[annee, 12]
            naif = decembre.get(annee - 1, np.nan)
            if ratios.isna().any() or pd.isna(valeur_mois) or pd.isna(observe) or pd.isna(naif):
                continue
            ratio = ratios.mean()
            if ratio == 0:
                continue
            prediction = valeur_mois / ratio
            lignes.append({
                "fenetre_ans": fenetre,
                "mois": mois,
                "annee": annee,
                "ratio_historique": ratio,
                "observe_mdh": observe,
                "nowcast_mdh": prediction,
                "naif_mdh": naif,
                "erreur_nowcast_mdh": prediction - observe,
                "erreur_naif_mdh": naif - observe,
                "abs_erreur_nowcast_mdh": abs(prediction - observe),
                "abs_erreur_naif_mdh": abs(naif - observe),
            })
    return pd.DataFrame(lignes)


def resumer(detail: pd.DataFrame) -> pd.DataFrame:
    """Calcule des métriques complémentaires par mois et fenêtre."""
    lignes = []
    for (fenetre, mois), groupe in detail.groupby(["fenetre_ans", "mois"]):
        mae = groupe["abs_erreur_nowcast_mdh"].mean()
        mae_naif = groupe["abs_erreur_naif_mdh"].mean()
        lignes.append({
            "fenetre_ans": fenetre,
            "mois": mois,
            "annees_evaluees": len(groupe),
            "premiere_annee": groupe["annee"].min(),
            "derniere_annee": groupe["annee"].max(),
            "MAE_nowcast_MMDH": mae / 1000,
            "mediane_erreur_absolue_MMDH": groupe["abs_erreur_nowcast_mdh"].median() / 1000,
            "RMSE_nowcast_MMDH": np.sqrt(np.mean(groupe["erreur_nowcast_mdh"] ** 2)) / 1000,
            "biais_nowcast_MMDH": groupe["erreur_nowcast_mdh"].mean() / 1000,
            "MAE_naif_MMDH": mae_naif / 1000,
            "gain_vs_naif_pct": 100 * (mae_naif - mae) / mae_naif,
            "victoires_nowcast": int(
                (groupe["abs_erreur_nowcast_mdh"] < groupe["abs_erreur_naif_mdh"]).sum()
            ),
        })
    return pd.DataFrame(lignes)


def creer_figures(resume: pd.DataFrame, detail: pd.DataFrame) -> None:
    """Crée trois figures directement utilisables dans le rapport final."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(9, 5))
    for fenetre, groupe in resume.groupby("fenetre_ans"):
        ax.plot(groupe["mois"], groupe["MAE_nowcast_MMDH"], marker="o", label=f"Nowcast, fenêtre {fenetre} ans")
    reference = resume.loc[resume["fenetre_ans"].eq(3), ["mois", "MAE_naif_MMDH"]]
    ax.plot(reference["mois"], reference["MAE_naif_MMDH"], linestyle="--", color="black", label="Persistance")
    ax.set(xlabel="Mois disponible", ylabel="MAE (MMDH)", title="Erreur du nowcast selon le mois disponible")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "01_mae_par_mois.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    for fenetre, groupe in resume.groupby("fenetre_ans"):
        ax.plot(groupe["mois"], groupe["gain_vs_naif_pct"], marker="o", label=f"Fenêtre {fenetre} ans")
    ax.axhline(0, color="black", linewidth=1)
    ax.set(xlabel="Mois disponible", ylabel="Gain contre la persistance (%)", title="Gain du nowcast par mois")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "02_gain_par_mois.png", dpi=180)
    plt.close(fig)

    juin = detail.loc[detail["mois"].eq(6) & detail["fenetre_ans"].eq(3)].copy()
    if not juin.empty:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.plot(juin["annee"], juin["observe_mdh"] / 1000, marker="o", label="IS observé")
        ax.plot(juin["annee"], juin["nowcast_mdh"] / 1000, marker="o", label="Nowcast de juin")
        ax.plot(juin["annee"], juin["naif_mdh"] / 1000, marker="o", linestyle="--", label="Persistance")
        ax.set(xlabel="Année", ylabel="IS annuel (MMDH)", title="Nowcast de juin : prévisions et réalisations")
        ax.grid(alpha=0.25)
        ax.legend()
        fig.tight_layout()
        fig.savefig(OUTPUT_DIR / "03_nowcast_juin_par_annee.png", dpi=180)
        plt.close(fig)


def main() -> None:
    cumule, decembre = charger_donnees()
    detail = pd.concat(
        [backtest_detail(cumule, decembre, fenetre) for fenetre in FENETRES],
        ignore_index=True,
    )
    resume = resumer(detail)
    creer_figures(resume, detail)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        resume.to_excel(writer, sheet_name="Synthese par mois", index=False)
        detail.to_excel(writer, sheet_name="Detail annee par annee", index=False)
    print(resume.to_string(index=False))
    print(f"\nCréé : {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
