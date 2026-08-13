"""Ajoute des variables de tendance (croissance t vs t-1) au panel structurel firme.

Jusqu'ici, le modèle structurel (27/75/80/83/85) utilise uniquement l'état
de l'entreprise à l'année t (niveaux) pour prédire l'IS de t+1 -- aucune
information sur la trajectoire récente (l'entreprise était-elle déjà en
croissance ou en déclin avant l'année t ?) n'est exploitée.

Choix méthodologique fixé avant tout résultat :
- Lag-1 uniquement (pas lag-2) : couverture vérifiée avant extraction --
  153/262 lignes ont un lag-1 disponible pour le chiffre d'affaires contre
  118/262 pour un lag-2 ; le lag-1 est le meilleur compromis information/
  taille d'échantillon.
- Variables ajoutées : croissance log (t vs t-1) des 4 variables
  structurelles de base, pas les niveaux du lag eux-mêmes (éviterait une
  forte colinéarité avec les niveaux à l'année t déjà utilisés).
"""

from pathlib import Path

import numpy as np
import pandas as pd

PANEL_COMPLET = Path("data/output/panel_historique_final_v27.csv")
PANEL_STRUCTUREL = Path("data/output/echantillon_modelisation_structurel_v27.csv")
OUTPUT = Path("data/output/base_structurelle_avec_lags_v1.csv")

BASE = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]


def main() -> None:
    complet = pd.read_csv(PANEL_COMPLET)
    complet["annee"] = pd.to_numeric(complet["annee"], errors="coerce")
    for col in BASE:
        complet[col] = pd.to_numeric(complet[col], errors="coerce")

    structurel = pd.read_csv(PANEL_STRUCTUREL)

    lag_source = complet[["societe", "annee"] + BASE].rename(
        columns={**{"annee": "annee_lag"}, **{c: f"{c}_lag1" for c in BASE}}
    )
    structurel["annee_lag"] = structurel["annee"] - 1
    fusion = structurel.merge(lag_source, on=["societe", "annee_lag"], how="left")

    for col in BASE:
        fusion[f"croissance_{col}_pct"] = np.where(
            fusion[f"{col}_lag1"].notna() & (fusion[f"{col}_lag1"] != 0),
            (fusion[col] - fusion[f"{col}_lag1"]) / fusion[f"{col}_lag1"].abs(),
            np.nan,
        )

    croissance_cols = [f"croissance_{c}_pct" for c in BASE]
    audit = pd.DataFrame(
        {
            "indicateur": ["Lignes panel structurel (base)"] + [f"Lignes avec {c} disponible" for c in croissance_cols],
            "valeur": [len(fusion)] + [int(fusion[c].notna().sum()) for c in croissance_cols],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fusion.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

    print(audit.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
