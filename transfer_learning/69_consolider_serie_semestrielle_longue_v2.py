"""Consolide la série IS national juin/décembre 2006-2025 (version 2).

Différence avec v1 : intègre une nouvelle source de priorité 2, directement
tirée des bulletins TGR primaires (PDF) fournis par l'utilisatrice pour
2006-2016 -- dépouillés un par un, table RECETTES ORDINAIRES, ligne "Impôt
sur les Sociétés". Ce ne sont plus des valeurs à vérifier : ce sont les
bulletins eux-mêmes.

Point méthodologique important découvert en dépouillant ces bulletins : les
chiffres TGR d'une même année-mois diffèrent parfois entre le bulletin de
l'année elle-même ("Statistiques", valeur publiée à l'époque) et un bulletin
ultérieur qui la reprend en comparatif ("Comptabilité", valeur révisée). La
série déjà en place pour 2017-2025 (is_tgr_mensuel_valide_v1.csv) utilise
la version "Comptabilité" d'un bulletin ultérieur. Les nouvelles valeurs
2006-2016 sont la version "Statistiques" d'origine. C'est la même
distinction déjà documentée dans le projet (ex. écart Statistiques/
Comptabilité pour 2016 dans le bulletin de décembre 2017), pas une erreur.

Priorité de fusion, décidée avant de comparer :
1. is_tgr_mensuel_valide_v1.csv (2017-2025, brut = net + restitutions,
   sourcé avec URL).
2. is_tgr_bulletins_2006_2017_fournis_v1.csv (2006-2016, net tel que publié
   dans le bulletin d'origine, sourcé directement depuis les PDF fournis).
3. is_tgr_mensuel_2007_2016_candidat.csv, sous-ensemble valide_tableau/brut
   (recherché indépendamment par agent -- sert de recoupement, pas de
   source si la priorité 2 couvre déjà l'année-mois).
4. is .xlsx (collecte manuelle, comble les seuls trous restants :
   juin-2007, juin-2009, juin-2011).
"""

from pathlib import Path

import pandas as pd

SOURCE_URL = Path("data/input/is_tgr_mensuel_valide_v1.csv")
SOURCE_BULLETINS = Path("data/input/is_tgr_bulletins_2006_2017_fournis_v1.csv")
SOURCE_CANDIDAT = Path("data/input/is_tgr_mensuel_2007_2016_candidat.csv")
SOURCE_MANUELLE = Path(__file__).resolve().parent.parent / "data" / "input" / "is .xlsx"
OUTPUT = Path("data/output/is_semestriel_consolide_2006_2025_v2.xlsx")


def main() -> None:
    sourced_1 = pd.read_csv(SOURCE_URL, encoding="utf-8-sig")
    sourced_1 = sourced_1[["annee", "mois", "is_cumule_brut_mdh", "source_url", "preuve", "statut"]].copy()
    sourced_1["niveau_confiance"] = "1_url_bulletin_brut"

    bulletins = pd.read_csv(SOURCE_BULLETINS, encoding="utf-8-sig")
    sourced_2 = bulletins.rename(columns={
        "is_cumule_net_mdh": "is_cumule_brut_mdh",
        "source_bulletin": "source_url",
    })[["annee", "mois", "is_cumule_brut_mdh", "source_url", "preuve", "statut"]].copy()
    sourced_2["niveau_confiance"] = "2_bulletin_pdf_fourni_net"
    deja_1 = set(zip(sourced_1["annee"], sourced_1["mois"]))
    sourced_2 = sourced_2.loc[~sourced_2.apply(lambda r: (r["annee"], r["mois"]) in deja_1, axis=1)]

    candidat = pd.read_csv(SOURCE_CANDIDAT, encoding="utf-8-sig")
    est_brut = candidat.get("type_montant", pd.Series("brut", index=candidat.index)).fillna("brut").eq("brut")
    sourced_3 = candidat.loc[candidat["statut"].eq("valide_tableau") & est_brut].copy()
    sourced_3 = sourced_3[["annee", "mois", "is_cumule_brut_mdh", "source_url", "preuve", "statut"]]
    sourced_3["niveau_confiance"] = "3_recherche_agent"
    deja_12 = deja_1 | set(zip(sourced_2["annee"], sourced_2["mois"]))
    sourced_3 = sourced_3.loc[~sourced_3.apply(lambda r: (r["annee"], r["mois"]) in deja_12, axis=1)]

    sourced = pd.concat([sourced_1, sourced_2, sourced_3], ignore_index=True)

    manual_raw = pd.read_excel(SOURCE_MANUELLE, header=None, names=["date", "valeur"])
    manual_raw["date"] = pd.to_datetime(manual_raw["date"])
    manual_raw["annee"] = manual_raw["date"].dt.year
    manual_raw["mois"] = manual_raw["date"].dt.month
    manual_raw["is_cumule_brut_mdh"] = (
        manual_raw["valeur"].astype(str).str.replace(" MMDH", "", regex=False)
        .str.replace(",", "", regex=False).astype(float)
    )
    manual = manual_raw[["annee", "mois", "is_cumule_brut_mdh"]].copy()
    manual["source_url"] = "Collecte manuelle (site TGR), sans URL archivée par ligne"
    manual["preuve"] = "Consultée par l'utilisatrice directement sur tgr.gov.ma"
    manual["statut"] = "collecte_manuelle_non_archivee"
    manual["niveau_confiance"] = "4_collecte_manuelle"

    merged = sourced.merge(
        manual, on=["annee", "mois"], how="outer", suffixes=("_source", "_manuel")
    )

    rows = []
    for _, row in merged.iterrows():
        has_source = pd.notna(row.get("is_cumule_brut_mdh_source"))
        has_manuel = pd.notna(row.get("is_cumule_brut_mdh_manuel"))

        if has_source:
            retenue = row["is_cumule_brut_mdh_source"]
            statut = row["statut_source"]
            source_url = row["source_url_source"]
            preuve = row["preuve_source"]
            niveau = row["niveau_confiance_source"]
            ecart_vs_manuel = (
                round(row["is_cumule_brut_mdh_manuel"] - retenue, 1) if has_manuel else None
            )
        else:
            retenue = row["is_cumule_brut_mdh_manuel"]
            statut = row["statut_manuel"]
            source_url = row["source_url_manuel"]
            preuve = row["preuve_manuel"]
            niveau = row["niveau_confiance_manuel"]
            ecart_vs_manuel = None

        rows.append(
            {
                "annee": int(row["annee"]),
                "mois": int(row["mois"]),
                "is_cumule_mdh": retenue,
                "niveau_confiance": niveau,
                "statut": statut,
                "source": source_url,
                "preuve": preuve,
                "ecart_vs_manuel_mdh": ecart_vs_manuel,
            }
        )

    consolidated = pd.DataFrame(rows).sort_values(["annee", "mois"]).reset_index(drop=True)

    audit = pd.DataFrame(
        {
            "indicateur": [
                "Observations totales (juin+décembre)",
                "Niveau 1 : bulletin sourcé avec URL (2017-2025, brut)",
                "Niveau 2 : bulletin PDF fourni par l'utilisatrice (2006-2016, net)",
                "Niveau 3 : recherche agent indépendante",
                "Niveau 4 : collecte manuelle sans archive",
                "Observations décembre disponibles 2006-2025 (base annuelle)",
            ],
            "valeur": [
                len(consolidated),
                (consolidated["niveau_confiance"] == "1_url_bulletin_brut").sum(),
                (consolidated["niveau_confiance"] == "2_bulletin_pdf_fourni_net").sum(),
                (consolidated["niveau_confiance"] == "3_recherche_agent").sum(),
                (consolidated["niveau_confiance"] == "4_collecte_manuelle").sum(),
                consolidated.loc[consolidated["mois"].eq(12) & consolidated["annee"].between(2006, 2025)].shape[0],
            ],
        }
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        consolidated.to_excel(writer, sheet_name="Serie consolidee", index=False)

    print(audit.to_string(index=False))
    print("\nSérie décembre (base annuelle) :")
    print(consolidated.loc[consolidated["mois"].eq(12), ["annee", "is_cumule_mdh", "niveau_confiance"]].to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
