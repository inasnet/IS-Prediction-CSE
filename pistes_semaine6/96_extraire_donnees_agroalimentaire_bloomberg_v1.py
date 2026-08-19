"""Extrait un panel exploitable depuis l'export Bloomberg brut du secteur Agroalimentaire.

Source : "sociétés cotées en bourse de casablanca.xlsx", un onglet par ticker
(SBM, CRS, CSR, DRI, LES, MUT, OUL, UMR -- Agroalimentaire -- et REB -- Mines,
demandé séparément pour reprendre le test de la piste 6/9).

Chaque onglet contient 3 tableaux Bloomberg empilés verticalement (Stats
clés, Compte de résultat, Bilan), mais PAS alignés sur les mêmes colonnes
d'une société à l'autre -- l'offset de colonne du tableau 2 et 3 dépend de la
largeur du tableau 1 (qui varie avec le nombre d'années disponibles). Ce
script localise chaque tableau dynamiquement via son repère textuel commun
("12 mois se terminant", présent une fois par tableau, dans la colonne où se
trouve l'intitulé de la ligne) plutôt que de supposer une position fixe.

REB utilise un gabarit Bloomberg différent (modèle "banque/services
financiers", ex. "Produit net bancaire" au lieu de "Revenus", pas de
séparation impôts actuels/différés) -- mappé séparément.

Sortie : un panel long (une ligne par société x année) avec les variables
déjà utilisées dans le projet (chiffre_affaires, capitaux_propres,
immobilisations_corporelles) et les nouvelles variables demandées à
l'encadrante (ebitda, impot_actuel, impot_differe, resultat_avant_impots,
charge_impot_totale).
"""

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = Path(__file__).resolve().parent.parent / "data" / "input" / "sociétés cotées en bourse de casablanca.xlsx"
OUTPUT = Path("data/output/panel_agroalimentaire_mines_bloomberg_v1.xlsx")

TICKERS_AGROALIMENTAIRE = ["SBM", "CRS", "CSR", "DRI", "LES", "MUT", "OUL", "UMR"]
TICKER_REB = "REB"


def normaliser(texte) -> str:
    """Minuscules, sans accents, espaces normalises -- insensible aux problemes d'encodage."""
    if not isinstance(texte, str):
        return ""
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode("ascii")
    return " ".join(sans_accents.strip().lower().split())


# Gabarit standard (non financier) : intitule de ligne normalise -> nom de variable
LABELS_STANDARD = {
    normaliser("Revenus"): "chiffre_affaires",
    normaliser("EBITDA, ajust"): "ebitda",
    normaliser("Bénéfices (Pertes) d'exploitation"): "ebit",
    normaliser("Bénéfices (pertes) avant impôts, GAAP"): "resultat_avant_impots",
    normaliser("Résultat net, GAAP"): "resultat_net",
    normaliser("- Charges(Crédits) d'impôts"): "charge_impot_totale",
    normaliser("+ Impôts actuels"): "impot_actuel",
    normaliser("+ Impôts différés"): "impot_differe",
    normaliser("Total des actifs"): "total_actif",
    normaliser("Total des dettes"): "total_dettes",
    normaliser("+ Dette totale"): "dettes_financieres",
    normaliser("+ Cash et équivalents"): "tresorerie_equivalents",
    normaliser("+ Propriétés, usines et équipements - Net"): "immobilisations_corporelles",
    normaliser("Capitaux propres avant intérêts minoritaires"): "capitaux_propres",
    normaliser("Total Equity"): "capitaux_propres_avec_minoritaires",
}

# Gabarit REB (banque/services financiers)
LABELS_REB = {
    normaliser("Produit net bancaire"): "chiffre_affaires",
    normaliser("Bénéfices (Pertes) d'exploitation"): "ebit",
    normaliser("Bénéfices (pertes) avant impôts, GAAP"): "resultat_avant_impots",
    normaliser("Résultat net, GAAP"): "resultat_net",
    normaliser("- Charges (recettes) d'impôt sur les revenus"): "charge_impot_totale",
    normaliser("Total des actifs"): "total_actif",
    normaliser("Total des dettes"): "total_dettes",
    normaliser("+ Cash et équivalents"): "tresorerie_equivalents",
    normaliser("+ Immobilisations nettes"): "immobilisations_corporelles",
    normaliser("Capitaux avant intérêts minoritaires"): "capitaux_propres",
    normaliser("Total Equity"): "capitaux_propres_avec_minoritaires",
}


def localiser_tableaux(df: pd.DataFrame) -> list[tuple[int, int]]:
    """Retourne [(ligne, colonne_intitule), ...] pour chaque tableau, dans l'ordre."""
    reperes = []
    for r in range(len(df)):
        row = df.iloc[r]
        for c in range(len(row)):
            v = row.iloc[c]
            if isinstance(v, str) and v.strip() == "12 mois se terminant":
                reperes.append((r, c))
    return sorted(reperes)


def extraire_annees(df: pd.DataFrame, ligne_dates: int, col_intitule: int) -> dict[int, int]:
    """Mappe colonne -> annee, a partir de la ligne '12 mois se terminant'.

    Exclut les colonnes 'Actuel/T12' (cumul glissant, doublon de la derniere
    annee cloturee) et 'FY XXXX Est' (estimations d'analystes, pas des
    realisations) -- identifiees via la ligne d'entete FY juste au-dessus,
    sinon on introduirait des valeurs non realisees ou des doublons d'annee.
    """
    annees = {}
    ligne_fy = df.iloc[ligne_dates - 1] if ligne_dates > 0 else None
    row = df.iloc[ligne_dates]
    for c in range(col_intitule + 1, len(row)):
        v = row.iloc[c]
        libelle_fy = ligne_fy.iloc[c] if ligne_fy is not None and c < len(ligne_fy) else None
        if isinstance(libelle_fy, str):
            libelle_norm = normaliser(libelle_fy)
            if not libelle_norm.startswith("fy ") or "est" in libelle_norm:
                continue
        annee = None
        if isinstance(v, pd.Timestamp):
            annee = v.year
        elif isinstance(v, str) and "/" in v:
            try:
                annee = int(v.split("/")[-1])
            except ValueError:
                annee = None
        if annee is not None:
            annees[c] = annee
    return annees


def extraire_tableau(df: pd.DataFrame, ligne_debut: int, ligne_fin: int, col_intitule: int, mapping: dict) -> dict:
    """Extrait {variable: {annee: valeur}} pour un bloc de tableau donne."""
    annees = extraire_annees(df, ligne_debut, col_intitule)
    resultats: dict = {}
    for r in range(ligne_debut + 1, ligne_fin):
        intitule_brut = df.iat[r, col_intitule] if col_intitule < df.shape[1] else None
        if not isinstance(intitule_brut, str):
            continue
        variable = mapping.get(normaliser(intitule_brut))
        if variable is None:
            continue
        serie = {}
        for c, annee in annees.items():
            val = df.iat[r, c] if c < df.shape[1] else None
            if isinstance(val, (int, float)) and not isinstance(val, bool) and pd.notna(val):
                serie[annee] = float(val)
        if serie:
            resultats.setdefault(variable, {}).update(serie)
    return resultats


def extraire_societe(df: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    reperes = localiser_tableaux(df)
    if not reperes:
        return pd.DataFrame()

    bornes = [r for r, _ in reperes] + [len(df)]
    donnees: dict = {}
    for i, (ligne_dates, col_intitule) in enumerate(reperes):
        ligne_fin = bornes[i + 1]
        partiel = extraire_tableau(df, ligne_dates, ligne_fin, col_intitule, mapping)
        for variable, serie in partiel.items():
            donnees.setdefault(variable, {}).update(serie)

    if not donnees:
        return pd.DataFrame()

    panel = pd.DataFrame(donnees)
    panel.index.name = "annee"
    return panel.sort_index()


def main() -> None:
    xl = pd.ExcelFile(SOURCE)
    toutes_les_lignes = []

    for ticker in TICKERS_AGROALIMENTAIRE:
        if ticker not in xl.sheet_names:
            print(f"ATTENTION : onglet {ticker} absent du fichier source.")
            continue
        df = pd.read_excel(xl, sheet_name=ticker, header=None)
        panel = extraire_societe(df, LABELS_STANDARD)
        if panel.empty:
            print(f"ATTENTION : aucune donnee exploitable extraite pour {ticker} (tableau 2/3 absent ?).")
            continue
        panel = panel.reset_index()
        panel.insert(0, "secteur", "Agroalimentaire")
        panel.insert(0, "ticker", ticker)
        toutes_les_lignes.append(panel)

    if TICKER_REB in xl.sheet_names:
        df = pd.read_excel(xl, sheet_name=TICKER_REB, header=None)
        panel = extraire_societe(df, LABELS_REB)
        if not panel.empty:
            panel = panel.reset_index()
            panel.insert(0, "secteur", "Mines")
            panel.insert(0, "ticker", TICKER_REB)
            panel["impot_actuel"] = np.nan
            panel["impot_differe"] = np.nan
            panel["ebitda"] = np.nan
            toutes_les_lignes.append(panel)
        else:
            print("ATTENTION : aucune donnee exploitable extraite pour REB.")

    panel_final = pd.concat(toutes_les_lignes, ignore_index=True, sort=False)

    colonnes_ordre = [
        "ticker", "secteur", "annee", "chiffre_affaires", "ebitda",
        "ebit", "resultat_avant_impots", "resultat_net", "charge_impot_totale",
        "impot_actuel", "impot_differe", "total_actif", "total_dettes",
        "dettes_financieres", "tresorerie_equivalents",
        "capitaux_propres", "capitaux_propres_avec_minoritaires", "immobilisations_corporelles",
    ]
    for col in colonnes_ordre:
        if col not in panel_final.columns:
            panel_final[col] = np.nan
    panel_final = panel_final[colonnes_ordre].sort_values(["ticker", "annee"])

    couverture = (
        panel_final.drop(columns=["annee"])
        .groupby("ticker")
        .apply(lambda g: g.notna().sum(), include_groups=False)
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        panel_final.to_excel(writer, sheet_name="Panel", index=False)
        couverture.to_excel(writer, sheet_name="Couverture par societe")

    print(f"{len(panel_final)} lignes societe-annee extraites, {panel_final['ticker'].nunique()} societes.")
    print("\nCouverture (nb d'annees non-nulles par variable) :")
    print(couverture.to_string())
    print(f"\nCree : {OUTPUT}")


if __name__ == "__main__":
    main()
