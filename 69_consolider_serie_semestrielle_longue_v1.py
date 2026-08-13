"""Consolide la série IS national juin/décembre 2006-2025.

Fusionne trois sources, par ordre de priorité décroissant décidé avant
comparaison :
1. is_tgr_mensuel_valide_v1.csv : bulletins TGR archivés avec URL exacte
   (2017-2025 + juin 2026).
2. is_tgr_mensuel_2007_2016_candidat.csv, sous-ensemble statut="valide_tableau"
   uniquement (2011, 2012, 2015, 2016) : bulletins TGR retrouvés et vérifiés
   par recherche menée dans ce projet, avec URL. Les lignes "candidat_..."
   (reconstruction CESE, incohérente sur 2006 -- écart 2,5% vs valeur connue)
   et les lignes "net" (DGI 2013-2014, ambiguïté brut/net non résolue) sont
   explicitement exclues de cette fusion.
3. is .xlsx : collecte manuelle de l'utilisatrice sur le site TGR (2006-2025),
   sans URL conservée par ligne -- comble les années sans aucune source 1/2.

Règle de fusion : en cas de conflit entre sources disponibles pour une même
année-mois, la source de priorité la plus haute est retenue et l'écart est
documenté -- pas de choix arbitraire. Le statut "collecte_manuelle_non_archivee"
signale l'absence de citation vérifiable, cohérent avec le traitement déjà
appliqué aux données moins sourcées ailleurs dans le projet
(is_national_serie_macro_v1.csv).
"""

from pathlib import Path

import pandas as pd

SOURCE_URL = Path("data/input/is_tgr_mensuel_valide_v1.csv")
SOURCE_CANDIDAT = Path("data/input/is_tgr_mensuel_2007_2016_candidat.csv")
SOURCE_MANUELLE = Path("is .xlsx")
OUTPUT = Path("data/output/is_semestriel_consolide_2006_2025_v1.xlsx")


def main() -> None:
    sourced_1 = pd.read_csv(SOURCE_URL, encoding="utf-8-sig")
    sourced_1 = sourced_1[["annee", "mois", "is_cumule_brut_mdh", "source_url", "preuve", "statut"]].copy()

    candidat = pd.read_csv(SOURCE_CANDIDAT, encoding="utf-8-sig")
    # "valide_tableau" seul ne suffit pas à exclure les lignes DGI 2013-2014
    # (net, ambiguïté brut/net non résolue) -- il faut aussi exclure sur
    # type_montant.
    est_brut = candidat.get("type_montant", pd.Series("brut", index=candidat.index)).fillna("brut").eq("brut")
    sourced_2 = candidat.loc[candidat["statut"].eq("valide_tableau") & est_brut].copy()
    sourced_2 = sourced_2[["annee", "mois", "is_cumule_brut_mdh", "source_url", "preuve", "statut"]]

    # Priorité 1 > 2 : ne garder de sourced_2 que ce qui n'existe pas déjà en 1.
    deja_couvert = set(zip(sourced_1["annee"], sourced_1["mois"]))
    sourced_2 = sourced_2.loc[
        ~sourced_2.apply(lambda r: (r["annee"], r["mois"]) in deja_couvert, axis=1)
    ]

    sourced = pd.concat([sourced_1, sourced_2], ignore_index=True)

    manual_raw = pd.read_excel(SOURCE_MANUELLE, header=None, names=["date", "valeur"])
    manual_raw["date"] = pd.to_datetime(manual_raw["date"])
    manual_raw["annee"] = manual_raw["date"].dt.year
    manual_raw["mois"] = manual_raw["date"].dt.month
    manual_raw["is_cumule_brut_mdh"] = (
        manual_raw["valeur"].astype(str).str.replace(" MMDH", "", regex=False)
        .str.replace(",", "", regex=False).astype(float)
    )
    # Note : l'étiquette "MMDH" du fichier manuel est trompeuse -- la valeur
    # numérique elle-même est déjà en MDH (94 791 pour déc-2025, identique à
    # is_cumule_brut_mdh=94791 dans la source sourcée), pas en milliards.
    manual = manual_raw[["annee", "mois", "is_cumule_brut_mdh"]].copy()
    manual["source_url"] = "Collecte manuelle (site TGR), sans URL archivée par ligne"
    manual["preuve"] = "Consultée par l'utilisatrice directement sur tgr.gov.ma"
    manual["statut"] = "collecte_manuelle_non_archivee"

    merged = sourced.merge(
        manual, on=["annee", "mois"], how="outer", suffixes=("_url", "_manuel")
    )

    rows = []
    for _, row in merged.iterrows():
        has_url = pd.notna(row.get("is_cumule_brut_mdh_url"))
        has_manuel = pd.notna(row.get("is_cumule_brut_mdh_manuel"))

        if has_url:
            retenue = row["is_cumule_brut_mdh_url"]
            statut = row["statut_url"]
            source_url = row["source_url_url"]
            preuve = row["preuve_url"]
            conflit = (
                has_manuel
                and abs(row["is_cumule_brut_mdh_manuel"] - retenue) > 1
            )
            ecart_manuel_mdh = (
                round(row["is_cumule_brut_mdh_manuel"] - retenue, 1) if has_manuel else None
            )
        else:
            retenue = row["is_cumule_brut_mdh_manuel"]
            statut = row["statut_manuel"]
            source_url = row["source_url_manuel"]
            preuve = row["preuve_manuel"]
            conflit = False
            ecart_manuel_mdh = None

        rows.append(
            {
                "annee": int(row["annee"]),
                "mois": int(row["mois"]),
                "is_cumule_brut_mdh": retenue,
                "statut": statut,
                "source_url": source_url,
                "preuve": preuve,
                "conflit_source_manuelle": conflit,
                "ecart_vs_manuel_mdh": ecart_manuel_mdh,
            }
        )

    consolidated = pd.DataFrame(rows).sort_values(["annee", "mois"]).reset_index(drop=True)

    audit = pd.DataFrame(
        {
            "indicateur": [
                "Observations totales (juin+décembre)",
                "Sourcées avec URL de bulletin",
                "Issues de la collecte manuelle uniquement (sans URL)",
                "Conflits détectés entre les deux sources",
                "Années juin+décembre toutes deux disponibles",
            ],
            "valeur": [
                len(consolidated),
                (consolidated["statut"] != "collecte_manuelle_non_archivee").sum(),
                (consolidated["statut"] == "collecte_manuelle_non_archivee").sum(),
                int(consolidated["conflit_source_manuelle"].sum()),
                consolidated.groupby("annee")["mois"].nunique().eq(2).sum(),
            ],
        }
    )

    conflits = consolidated.loc[consolidated["conflit_source_manuelle"]]

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        audit.to_excel(writer, sheet_name="Audit", index=False)
        consolidated.to_excel(writer, sheet_name="Serie consolidee", index=False)
        conflits.to_excel(writer, sheet_name="Conflits", index=False)

    print(audit.to_string(index=False))
    print("\nConflits détectés (valeur retenue = celle avec URL) :")
    print(conflits[["annee", "mois", "is_cumule_brut_mdh", "ecart_vs_manuel_mdh"]].to_string(index=False))
    print(f"\nCréé : {OUTPUT}")


if __name__ == "__main__":
    main()
