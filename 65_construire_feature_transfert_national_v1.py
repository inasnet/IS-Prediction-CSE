"""Fusionne le signal de transfert (64) dans la base de modélisation nationale (46_v2).

Fusion sur annee_cible : le signal transféré pour l'année cible Y a été
produit en 64 sans utiliser aucune observation d'année cible >= Y (walk-
forward), donc son utilisation ici comme variable explicative du delta
national de l'année Y ne réintroduit pas de fuite temporelle.
"""

from pathlib import Path

import pandas as pd

BASE = Path("data/output/base_modelisation_is_global_v2.xlsx")
SIGNAL = Path("data/output/signal_transfert_entreprise_v1.xlsx")
OUTPUT = Path("data/output/base_modelisation_is_global_avec_transfert_v1.xlsx")


def main() -> None:
    base = pd.read_excel(BASE, sheet_name="Base modelisation t+1")
    signal = pd.read_excel(SIGNAL, sheet_name="Signal transfert")

    fusion = base.merge(
        signal[["annee_cible", "signal_transfert_pct", "n_entreprises_predites", "statut"]].rename(
            columns={
                "n_entreprises_predites": "n_entreprises_source_transfert",
                "statut": "statut_signal_transfert",
            }
        ),
        on="annee_cible",
        how="left",
    )

    audit = pd.DataFrame(
        {
            "indicateur": [
                "Observations dans la base nationale",
                "Observations avec signal de transfert disponible",
                "Observations avec delta_cible et signal tous deux disponibles (évaluables)",
            ],
            "valeur": [
                len(fusion),
                fusion["signal_transfert_pct"].notna().sum(),
                fusion[["delta_cible_mad", "signal_transfert_pct"]].notna().all(axis=1).sum(),
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit fusion", index=False)
        fusion.to_excel(writer, sheet_name="Base modelisation t+1", index=False)

    print(audit.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
