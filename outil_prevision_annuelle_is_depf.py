"""Outil de prevision annuelle de l'IS national -- version consolidee et reutilisable.

Ce script combine les deux seuls resultats du projet valides statistiquement
(nowcast intra-annuel et intervalle de confiance calibre -- rapport
hebdomadaire 6, pistes 7 et 8) en un seul outil pense pour etre relance
chaque annee par le DEPF, sans intervention de developpement.

Ce n'est PAS une nouvelle exploration : aucune nouvelle methode n'est testee
ici. Les deux methodes deja validees et backtestees (scripts 91 et 93) sont
simplement ree-executees avec la donnee la plus recente disponible dans le
fichier source, et regroupees dans un seul rapport lisible.

Utilisation annuelle (par une personne non developpeuse) :
1. Ouvrir data/output/is_semestriel_consolide_2006_2025_v2.xlsx, onglet
   "Serie consolidee".
2. Ajouter les nouvelles lignes publiees par les bulletins mensuels de la
   TGR (colonnes minimales : annee, mois, is_cumule_mdh -- cumul brut depuis
   janvier de l'annee en cours). Ne jamais modifier ou supprimer une ligne
   existante, uniquement ajouter.
3. Lancer : python outil_prevision_annuelle_is_depf.py
4. Ouvrir data/output/prevision_annuelle_is_depf.xlsx -- feuille
   "Resume executif" en premier.

Le script detecte automatiquement l'annee en cours (la plus recente pour
laquelle un mois autre que decembre est disponible) et le dernier mois
connu pour cette annee -- aucun parametre a modifier d'une annee sur
l'autre. Si l'annee la plus recente est deja complete jusqu'a decembre,
l'outil bascule sur l'annee suivante et fournit uniquement l'intervalle de
confiance (le nowcast a besoin d'au moins un mois de donnee reelle).
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")
OUTPUT = Path("data/output/prevision_annuelle_is_depf.xlsx")

RATIO_WINDOW = 3            # nowcast : moyenne des 3 dernieres annees (piste validee juin->decembre)
ANNEE_MIN_MENSUELLE = 2018  # donnee mensuelle detaillee fiable seulement a partir de cette annee
QUANTILES = [0.05, 0.25, 0.50, 0.75, 0.95]
MIN_HISTORIQUE = 5          # intervalle : au moins 5 annees de croissance avant le premier test


def charger_series(chemin: Path) -> tuple[pd.DataFrame, pd.Series]:
    serie = pd.read_excel(chemin, sheet_name="Serie consolidee")
    cumule = serie.pivot_table(index="annee", columns="mois", values="is_cumule_mdh", aggfunc="last")
    decembre = cumule[12].dropna().sort_index() if 12 in cumule.columns else pd.Series(dtype=float)
    return cumule, decembre


def detecter_annee_en_cours(cumule: pd.DataFrame) -> tuple[int | None, int | None]:
    dernier_mois = cumule.apply(lambda ligne: ligne.dropna().index.max() if ligne.notna().any() else np.nan, axis=1)
    en_cours = dernier_mois[dernier_mois < 12].dropna()
    if en_cours.empty:
        return None, None
    annee = int(en_cours.index.max())
    mois = int(en_cours[annee])
    return annee, mois


def backtester_nowcast(cumule: pd.DataFrame, decembre: pd.Series) -> pd.DataFrame:
    """Reproduit exactement la validation de la piste 7 (nowcast generalise a tous les mois)."""
    annees_mensuelles = [a for a in cumule.index if a >= ANNEE_MIN_MENSUELLE]
    rows = []
    for mois in range(1, 12):
        if mois not in cumule.columns:
            continue
        for annee in annees_mensuelles:
            anterieures = [a for a in annees_mensuelles if a < annee]
            if len(anterieures) < RATIO_WINDOW:
                continue
            fenetre = sorted(anterieures)[-RATIO_WINDOW:]
            ratios = cumule.loc[fenetre, mois] / cumule.loc[fenetre, 12]
            if ratios.isna().any():
                continue
            ratio_moyen = ratios.mean()

            valeur_mois = cumule.at[annee, mois]
            reel = cumule.at[annee, 12] if annee in cumule.index else np.nan
            persistance = decembre.get(annee - 1, np.nan)
            if pd.isna(valeur_mois) or pd.isna(reel) or pd.isna(persistance) or ratio_moyen == 0:
                continue

            nowcast = valeur_mois / ratio_moyen
            rows.append({
                "mois": mois, "annee": annee,
                "erreur_nowcast_mdh": abs(nowcast - reel),
                "erreur_persistance_mdh": abs(persistance - reel),
            })

    detail = pd.DataFrame(rows)
    if detail.empty:
        return pd.DataFrame(columns=["mois", "annees_evaluees", "MAE_nowcast_MMDH", "MAE_persistance_MMDH", "reduction_erreur_pct"])

    return (
        detail.groupby("mois")
        .apply(lambda g: pd.Series({
            "annees_evaluees": len(g),
            "MAE_nowcast_MMDH": round(g["erreur_nowcast_mdh"].mean() / 1000, 3),
            "MAE_persistance_MMDH": round(g["erreur_persistance_mdh"].mean() / 1000, 3),
            "reduction_erreur_pct": round(
                100 * (g["erreur_persistance_mdh"].mean() - g["erreur_nowcast_mdh"].mean())
                / g["erreur_persistance_mdh"].mean(), 1,
            ),
        }), include_groups=False)
        .reset_index()
    )


def backtester_intervalle(decembre: pd.Series) -> pd.DataFrame:
    """Reproduit exactement la validation de la piste 8 (intervalle de confiance calibre)."""
    croissance = decembre.pct_change().dropna()
    rows = []
    for annee in decembre.index:
        historique = croissance[croissance.index < annee]
        if len(historique) < MIN_HISTORIQUE or (annee - 1) not in decembre.index:
            continue
        naif = decembre[annee - 1]
        bornes = naif * (1 + historique.quantile(QUANTILES))
        reel = decembre.get(annee, np.nan)
        rows.append({
            "annee": annee,
            "dans_intervalle_90pct": bool(bornes[0.05] <= reel <= bornes[0.95]) if pd.notna(reel) else None,
            "dans_intervalle_50pct": bool(bornes[0.25] <= reel <= bornes[0.75]) if pd.notna(reel) else None,
            "largeur_intervalle_90_pct_naif": round((bornes[0.95] - bornes[0.05]) / naif * 100, 1),
        })
    return pd.DataFrame(rows)


def prevoir_annee_en_cours(cumule: pd.DataFrame, decembre: pd.Series, annee_cible: int, mois_dispo: int | None) -> dict:
    """Nowcast + intervalle pour l'annee cible, avec toute la donnee disponible aujourd'hui."""
    resultats: dict = {}

    if mois_dispo is not None and mois_dispo in cumule.columns:
        annees_mensuelles = [a for a in cumule.index if ANNEE_MIN_MENSUELLE <= a < annee_cible]
        fenetre = sorted(annees_mensuelles)[-RATIO_WINDOW:]
        if len(fenetre) == RATIO_WINDOW:
            ratios = cumule.loc[fenetre, mois_dispo] / cumule.loc[fenetre, 12]
            if not ratios.isna().any():
                ratio_moyen = ratios.mean()
                valeur_mois = cumule.at[annee_cible, mois_dispo]
                resultats["nowcast_mdh"] = valeur_mois / ratio_moyen
                resultats["nowcast_mois_utilise"] = mois_dispo

    croissance = decembre.pct_change().dropna()
    croissance = croissance[croissance.index < annee_cible]
    if (annee_cible - 1) in decembre.index and len(croissance) >= MIN_HISTORIQUE:
        naif = decembre[annee_cible - 1]
        bornes = naif * (1 + croissance.quantile(QUANTILES))
        resultats["naif_mdh"] = naif
        for q, val in zip(QUANTILES, bornes):
            resultats[f"q{int(q * 100)}_mdh"] = val

    return resultats


def position_nowcast_dans_intervalle(prevision: dict) -> str:
    if "nowcast_mdh" not in prevision or "q5_mdh" not in prevision:
        return "non calculable (donnees insuffisantes)"
    nc = prevision["nowcast_mdh"]
    q5, q25, q50, q75, q95 = (prevision[f"q{q}_mdh"] for q in (5, 25, 50, 75, 95))
    if nc < q5 or nc > q95:
        return "en dehors de l'intervalle 90% -- a examiner en priorite"
    if nc < q25:
        return "entre le 5e et le 25e percentile"
    if nc < q50:
        return "entre le 25e percentile et la mediane"
    if nc < q75:
        return "entre la mediane et le 75e percentile"
    return "entre le 75e et le 95e percentile"


def main() -> None:
    cumule, decembre = charger_series(DATA)
    annee_cible, mois_dispo = detecter_annee_en_cours(cumule)

    if annee_cible is None:
        annee_cible = int(decembre.index.max()) + 1
        mois_dispo = None
        print(f"Toutes les annees du fichier sont completes jusqu'a decembre -- prevision pour {annee_cible} (aucune donnee mensuelle encore disponible, intervalle seul).")

    resume_nowcast = backtester_nowcast(cumule, decembre)
    resume_intervalle = backtester_intervalle(decembre)
    couverture_90 = resume_intervalle["dans_intervalle_90pct"].dropna().mean() * 100 if not resume_intervalle.empty else float("nan")
    couverture_50 = resume_intervalle["dans_intervalle_50pct"].dropna().mean() * 100 if not resume_intervalle.empty else float("nan")

    prevision = prevoir_annee_en_cours(cumule, decembre, annee_cible, mois_dispo)

    lignes = [
        {"indicateur": "Annee cible", "valeur": annee_cible},
        {"indicateur": "Dernier mois de donnee reelle disponible", "valeur": mois_dispo if mois_dispo else "aucun (annee non commencee)"},
    ]
    if "naif_mdh" in prevision:
        lignes += [
            {"indicateur": "Prevision naive (IS de l'annee precedente)", "valeur": round(prevision["naif_mdh"], 0)},
            {"indicateur": "Mediane de l'intervalle", "valeur": round(prevision["q50_mdh"], 0)},
            {"indicateur": "Intervalle 90% [5e ; 95e percentile]", "valeur": f"[{prevision['q5_mdh']:.0f} ; {prevision['q95_mdh']:.0f}] MDH"},
            {"indicateur": "Intervalle 50% [25e ; 75e percentile]", "valeur": f"[{prevision['q25_mdh']:.0f} ; {prevision['q75_mdh']:.0f}] MDH"},
        ]
    if "nowcast_mdh" in prevision:
        lignes.append({"indicateur": f"Nowcast (base sur le mois {prevision['nowcast_mois_utilise']} reel)", "valeur": round(prevision["nowcast_mdh"], 0)})
        lignes.append({"indicateur": "Position du nowcast dans l'intervalle", "valeur": position_nowcast_dans_intervalle(prevision)})
    lignes += [
        {"indicateur": "Fiabilite du nowcast (backtest multi-annees, detail par mois)", "valeur": "voir feuille 'Validation nowcast'"},
        {"indicateur": "Fiabilite de l'intervalle -- couverture empirique 90% (cible : ~90%)", "valeur": f"{couverture_90:.1f}%"},
        {"indicateur": "Fiabilite de l'intervalle -- couverture empirique 50% (cible : ~50%)", "valeur": f"{couverture_50:.1f}%"},
    ]
    resume_executif = pd.DataFrame(lignes)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        resume_executif.to_excel(writer, sheet_name="Resume executif", index=False)
        resume_nowcast.to_excel(writer, sheet_name="Validation nowcast", index=False)
        resume_intervalle.to_excel(writer, sheet_name="Validation intervalle", index=False)

    print(resume_executif.to_string(index=False))
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
