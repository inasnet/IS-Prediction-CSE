"""Prepare la grille mensuelle TGR sans inventer les observations manquantes.

Les montants bruts, nets et non precises restent separes. Cette precaution
evite de creer artificiellement une serie incoherente pour la modelisation.
"""

from pathlib import Path
import pandas as pd


SOURCE = Path("data/input/is_national_serie_macro_v1.csv")
MONTHLY_VALIDATED = Path("data/input/is_tgr_mensuel_valide_v1.csv")
OUTPUT = Path("data/output/base_mensuelle_tgr_a_completer.xlsx")


def main():
    raw = pd.read_csv(SOURCE)
    raw["mois"] = raw["periode"].map({"S1": 6, "annee": 12})
    raw["frequence_source"] = raw["periode"].map({"S1": "semestrielle", "annee": "annuelle"})
    raw["statut_validation"] = raw["fiabilite"].map(
        lambda value: "source_primaire" if value == "haute" else "a_recouper"
    )

    # Observations 2026 deja documentees pendant le projet.
    additions = pd.DataFrame([
        {
            "annee": 2026, "periode": "M5", "is_national_mdh": 48636,
            "type_montant": "non_precise", "source": "TGR - valeur de controle mai 2026",
            "url_source": "A archiver", "fiabilite": "haute",
            "note": "Cumul a fin mai; PDF exact encore a archiver", "mois": 5,
            "frequence_source": "mensuelle", "statut_validation": "source_a_archiver",
        },
        {
            "annee": 2026, "periode": "M6", "is_national_mdh": 68460,
            "type_montant": "non_precise", "source": "TGR - bulletin de juin 2026",
            "url_source": "A archiver", "fiabilite": "haute",
            "note": "Cumul a fin juin communique par l'utilisatrice; PDF exact a archiver",
            "mois": 6, "frequence_source": "mensuelle", "statut_validation": "source_a_archiver",
        },
    ])
    observations = pd.concat([raw, additions], ignore_index=True, sort=False)
    observations["annee"] = pd.to_numeric(observations["annee"], errors="coerce").astype("Int64")
    observations["mois"] = pd.to_numeric(observations["mois"], errors="coerce").astype("Int64")

    # Série mensuelle validée séparément dans les tableaux officiels TGR.
    monthly = pd.read_csv(MONTHLY_VALIDATED)
    monthly["periode"] = "M" + monthly["mois"].astype(str)
    monthly["is_national_mdh"] = monthly["is_cumule_brut_mdh"]
    monthly["type_montant"] = "brut"
    monthly["source"] = "TGR - bulletin mensuel"
    monthly["url_source"] = monthly["source_url"]
    monthly["fiabilite"] = "haute"
    monthly["note"] = monthly["preuve"]
    monthly["frequence_source"] = "mensuelle"
    monthly["statut_validation"] = monthly["statut"]
    observations = pd.concat([observations, monthly], ignore_index=True, sort=False)

    # Grille exhaustive : une ligne par mois, même lorsque le bulletin manque.
    grid = pd.MultiIndex.from_product(
        [range(2006, 2027), range(1, 13)], names=["annee", "mois"]
    ).to_frame(index=False)
    grid = grid[~((grid.annee == 2026) & (grid.mois > 6))].copy()
    primary = observations[observations["fiabilite"].eq("haute")].copy()
    pivot = primary.pivot_table(
        index=["annee", "mois"], columns="type_montant",
        values="is_national_mdh", aggfunc="last"
    ).reset_index()
    pivot.columns.name = None
    pivot = pivot.rename(columns={
        "brut": "is_cumule_brut_mdh", "net": "is_cumule_net_mdh",
        "non_precise": "is_cumule_type_non_precise_mdh",
    })
    grid = grid.merge(pivot, on=["annee", "mois"], how="left")
    value_columns = [c for c in grid if c.startswith("is_cumule_")]
    grid["observation_disponible"] = grid[value_columns].notna().any(axis=1)
    grid["a_collecter"] = ~grid["observation_disponible"]

    # La serie brute mensuelle devient comparable a partir de janvier 2018.
    # Le taux calcule depuis 2006 reste utile pour l'archivage, mais il ne doit
    # pas servir seul a juger la faisabilite du modele mensuel.
    comparable = grid[
        ((grid["annee"] > 2018) | ((grid["annee"] == 2018) & (grid["mois"] >= 1)))
        & ((grid["annee"] < 2026) | ((grid["annee"] == 2026) & (grid["mois"] <= 6)))
    ].copy()
    validated_pairs = set(zip(monthly["annee"], monthly["mois"]))
    comparable["brut_mensuel_valide"] = [
        (year, month) in validated_pairs
        for year, month in zip(comparable["annee"], comparable["mois"])
    ]
    missing_comparable = comparable.loc[
        ~comparable["brut_mensuel_valide"], ["annee", "mois"]
    ]
    missing_labels = ", ".join(
        f"{int(row.annee)}-{int(row.mois):02d}"
        for row in missing_comparable.itertuples(index=False)
    )

    coverage = pd.DataFrame([
        ["Mois attendus 2006-juin 2026", len(grid)],
        ["Mois avec au moins une observation primaire", int(grid.observation_disponible.sum())],
        ["Mois restant a collecter", int(grid.a_collecter.sum())],
        ["Couverture actuelle (%)", 100 * grid.observation_disponible.mean()],
        ["Fenetre mensuelle comparable", "janvier 2018-juin 2026"],
        ["Mois comparables attendus", len(comparable)],
        ["Mois bruts mensuels valides", int(comparable.brut_mensuel_valide.sum())],
        ["Couverture comparable (%)", 100 * comparable.brut_mensuel_valide.mean()],
        ["Mois comparables a completer", missing_labels],
        ["Decision", f"Modelisation mensuelle prudente possible; completer les {len(missing_comparable)} mois et tester sans fuite temporelle."],
    ], columns=["indicateur", "valeur"])

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        coverage.to_excel(writer, sheet_name="Resume", index=False)
        grid.to_excel(writer, sheet_name="Grille mensuelle", index=False)
        observations.to_excel(writer, sheet_name="Observations et preuves", index=False)
    print(coverage.to_string(index=False))
    print(f"\nFichier cree : {OUTPUT}")


if __name__ == "__main__":
    main()
