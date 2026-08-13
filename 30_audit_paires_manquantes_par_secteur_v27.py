"""Quantifie le potentiel réel d'amélioration des données dans chaque secteur."""

from pathlib import Path

import pandas as pd


SOURCE = Path("data/output/priorisation_completion_paires_v27/paires_bloquees.csv")
OUTPUT = Path("data/output/audit_paires_manquantes_par_secteur_v27.xlsx")
VARIABLES = ["is_mad", "chiffre_affaires", "capitaux_propres", "immobilisations_corporelles"]


def main():
    blocked = pd.read_csv(SOURCE)
    blocked["rapport_local_disponible"] = blocked["rapport_local_disponible"].astype(str).str.lower().eq("true")

    # Faisabilité graduée : moins il manque de variables et plus une source locale
    # existe, plus la paire mérite d'être traitée rapidement.
    blocked["classe_faisabilite"] = "C - recherche documentaire lourde"
    blocked.loc[(blocked["nombre_variables_manquantes"] <= 2), "classe_faisabilite"] = "B - extraction ciblée"
    blocked.loc[(blocked["nombre_variables_manquantes"] == 1) & blocked["rapport_local_disponible"],
                "classe_faisabilite"] = "A - gain immédiat"
    blocked.loc[(blocked["nombre_variables_manquantes"] == 1) & ~blocked["rapport_local_disponible"],
                "classe_faisabilite"] = "B - extraction ciblée"

    sector = blocked.groupby("secteur", dropna=False).agg(
        paires_bloquees=("societe", "size"), societes=("societe", "nunique"),
        paires_une_manquante=("nombre_variables_manquantes", lambda s: int((s == 1).sum())),
        paires_deux_manquantes=("nombre_variables_manquantes", lambda s: int((s == 2).sum())),
        paires_avec_rapport_local=("rapport_local_disponible", "sum"),
    ).reset_index()
    immediate = blocked[blocked["classe_faisabilite"].eq("A - gain immédiat")].groupby("secteur").size()
    targeted = blocked[blocked["classe_faisabilite"].eq("B - extraction ciblée")].groupby("secteur").size()
    sector["gains_immediats"] = sector["secteur"].map(immediate).fillna(0).astype(int)
    sector["candidats_extraction_ciblee"] = sector["secteur"].map(targeted).fillna(0).astype(int)
    sector["potentiel_court_terme"] = sector["gains_immediats"] + sector["candidats_extraction_ciblee"]
    sector["score_priorite"] = 3*sector["gains_immediats"] + sector["candidats_extraction_ciblee"]
    sector = sector.sort_values(["score_priorite", "paires_bloquees"], ascending=False)

    cells = []
    for variable in VARIABLES:
        subset = blocked[blocked[variable].isna()]
        count = subset.groupby("secteur").size().rename(variable)
        cells.append(count)
    missing_sector = pd.concat(cells, axis=1).fillna(0).astype(int).reset_index()
    missing_global = pd.DataFrame({
        "variable": VARIABLES,
        "cellules_manquantes": [int(blocked[v].isna().sum()) for v in VARIABLES],
        "paires_concernees": [int(blocked.loc[blocked[v].isna()].shape[0]) for v in VARIABLES],
    }).sort_values("cellules_manquantes", ascending=False)

    priority = blocked.sort_values(
        ["classe_faisabilite", "nombre_variables_manquantes", "rapport_local_disponible", "secteur", "annee"],
        ascending=[True, True, False, True, False]
    )[["classe_faisabilite", "secteur", "societe", "annee", "type_comptes_resolu",
       "nombre_variables_manquantes", "variables_manquantes", "rapport_local_disponible",
       "rapport_annee_t", "rapport_annee_t_plus_1"]]

    summary = pd.DataFrame({"indicateur": [
        "Paires bloquées auditées", "Secteurs concernés", "Gains immédiats avec rapport local",
        "Candidats à extraction ciblée", "Cas documentaires lourds",
        "Gain maximal théorique si tout est complété"],
        "valeur": [len(blocked), blocked["secteur"].nunique(),
                   int((blocked["classe_faisabilite"] == "A - gain immédiat").sum()),
                   int((blocked["classe_faisabilite"] == "B - extraction ciblée").sum()),
                   int((blocked["classe_faisabilite"] == "C - recherche documentaire lourde").sum()),
                   len(blocked)]})
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Resume", index=False)
        sector.to_excel(writer, sheet_name="Priorites secteurs", index=False)
        missing_sector.to_excel(writer, sheet_name="Variables par secteur", index=False)
        missing_global.to_excel(writer, sheet_name="Variables globales", index=False)
        priority.to_excel(writer, sheet_name="Registre prioritaire", index=False)
    print(summary.to_string(index=False))
    print("\nSecteurs prioritaires :")
    print(sector.head(12).to_string(index=False))
    print("\nVariables les plus manquantes :")
    print(missing_global.to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
