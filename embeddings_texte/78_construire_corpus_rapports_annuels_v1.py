"""Associe chaque ligne (société, année) du panel structurel à un rapport annuel complet.

Pilote du volet Transfer Learning par embeddings de texte (voir rapport
hebdomadaire semaine 6). Ne traite que les rapports "complets" (>= 30 pages)
téléchargés dans reports/downloaded/ -- les autres fichiers de ce dossier
sont de courts extraits comptables (3-9 pages en moyenne), sans section
qualitative exploitable, écartés ici.

Restriction délibérée à annee_variables in [2019, 2024] : c'est la fenêtre
où des rapports complets existent en nombre pour la majorité des sociétés du
panel (couverture quasi inexistante avant 2019). Décidée avant toute
extraction de texte, pas après avoir regardé la couverture par société.
"""

import re
import unicodedata
from pathlib import Path

import fitz
import pandas as pd

PANEL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
REPORTS_ROOT = Path("reports/downloaded")
OUTPUT = Path("data/output/corpus_rapports_annuels_v1.xlsx")

ANNEE_MIN, ANNEE_MAX = 2019, 2024
MIN_PAGES = 30

# Sociétés dont le nom ne se déduit pas automatiquement du nom de dossier.
ALIAS = {
    "res dar saada": "res_dar_saada",
    "disty rfa": "disty_rfa",
    "miniere touissit": "miniere_touissit",
    "mutandis sca": "mutandis_sca",
    "delta holding s.a": "delta_holding_s_a",
    "aluminium du maroc": "aluminium_du_maroc",
    "attijari wafa bank": "attijari_wafa_bank",
    "auto hall": "auto_hall",
    "auto nejma": "auto_nejma",
    "brasseries du maroc": "brasseries_du_maroc",
    "centrale laitiere": "centrale_laitiere",
    "ciments du maroc": "ciments_du_maroc",
    "credit du maroc": "credit_du_maroc",
    "dari couspate": "dari_couspate",
    "lesieur cristal": "lesieur_cristal",
    "sodep marsa maroc": "sodep_marsa_maroc",
    "total maroc": "total_maroc",
    "wafa assurance": "wafa_assurance",
    "afriquia gaz": "afriquia_gaz",
}


def normaliser(nom: str) -> str:
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    nom = nom.lower().strip()
    if nom in ALIAS:
        return ALIAS[nom]
    return re.sub(r"[^a-z0-9]+", "_", nom).strip("_")


def meilleur_rapport(dossier: Path) -> tuple[Path, int] | None:
    """Le PDF le plus long (le plus susceptible d'être un rapport complet)."""
    meilleur, meilleur_n = None, 0
    for f in dossier.glob("*.pdf"):
        try:
            doc = fitz.open(f)
            n = len(doc)
        except Exception:
            continue
        if n > meilleur_n:
            meilleur, meilleur_n = f, n
    return (meilleur, meilleur_n) if meilleur else None


def main() -> None:
    panel = pd.read_csv(PANEL)
    candidats = panel.loc[panel["annee"].between(ANNEE_MIN, ANNEE_MAX), ["societe", "annee", "annee_cible"]].copy()
    candidats["dossier_societe"] = candidats["societe"].map(normaliser)

    rows = []
    for _, row in candidats.iterrows():
        dossier = REPORTS_ROOT / row["dossier_societe"] / str(int(row["annee"]))
        trouve = dossier.is_dir()
        chemin, n_pages = None, 0
        if trouve:
            resultat = meilleur_rapport(dossier)
            if resultat:
                chemin, n_pages = resultat
        rows.append(
            {
                "societe": row["societe"],
                "dossier_societe": row["dossier_societe"],
                "annee": int(row["annee"]),
                "annee_cible": int(row["annee_cible"]),
                "dossier_trouve": trouve,
                "chemin_pdf": str(chemin) if chemin else None,
                "n_pages": n_pages,
                "rapport_complet": n_pages >= MIN_PAGES,
            }
        )

    corpus = pd.DataFrame(rows)
    audit = pd.DataFrame(
        {
            "indicateur": [
                "Lignes candidates (panel structurel, 2019-2024)",
                "Sociétés distinctes candidates",
                "Dossier société/année trouvé",
                "Rapport complet identifié (>= 30 pages)",
                "Sociétés distinctes avec au moins un rapport complet",
            ],
            "valeur": [
                len(corpus), corpus["societe"].nunique(),
                int(corpus["dossier_trouve"].sum()),
                int(corpus["rapport_complet"].sum()),
                corpus.loc[corpus["rapport_complet"], "societe"].nunique(),
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        corpus.to_excel(writer, sheet_name="Corpus", index=False)

    print(audit.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
