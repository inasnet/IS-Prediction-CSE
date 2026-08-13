"""Regroupement thématique des scripts de travail du projet.

IMPORTANT
---------
Les codes historiques n'ont pas été supprimés : leur contenu original est
conservé dans ``SCRIPTS``. Cette organisation évite d'avoir plus de cent
fichiers à la racine tout en maintenant la traçabilité et la reproductibilité.

Utilisation :
    python 13_collecte_et_integration_2024_2025.py --list
    python 13_collecte_et_integration_2024_2025.py NOM_DU_SCRIPT_SANS_EXTENSION

L'exécution se fait depuis la racine du projet afin de conserver les chemins
de fichiers attendus par les programmes historiques.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent

# Chaque valeur contient, sans modification, le code source de l'ancien script.
SCRIPTS = {
    '56_telecharger_rapports_2025_lot_17.py': '"""Télécharger le premier lot confirmé de rapports annuels 2025 depuis l\'AMMC."""\n\nfrom pathlib import Path\nimport time\nfrom urllib.request import Request, urlopen\n\nimport pandas as pd\n\n\nDEST = Path("data/reports_2025_extension")\nMANIFEST = Path("data/output/manifeste_rapports_2025_extension.xlsx")\n\nREPORTS = [\n    ("Dari Couspate", "https://www.ammc.ma/sites/default/files/Dari_Couspate_2025_1.pdf", "dari_couspate_rfa_2025.pdf"),\n    ("Sonasid", "https://www.ammc.ma/sites/default/files/Sonasid_RFA_2025.pdf", "sonasid_rfa_2025.pdf"),\n    ("SRM", "https://www.ammc.ma/sites/default/files/SRM_RFA_2025.pdf", "srm_rfa_2025.pdf"),\n    ("Involys", "https://www.ammc.ma/sites/default/files/Involys_RFA_2025.pdf", "involys_rfa_2025.pdf"),\n    ("Promopharm", "https://www.ammc.ma/sites/default/files/Promopharm_RFA_2025.pdf", "promopharm_rfa_2025.pdf"),\n    (\n        "TotalEnergies Marketing Maroc",\n        "https://www.ammc.ma/sites/default/files/TEMM%20-%20Rapport%20Financier%20Annuel%202025_VDEF.pdf",\n        "totalenergies_marketing_maroc_rfa_2025.pdf",\n    ),\n]\n\n\ndef main():\n    DEST.mkdir(parents=True, exist_ok=True)\n    rows = []\n    for company, url, filename in REPORTS:\n        target = DEST / filename\n        status = "déjà présent"\n        error = ""\n        try:\n            if not target.exists() or target.stat().st_size < 10_000:\n                content = None\n                last_error = None\n                for attempt in range(1, 4):\n                    try:\n                        request = Request(\n                            url,\n                            headers={\n                                "User-Agent": "Mozilla/5.0",\n                                "Accept": "application/pdf,*/*",\n                                "Connection": "close",\n                            },\n                        )\n                        with urlopen(request, timeout=180) as response:\n                            content = response.read()\n                        break\n                    except Exception as exc:\n                        last_error = exc\n                        time.sleep(3 * attempt)\n                if content is None:\n                    raise last_error\n                if not content.startswith(b"%PDF"):\n                    raise ValueError("La réponse reçue n\'est pas un PDF")\n                target.write_bytes(content)\n                status = "téléchargé"\n                time.sleep(2)\n            size = target.stat().st_size\n        except Exception as exc:\n            status = "échec"\n            error = str(exc)\n            size = target.stat().st_size if target.exists() else 0\n        rows.append({\n            "societe": company,\n            "annee": 2025,\n            "type_document": "Rapport financier annuel",\n            "url_ammc": url,\n            "fichier_local": str(target),\n            "taille_octets": size,\n            "statut_telechargement": status,\n            "erreur": error,\n        })\n        print(f"{company}: {status} ({size:,} octets)")\n\n    manifest = pd.DataFrame(rows)\n    with pd.ExcelWriter(MANIFEST, engine="openpyxl") as writer:\n        manifest.to_excel(writer, sheet_name="Rapports confirmes", index=False)\n    print(f"Manifeste : {MANIFEST.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '57_preparer_controle_visuel_rapports_2025.py': '"""Rendre les pages scannées d\'Involys et Promopharm pour contrôle visuel."""\n\nfrom pathlib import Path\n\nimport fitz\nfrom PIL import Image, ImageOps, ImageDraw\n\n\nSOURCE = Path("data/reports_2025_extension")\nDEST = Path("data/output/review_2025")\nSELECTIONS = {\n    "involys": ("involys_rfa_2025.pdf", range(25, 40)),\n    "promopharm": ("promopharm_rfa_2025.pdf", range(5, 17)),\n}\n\n\ndef main():\n    DEST.mkdir(parents=True, exist_ok=True)\n    for company, (filename, pages) in SELECTIONS.items():\n        doc = fitz.open(SOURCE / filename)\n        thumbs = []\n        for page_number in pages:\n            page = doc[page_number - 1]\n            pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)\n            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)\n            page_file = DEST / f"{company}_page_{page_number:03d}.png"\n            image.save(page_file)\n\n            thumb = image.copy()\n            thumb.thumbnail((650, 900))\n            canvas = Image.new("RGB", (680, 950), "white")\n            canvas.paste(thumb, ((680 - thumb.width) // 2, 40))\n            draw = ImageDraw.Draw(canvas)\n            draw.text((15, 12), f"{company.upper()} — page PDF {page_number}", fill="black")\n            thumbs.append(canvas)\n\n        columns = 3\n        rows = (len(thumbs) + columns - 1) // columns\n        contact = Image.new("RGB", (680 * columns, 950 * rows), "#dddddd")\n        for index, thumb in enumerate(thumbs):\n            x = (index % columns) * 680\n            y = (index // columns) * 950\n            contact.paste(ImageOps.expand(thumb, border=2, fill="black"), (x, y))\n        contact.save(DEST / f"{company}_planches_pages_financieres.png")\n        print(f"{company}: {len(thumbs)} pages rendues")\n\n\nif __name__ == "__main__":\n    main()\n',
    '58_valider_extraction_5_rapports_2025.py': '"""Enregistrer les variables 2025 contrôlées dans cinq rapports annuels.\n\nLes montants sont en dirhams. Une cellule reste vide lorsque la valeur n\'est\npas explicitement lisible dans les états contrôlés; aucune imputation n\'est\neffectuée à cette étape.\n"""\n\nfrom pathlib import Path\n\nimport pandas as pd\nfrom openpyxl import load_workbook\nfrom openpyxl.styles import Alignment, Font, PatternFill\nfrom openpyxl.utils import get_column_letter\n\n\nOUTPUT = Path("data/output/extraction_validee_5_rapports_2025.xlsx")\n\nROWS = [\n    {\n        "societe": "Dari couspate",\n        "annee": 2025,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 814_205_707.40,\n        "ebit": 76_439_847.13,\n        "resultat_financier": 2_481_912.02,\n        "resultat_avant_impot": 76_593_839.67,\n        "is_mad": 20_084_584.00,\n        "resultat_net": 56_509_255.67,\n        "total_actif": 689_819_897.57,\n        "capitaux_propres": 374_351_492.96,\n        "total_dettes": 315_468_404.61,\n        "dettes_financieres": 0.0,\n        "tresorerie_equivalents": 38_395_809.88,\n        "ebitda": pd.NA,\n        "immobilisations_corporelles": 75_029_642.37,\n        "impot_differe": pd.NA,\n        "page_source": "PDF p.1",\n        "preuve": "CPC et bilan sociaux; IS explicite",\n    },\n    {\n        "societe": "SRM",\n        "annee": 2025,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 393_652_383.84,\n        "ebit": 20_910_860.78,\n        "resultat_financier": -3_224_277.72,\n        "resultat_avant_impot": 15_732_947.42,\n        "is_mad": 3_666_731.00,\n        "resultat_net": 12_066_216.42,\n        "total_actif": 411_765_840.29,\n        "capitaux_propres": 177_784_941.01,\n        "total_dettes": 233_980_899.28,\n        "dettes_financieres": 5_164_695.09,\n        "tresorerie_equivalents": pd.NA,\n        "ebitda": 24_114_531.40,\n        "immobilisations_corporelles": pd.NA,\n        "impot_differe": pd.NA,\n        "page_source": "PDF p.103-105 et 131",\n        "preuve": "Bilan, CPC, ESG et tableau triennal sociaux",\n    },\n    {\n        "societe": "Sonasid",\n        "annee": 2025,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 6_224_203_545.87,\n        "ebit": 396_382_127.83,\n        "resultat_financier": -1_966_077.66,\n        "resultat_avant_impot": 417_099_109.66,\n        "is_mad": 156_597_905.35,\n        "resultat_net": 260_501_204.31,\n        "total_actif": 4_408_281_533.10,\n        "capitaux_propres": 1_538_567_005.26,\n        "total_dettes": 2_869_714_527.84,\n        "dettes_financieres": 0.0,\n        "tresorerie_equivalents": 479_810_144.98,\n        "ebitda": 546_000_000.0,\n        "immobilisations_corporelles": 867_182_532.44,\n        "impot_differe": pd.NA,\n        "page_source": "PDF p.21 et 57-58",\n        "preuve": "Bilan et CPC sociaux; EBITDA social publié en MDH",\n    },\n    {\n        "societe": "Involys",\n        "annee": 2025,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 37_387_849.45,\n        "ebit": 315_064.97,\n        "resultat_financier": -469_577.73,\n        "resultat_avant_impot": 273_286.88,\n        "is_mad": 157_108.00,\n        "resultat_net": 116_178.88,\n        "total_actif": 119_873_844.98,\n        "capitaux_propres": 90_369_128.48,\n        "total_dettes": 29_504_716.50,\n        "dettes_financieres": 5_706_874.15,\n        "tresorerie_equivalents": 249_750.77,\n        "ebitda": pd.NA,\n        "immobilisations_corporelles": 670_753.44,\n        "impot_differe": pd.NA,\n        "page_source": "PDF p.27 et 32-35",\n        "preuve": "Rapport d\'audit, bilan et CPC sociaux scannés",\n    },\n    {\n        "societe": "PROMOPHARM",\n        "annee": 2025,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 979_733_874.82,\n        "ebit": 90_790_739.19,\n        "resultat_financier": 13_020_215.01,\n        "resultat_avant_impot": 98_375_645.13,\n        "is_mad": 38_461_011.00,\n        "resultat_net": 59_914_634.13,\n        "total_actif": 1_219_927_998.22,\n        "capitaux_propres": 590_840_385.99,\n        "total_dettes": 629_087_612.23,\n        "dettes_financieres": 189_965_477.88,\n        "tresorerie_equivalents": 138_187_221.29,\n        "ebitda": 120_423_768.68,\n        "immobilisations_corporelles": 395_255_069.71,\n        "impot_differe": pd.NA,\n        "page_source": "PDF p.5 et 9-12",\n        "preuve": "Opinion d\'audit, bilan, CPC et ESG sociaux scannés",\n    },\n]\n\n\ndef main():\n    data = pd.DataFrame(ROWS)\n    controls = data.assign(\n        is_calcule=data["resultat_avant_impot"] - data["resultat_net"],\n        ecart_identite_fiscale=(\n            data["is_mad"]\n            - (data["resultat_avant_impot"] - data["resultat_net"])\n        ),\n        taux_effectif_is=data["is_mad"] / data["resultat_avant_impot"],\n        equilibre_bilan=data["total_actif"]\n        - data["capitaux_propres"]\n        - data["total_dettes"],\n    )\n    summary = pd.DataFrame(\n        [\n            ["Sociétés contrôlées", len(data)],\n            ["IS 2025 explicites", int(data["is_mad"].notna().sum())],\n            [\n                "Identités RCAI - RN = IS exactes à 1 DH",\n                int(controls["ecart_identite_fiscale"].abs().le(1).sum()),\n            ],\n            ["Périmètre", "Comptes sociaux pour les cinq sociétés"],\n        ],\n        columns=["indicateur", "valeur"],\n    )\n    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:\n        data.to_excel(writer, sheet_name="Variables validees", index=False)\n        controls.to_excel(writer, sheet_name="Controles", index=False)\n        summary.to_excel(writer, sheet_name="Synthese", index=False)\n\n    wb = load_workbook(OUTPUT)\n    for ws in wb.worksheets:\n        ws.freeze_panes = "A2"\n        ws.auto_filter.ref = ws.dimensions\n        for cell in ws[1]:\n            cell.fill = PatternFill("solid", fgColor="1F4E78")\n            cell.font = Font(color="FFFFFF", bold=True)\n        for row in ws.iter_rows():\n            for cell in row:\n                cell.alignment = Alignment(vertical="top", wrap_text=True)\n        for cells in ws.columns:\n            letter = get_column_letter(cells[0].column)\n            ws.column_dimensions[letter].width = min(\n                45, max(12, max(len(str(c.value or "")) for c in cells) + 2)\n            )\n    wb.save(OUTPUT)\n    print(summary.to_string(index=False))\n    print("\\nContrôle fiscal :")\n    print(\n        controls[\n            ["societe", "is_mad", "is_calcule", "ecart_identite_fiscale"]\n        ].to_string(index=False)\n    )\n    print(f"\\nCréé : {OUTPUT.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '59_integrer_5_societes_2025_dans_panel.py': '"""Intégrer les cinq extractions 2025 validées dans le panel financier."""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nSOURCE_FILE = OUT / "extraction_validee_5_rapports_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_extension_5_societes_2025.xlsx"\nCONTROL_FILE = OUT / "controle_integration_5_societes_2025.xlsx"\n\nMETADATA = {\n    "Sonasid": {\n        "secteur": "Industrie métallurgique",\n        "societe_is": "Sonasid",\n    },\n    "Involys": {\n        "secteur": "Télécommunications et nouvelles technologies",\n        "societe_is": "Involys",\n    },\n}\n\nVARIABLES = [\n    "capitaux_propres",\n    "chiffre_affaires",\n    "dettes_financieres",\n    "ebit",\n    "ebitda",\n    "immobilisations_corporelles",\n    "impot_differe",\n    "resultat_avant_impot",\n    "resultat_financier",\n    "resultat_net",\n    "total_actif",\n    "total_dettes",\n    "tresorerie_equivalents",\n]\n\n\ndef main():\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    validated = pd.read_excel(SOURCE_FILE, sheet_name="Variables validees")\n    additions = []\n    controls = []\n\n    for _, value in validated.iterrows():\n        company = value["societe"]\n        history = panel[panel["societe"].eq(company)].sort_values("annee")\n        row = pd.Series({column: pd.NA for column in panel.columns})\n\n        if not history.empty:\n            last = history.iloc[-1]\n            for column in ["societe", "secteur", "societe_is"]:\n                row[column] = last[column]\n        else:\n            meta = METADATA[company]\n            row["societe"] = company\n            row["secteur"] = meta["secteur"]\n            row["societe_is"] = meta["societe_is"]\n\n        row["annee"] = 2025\n        row["type_comptes_resolu"] = value["type_comptes_resolu"]\n        for variable in VARIABLES:\n            row[variable] = value.get(variable, pd.NA)\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = int(\n            sum(pd.notna(value.get(variable)) for variable in VARIABLES)\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "contrôle rapport annuel 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = (\n            value["resultat_avant_impot"] - value["resultat_net"]\n        )\n        row["ecart_identite_fiscale"] = (\n            value["is_mad"] - row["is_implicite_mad"]\n        )\n        additions.append(row)\n        controls.append({\n            "societe": company,\n            "annee": 2025,\n            "type_comptes": value["type_comptes_resolu"],\n            "is_mad": value["is_mad"],\n            "rcai_moins_rn": row["is_implicite_mad"],\n            "ecart": row["ecart_identite_fiscale"],\n            "variables_financieres_renseignees": row[\n                "nombre_variables_prevalidees"\n            ],\n            "statut": "Intégrée",\n        })\n\n    additions = pd.DataFrame(additions)\n    keys = ["societe", "annee", "type_comptes_resolu"]\n    existing_keys = panel.set_index(keys).index\n    addition_keys = additions.set_index(keys).index\n    panel = panel[~existing_keys.isin(addition_keys)]\n    panel = pd.concat([panel, additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, data in workbook.items():\n            if sheet != "Panel provisoire":\n                data.to_excel(writer, sheet_name=sheet, index=False)\n    pd.DataFrame(controls).to_excel(CONTROL_FILE, index=False)\n\n    eligible_2025 = panel.loc[\n        panel["annee"].eq(2025) & panel["is_mad"].notna(), "societe"\n    ].nunique()\n    print(pd.DataFrame(controls).to_string(index=False))\n    print(f"\\nEntreprises avec IS 2025 dans le panel : {eligible_2025}")\n    print(f"Panel : {PANEL_FILE.resolve()}")\n    print(f"Sauvegarde : {BACKUP_FILE.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '60_telecharger_rapports_2025_restants.py': '"""Télécharger les rapports/publications 2025 des sociétés encore à compléter.\n\nChaque société possède une liste ordonnée de sources officielles. Le rapport\nfinancier annuel complet est prioritaire; une publication annuelle plus légère\nsert de secours lorsque le serveur AMMC refuse temporairement le gros fichier.\n"""\n\nfrom pathlib import Path\nimport time\nfrom urllib.request import Request, urlopen\n\nimport pandas as pd\n\n\nDEST = Path("data/reports_2025_extension")\nMANIFEST = Path("data/output/manifeste_rapports_2025_restants.xlsx")\n\nREPORTS = [\n    ("TotalEnergies Marketing Maroc", "totalenergies_marketing_maroc_rfa_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/TEMM%20-%20Rapport%20Financier%20Annuel%202025_VDEF.pdf",\n    ]),\n    ("BCP", "bcp_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/BCP_RFA_2025_compressed.pdf",\n        "https://www.ammc.ma/sites/default/files/BCP_2025_0.pdf",\n    ]),\n    ("Maroc Leasing", "maroc_leasing_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/MLE_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/MLE_2025.pdf",\n    ]),\n    ("TAQA Morocco", "taqa_morocco_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/Taqa_Morocco_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/Taqa_Morocco_2025.pdf",\n    ]),\n    ("Akdital", "akdital_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/Akdital_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/Akdital_2025.pdf",\n    ]),\n    ("Aradei Capital", "aradei_capital_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/Aradei_Capital_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/Aradei_Capital_2025.pdf",\n    ]),\n    ("AFMA", "afma_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/AFMA_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/AFMA_2025_0.pdf",\n    ]),\n    ("Jet Contractors", "jet_contractors_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/Jet_Contractors_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/Jet_Contractors_2025.pdf",\n    ]),\n    ("S2M", "s2m_2025.pdf", [\n        "https://www.ammc.ma/sites/default/files/S2M_RFA_2025.pdf",\n        "https://www.ammc.ma/sites/default/files/S2M_2025.pdf",\n    ]),\n]\n\n\ndef download_pdf(url):\n    """Retourner le PDF téléchargé, avec trois tentatives espacées."""\n    last_error = None\n    for attempt in range(1, 4):\n        try:\n            request = Request(url, headers={\n                "User-Agent": "Mozilla/5.0",\n                "Accept": "application/pdf,*/*",\n                "Connection": "close",\n            })\n            with urlopen(request, timeout=180) as response:\n                content = response.read()\n            if not content.startswith(b"%PDF"):\n                raise ValueError("réponse reçue non PDF")\n            return content\n        except Exception as exc:\n            last_error = exc\n            time.sleep(3 * attempt)\n    raise last_error\n\n\ndef main():\n    DEST.mkdir(parents=True, exist_ok=True)\n    rows = []\n    for company, filename, urls in REPORTS:\n        target = DEST / filename\n        status, used_url, error = "déjà présent", "", ""\n        if not target.exists() or target.stat().st_size < 10_000:\n            status = "échec"\n            errors = []\n            for url in urls:\n                try:\n                    content = download_pdf(url)\n                    target.write_bytes(content)\n                    status, used_url = "téléchargé", url\n                    break\n                except Exception as exc:\n                    errors.append(f"{url}: {exc}")\n            error = " | ".join(errors)\n        size = target.stat().st_size if target.exists() else 0\n        rows.append({\n            "societe": company,\n            "annee": 2025,\n            "fichier_local": str(target),\n            "taille_octets": size,\n            "statut_telechargement": status,\n            "url_retenue": used_url,\n            "erreur": error,\n        })\n        print(f"{company}: {status} ({size:,} octets)")\n\n    pd.DataFrame(rows).to_excel(MANIFEST, index=False)\n    print(f"Manifeste: {MANIFEST.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '61_reperer_pages_variables_2025.py': '"""Repérer dans les PDF 2025 les pages contenant les variables fiscales clés."""\n\nfrom pathlib import Path\nimport re\nimport unicodedata\n\nimport fitz\n\n\nROOT = Path("data/reports_2025_extension")\nFILES = [\n    "bcp_2025.pdf", "maroc_leasing_2025.pdf", "taqa_morocco_2025.pdf",\n    "akdital_2025.pdf", "aradei_capital_2025.pdf", "afma_2025.pdf",\n    "jet_contractors_2025.pdf", "s2m_2025.pdf",\n]\nTERMS = (\n    "impot sur les resultats", "impots sur les resultats",\n    "resultat avant impot", "resultat courant avant impots",\n    "resultat net de l exercice", "total actif",\n)\n\n\ndef normalize(text):\n    text = unicodedata.normalize("NFKD", text)\n    return "".join(c for c in text if not unicodedata.combining(c)).lower()\n\n\nfor filename in FILES:\n    path = ROOT / filename\n    doc = fitz.open(path)\n    print(f"\\n### {filename} — {len(doc)} pages")\n    hits = 0\n    for page_number, page in enumerate(doc, 1):\n        text = page.get_text("text")\n        normalized = normalize(text)\n        if any(term in normalized for term in TERMS):\n            hits += 1\n            # Conserver les lignes financières et quelques lignes voisines.\n            lines = [re.sub(r"\\s+", " ", line).strip() for line in text.splitlines()]\n            selected = []\n            for index, line in enumerate(lines):\n                if any(term in normalize(line) for term in TERMS):\n                    selected.extend(lines[max(0, index - 2): index + 4])\n            compact = " | ".join(dict.fromkeys(x for x in selected if x))\n            print(f"p.{page_number}: {compact[:1800]}")\n    if hits == 0:\n        print("Aucune occurrence textuelle: document possiblement scanné.")\n',
    '62_valider_extraction_8_rapports_2025.py': '"""Enregistrer les variables fiscales 2025 contrôlées dans huit publications.\n\nLes montants sont convertis en dirhams. Les champs non encore vérifiés restent\nvides: cette règle évite qu\'une valeur consolidée soit mélangée par erreur avec\nl\'IS issu des comptes sociaux.\n"""\n\nfrom pathlib import Path\nimport pandas as pd\n\n\nOUTPUT = Path("data/output/extraction_validee_8_rapports_2025.xlsx")\nEMPTY = pd.NA\n\nROWS = [\n    # Les états de BCP sont publiés en milliers de dirhams.\n    dict(societe="BCP", type_comptes_resolu="sociaux",\n         chiffre_affaires=11_076_351_000, resultat_avant_impot=5_450_452_000,\n         is_mad=2_167_546_000, resultat_net=3_282_906_000,\n         total_actif=372_904_872_000, capitaux_propres=34_486_059_000,\n         immobilisations_corporelles=2_728_346_000,\n         page_source="p.32 et 39", preuve="CPC, bilan et passage fiscal sociaux"),\n    # Le rapport de Maroc Leasing présente ses tableaux en millions de dirhams.\n    dict(societe="Maroc Leasing", type_comptes_resolu="sociaux",\n         resultat_avant_impot=192_281_000, is_mad=84_986_000,\n         resultat_net=107_295_000, page_source="p.40",\n         preuve="CPC social; identité fiscale exacte"),\n    # Les valeurs sociales de TAQA sont exprimées directement en dirhams.\n    dict(societe="TAQA MOROCCO", type_comptes_resolu="sociaux",\n         resultat_avant_impot=1_183_967_232.07, is_mad=232_518_075,\n         resultat_net=951_449_157.07, page_source="p.9",\n         preuve="CPC social; identité fiscale exacte"),\n    dict(societe="AKDITAL", type_comptes_resolu="sociaux",\n         resultat_avant_impot=370_702_249, is_mad=5_677_576,\n         resultat_net=365_024_673, page_source="p.3",\n         preuve="CPC social; identité fiscale exacte"),\n    dict(societe="ARADEI Capital", type_comptes_resolu="sociaux",\n         resultat_avant_impot=89_076_420.20, is_mad=13_486_621.63,\n         resultat_net=75_589_798.57, page_source="p.4",\n         preuve="CPC social; identité fiscale exacte"),\n    # La publication AFMA est en milliers de dirhams.\n    dict(societe="AFMA", type_comptes_resolu="sociaux",\n         resultat_avant_impot=83_022_000, is_mad=18_592_000,\n         resultat_net=64_430_000, page_source="p.2",\n         preuve="CPC social; identité fiscale exacte"),\n    dict(societe="JALU (JET CONTRACTORS)", type_comptes_resolu="sociaux",\n         resultat_avant_impot=238_956_471.42, is_mad=98_994_137.95,\n         resultat_net=139_962_333.47, total_actif=5_646_901_866.67,\n         page_source="p.1", preuve="Bilan et CPC sociaux"),\n    dict(societe="S2M", type_comptes_resolu="sociaux",\n         chiffre_affaires=366_496_287.39, ebit=56_508_758.03,\n         resultat_financier=16_852_591.88,\n         resultat_avant_impot=43_543_851.94, is_mad=9_402_207.74,\n         resultat_net=34_141_644.20, total_actif=297_032_298.41,\n         capitaux_propres=134_023_110.29, total_dettes=163_009_188.12,\n         dettes_financieres=168_546.12,\n         immobilisations_corporelles=20_139_757.13,\n         page_source="p.17-18", preuve="Bilan, CPC et ESG sociaux"),\n]\n\nVARIABLES = [\n    "chiffre_affaires", "ebit", "resultat_financier",\n    "resultat_avant_impot", "resultat_net", "total_actif",\n    "capitaux_propres", "total_dettes", "dettes_financieres",\n    "tresorerie_equivalents", "ebitda", "immobilisations_corporelles",\n    "impot_differe",\n]\n\n\ndef main():\n    data = pd.DataFrame(ROWS)\n    data.insert(1, "annee", 2025)\n    for variable in VARIABLES:\n        if variable not in data:\n            data[variable] = EMPTY\n    # Contrôler numériquement la cohérence de la charge d\'IS publiée.\n    data["is_calcule"] = data["resultat_avant_impot"] - data["resultat_net"]\n    data["ecart_identite_fiscale"] = data["is_mad"] - data["is_calcule"]\n    data["taux_effectif_is"] = data["is_mad"] / data["resultat_avant_impot"]\n    summary = pd.DataFrame({\n        "indicateur": ["Sociétés contrôlées", "IS explicites",\n                       "Identités fiscales exactes à 1 DH"],\n        "valeur": [len(data), data["is_mad"].notna().sum(),\n                   data["ecart_identite_fiscale"].abs().le(1).sum()],\n    })\n    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:\n        data.to_excel(writer, sheet_name="Variables validees", index=False)\n        summary.to_excel(writer, sheet_name="Synthese", index=False)\n    print(summary.to_string(index=False))\n    print(data[["societe", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n    print(f"Créé: {OUTPUT.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '63_integrer_8_societes_2025_dans_panel.py': '"""Ajouter au panel les huit observations sociales 2025 nouvellement validées."""\n\nfrom pathlib import Path\nimport shutil\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nSOURCE_FILE = OUT / "extraction_validee_8_rapports_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_extension_8_societes_2025.xlsx"\nCONTROL_FILE = OUT / "controle_integration_8_societes_2025.xlsx"\n\nSECTORS = {\n    "BCP": "Banques",\n    "Maroc Leasing": "Sociétés de financement",\n    "TAQA MOROCCO": "Electricité",\n    "AKDITAL": "Santé",\n    "ARADEI Capital": "Sociétés immobilières",\n    "AFMA": "Assurances et courtage",\n    "JALU (JET CONTRACTORS)": "Bâtiment et matériaux de construction",\n    "S2M": "Télécommunications et nouvelles technologies",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    workbook = {sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n                for sheet in pd.ExcelFile(PANEL_FILE).sheet_names}\n    panel = workbook["Panel provisoire"].copy()\n    validated = pd.read_excel(SOURCE_FILE, sheet_name="Variables validees")\n    additions, controls = [], []\n\n    for _, value in validated.iterrows():\n        company = value["societe"]\n        history = panel[panel["societe"].eq(company)].sort_values("annee")\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        row["societe"] = company\n        row["societe_is"] = company\n        row["secteur"] = (history.iloc[-1]["secteur"] if not history.empty\n                          else SECTORS[company])\n        row["annee"] = 2025\n        row["type_comptes_resolu"] = "sociaux"\n        for variable in VARIABLES:\n            row[variable] = value.get(variable, pd.NA)\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value.get(variable)) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "contrôle publication annuelle 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n        controls.append({\n            "societe": company, "is_2025": value["is_mad"],\n            "ecart_identite": value["ecart_identite_fiscale"],\n            "variables_renseignees": row["nombre_variables_prevalidees"],\n        })\n\n    additions = pd.DataFrame(additions)\n    new_keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in new_keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n    pd.DataFrame(controls).to_excel(CONTROL_FILE, index=False)\n    count = panel.loc[panel["annee"].eq(2025) & panel["is_mad"].notna(),\n                      "societe"].nunique()\n    print(pd.DataFrame(controls).to_string(index=False))\n    print(f"Entreprises avec IS 2025 dans le panel: {count}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '64_rapprocher_80_valeurs_officielles_2025.py': '"""Rapprocher les 80 valeurs du résumé annuel 2025 avec le panel financier.\n\nLa liste provient du « Résumé annuel – Bourse de Casablanca – 31/12/2025 ».\nLe rapprochement tient compte des abréviations et anciens noms utilisés dans\nla base d\'IS. Les correspondances incertaines restent visibles pour contrôle.\n"""\n\nfrom pathlib import Path\nimport re\nimport unicodedata\nfrom difflib import SequenceMatcher\n\nimport pandas as pd\n\n\nPANEL_FILE = Path("data/output/diagnostic_panel_is_financier.xlsx")\nOUTPUT = Path("data/output/rapprochement_80_valeurs_officielles_2025.xlsx")\n\nOFFICIAL = [\n    "AFMA", "AFRIC INDUSTRIES SA", "AFRIQUIA GAZ", "AGMA", "AKDITAL",\n    "ALLIANCES", "ALUMINIUM DU MAROC", "ARADEI CAPITAL", "ATLANTASANAD",\n    "ATTIJARIWAFA BANK", "AUTO HALL", "AUTO NEJMA", "BALIMA",\n    "BANK OF AFRICA", "BCP", "BMCI", "CARTIER SAADA", "CASH PLUS S.A",\n    "CDM", "CFG BANK", "CIH", "CIMENTS DU MAROC", "CMGP GROUP", "COLORADO",\n    "COSUMAR", "CTM", "DARI COUSPATE", "DELATTRE LEVIVIER MAROC",\n    "DELTA HOLDING", "DIAC SALAF", "DISTY TECHNOLOGIES", "DISWAY",\n    "DOUJA PROM ADDOHA", "ENNAKL", "EQDOM", "FENIE BROSSETTE", "HPS",\n    "IB MAROC.COM", "IMMORENTE INVEST", "INVOLYS", "ITISSALAT AL-MAGHRIB",\n    "JET CONTRACTORS", "LABEL VIE", "LAFARGEHOLCIM MAROC", "LESIEUR CRISTAL",\n    "M2M GROUP", "MAGHREBAIL", "MAGHREB OXYGENE", "MANAGEM", "MAROC LEASING",\n    "MED PAPER", "MICRODATA", "MINIERE TOUISSIT", "MUTANDIS SCA", "OULMES",\n    "PROMOPHARM S.A.", "REALISATIONS MECANIQUES", "REBAB COMPANY",\n    "RESIDENCES DAR SAADA", "RISMA", "SALAFIN", "SAMIR", "SANLAM MAROC",\n    "SGTM S.A", "SMI", "S.M MONETIQUE", "SNEP",\n    "SOCIETE DES BOISSONS DU MAROC", "SODEP-MARSA MAROC", "SONASID",\n    "SOTHEMA", "STOKVIS NORD AFRIQUE", "STROC INDUSTRIE", "TAQA MOROCCO",\n    "TGCC S.A", "TOTALENERGIES MARKETING MAROC", "UNIMER", "VICENNE",\n    "WAFA ASSURANCE", "ZELLIDJA S.A",\n]\n\nALIASES = {\n    "ATLANTASANAD": "Atlanta",\n    "BANK OF AFRICA": "BMCE BANK",\n    "CDM": "Crédit du Maroc",\n    "CFG BANK": "CFG",\n    "DISTY TECHNOLOGIES": "DISTY RFA",\n    "DOUJA PROM ADDOHA": "Addoha",\n    "ITISSALAT AL-MAGHRIB": "MarocTelecom",\n    "JET CONTRACTORS": "JALU (JET CONTRACTORS)",\n    "LAFARGEHOLCIM MAROC": "Holcim",\n    "M2M GROUP": "M2M",\n    "MED PAPER": "Papelera de Tetuan",\n    "REALISATIONS MECANIQUES": "SRM",\n    "RESIDENCES DAR SAADA": "RES DAR SAADA",\n    "SANLAM MAROC": "CNIA SAADA",\n    "S.M MONETIQUE": "S2M",\n    "SOCIETE DES BOISSONS DU MAROC": "Brasseries du Maroc",\n    "SODEP-MARSA MAROC": "SODEP-Marsa Maroc",\n    "STOKVIS NORD AFRIQUE": "STOKVIS",\n    "TOTALENERGIES MARKETING MAROC": "TOTAL MAROC",\n    "PROMOPHARM S.A.": "PROMOPHARM",\n    "ZELLIDJA S.A": "Zellidja",\n}\n\n\ndef norm(value):\n    """Normaliser un nom sans supprimer l\'information du fichier de sortie."""\n    value = unicodedata.normalize("NFKD", str(value))\n    value = "".join(c for c in value if not unicodedata.combining(c))\n    return re.sub(r"[^A-Z0-9]", "", value.upper())\n\n\ndef main():\n    panel = pd.read_excel(PANEL_FILE, sheet_name="Panel provisoire")\n    panel_names = sorted(panel["societe"].dropna().astype(str).unique())\n    rows = []\n\n    for official in OFFICIAL:\n        expected = ALIASES.get(official, official)\n        exact = [name for name in panel_names if norm(name) == norm(expected)]\n        if exact:\n            matched, score = exact[0], 1.0\n        else:\n            scores = [(SequenceMatcher(None, norm(expected), norm(name)).ratio(), name)\n                      for name in panel_names]\n            score, matched = max(scores)\n        company_rows = panel[panel["societe"].eq(matched)]\n        has_2025 = bool(company_rows["annee"].eq(2025).any())\n        has_is_2025 = bool((company_rows["annee"].eq(2025)\n                            & company_rows["is_mad"].notna()).any())\n\n        # Une similarité inférieure à 0,82 n\'est pas acceptée automatiquement.\n        accepted = score >= 0.82\n        status = ("IS 2025 intégré" if accepted and has_is_2025\n                  else "Présente, IS 2025 manquant" if accepted\n                  else "Absente du panel")\n        rows.append({\n            "valeur_officielle_2025": official,\n            "nom_panel_propose": matched if accepted else pd.NA,\n            "score_nom": score,\n            "observation_2025": has_2025 if accepted else False,\n            "is_2025": has_is_2025 if accepted else False,\n            "statut_rapprochement": status,\n        })\n\n    result = pd.DataFrame(rows)\n    summary = (result.groupby("statut_rapprochement").size()\n               .rename("nombre").reset_index())\n    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:\n        result.to_excel(writer, sheet_name="Rapprochement 80", index=False)\n        result[~result["is_2025"]].to_excel(\n            writer, sheet_name="Sans IS 2025", index=False)\n        summary.to_excel(writer, sheet_name="Synthese", index=False)\n\n    print(f"Valeurs officielles: {len(OFFICIAL)}")\n    print(summary.to_string(index=False))\n    print("\\nValeurs sans IS 2025 intégré:")\n    print(result.loc[~result["is_2025"],\n                     ["valeur_officielle_2025", "statut_rapprochement"]]\n          .to_string(index=False))\n    print(f"\\nCréé: {OUTPUT.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '65_telecharger_8_rapports_officiels_2025.py': '"""Télécharger le dernier lot de rapports annuels 2025 disponibles à l\'AMMC."""\n\nfrom pathlib import Path\nimport time\nfrom urllib.request import Request, urlopen\nimport pandas as pd\n\n\nDEST = Path("data/reports_2025_extension")\nMANIFEST = Path("data/output/manifeste_8_rapports_officiels_2025.xlsx")\nREPORTS = [\n    ("Afric Industries", "AFI_RFA_2025.pdf", "afric_industries_2025.pdf"),\n    ("Cash Plus", "Cash_Plus_RFA_2025.pdf", "cash_plus_2025.pdf"),\n    ("CMGP Group", "CMGP_RFA_2025.pdf", "cmgp_group_2025.pdf"),\n    # Disway ne dispose pas d\'un gros RFA indexé; cette publication contient\n    # les résultats annuels et les états joints à l\'avis d\'assemblée.\n    ("Disway", "Disway_2025_Avis_AGO_20_05_26.pdf", "disway_2025.pdf"),\n    ("SGTM", "SGTM_RFA_2025.pdf", "sgtm_2025.pdf"),\n    ("Stroc Industrie", "Stroc_RFA_2025.pdf", "stroc_2025.pdf"),\n    ("TGCC", "TGCC_RFA_2025.pdf", "tgcc_2025.pdf"),\n    ("Vicenne", "Vicenne_RFA_2025.pdf", "vicenne_2025.pdf"),\n]\n\n\ndef main():\n    DEST.mkdir(parents=True, exist_ok=True)\n    rows = []\n    for company, remote_name, local_name in REPORTS:\n        target = DEST / local_name\n        url = f"https://www.ammc.ma/sites/default/files/{remote_name}"\n        status, error = "déjà présent", ""\n        try:\n            if not target.exists() or target.stat().st_size < 10_000:\n                last_error, content = None, None\n                for attempt in range(1, 4):\n                    try:\n                        req = Request(url, headers={\n                            "User-Agent": "Mozilla/5.0",\n                            "Accept": "application/pdf,*/*",\n                            "Connection": "close",\n                        })\n                        with urlopen(req, timeout=180) as response:\n                            content = response.read()\n                        if not content.startswith(b"%PDF"):\n                            raise ValueError("réponse non PDF")\n                        break\n                    except Exception as exc:\n                        last_error = exc\n                        time.sleep(3 * attempt)\n                if content is None:\n                    raise last_error\n                target.write_bytes(content)\n                status = "téléchargé"\n        except Exception as exc:\n            status, error = "échec", str(exc)\n        size = target.stat().st_size if target.exists() else 0\n        rows.append({\n            "societe": company, "url": url, "fichier_local": str(target),\n            "taille_octets": size, "statut": status, "erreur": error,\n        })\n        print(f"{company}: {status} ({size:,} octets)")\n    pd.DataFrame(rows).to_excel(MANIFEST, index=False)\n    print(f"Manifeste: {MANIFEST.resolve()}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '66_integrer_3_societes_officielles_2025.py': '"""Valider puis intégrer Afric Industries, Cash Plus et Disway en 2025.\n\nLes valeurs proviennent des comptes sociaux, conformément au périmètre de la\nbase d\'IS. Les publications utilisent soit le dirham, soit le millier de\ndirhams; tous les montants sont enregistrés ci-dessous en dirhams.\n"""\n\nfrom pathlib import Path\nimport shutil\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_3_societes_officielles_2025.xlsx"\nCONTROL_FILE = OUT / "controle_integration_3_societes_officielles_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_3_societes_officielles_2025.xlsx"\n\nROWS = [\n    {\n        "societe": "AFRIC INDUSTRIES SA",\n        "secteur": "Industrie",\n        "chiffre_affaires": 43_952_000,\n        "ebit": 11_151_000,\n        "resultat_financier": -210_000,\n        "resultat_avant_impot": 9_908_000,\n        "is_mad": 2_378_000,\n        "resultat_net": 7_530_000,\n        "page_source": "RFA 2025 p.7-8",\n    },\n    {\n        "societe": "CASH PLUS S.A",\n        "secteur": "Services de paiement",\n        # Pour cette société réglementée, le PNB remplace le chiffre d\'affaires.\n        "chiffre_affaires": 693_098_450,\n        "resultat_avant_impot": 463_558_430,\n        "is_mad": 212_103_010,\n        "resultat_net": 251_455_420,\n        "page_source": "RFA 2025 p.100-101",\n    },\n    {\n        "societe": "DISWAY",\n        "secteur": "Distributeurs",\n        "chiffre_affaires": 1_585_037_428.91,\n        "ebit": 76_456_849.53,\n        "resultat_financier": 14_897_481.27,\n        "resultat_avant_impot": 87_348_236.79,\n        "is_mad": 20_159_189.00,\n        "resultat_net": 67_189_047.79,\n        "total_actif": 1_170_994_480.62,\n        "page_source": "Publication annuelle 2025 p.2",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    values = pd.DataFrame(ROWS)\n    values.insert(1, "annee", 2025)\n    values.insert(2, "type_comptes_resolu", "sociaux")\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = (\n        values["resultat_avant_impot"] - values["resultat_net"]\n    )\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n\n    # Conserver une extraction autonome pour assurer la traçabilité du panel.\n    values.to_excel(EXTRACTION_FILE, index=False)\n    workbook = {sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n                for sheet in pd.ExcelFile(PANEL_FILE).sheet_names}\n    panel = workbook["Panel provisoire"].copy()\n    additions, controls = [], []\n\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        row["societe"] = value["societe"]\n        row["societe_is"] = value["societe"]\n        row["secteur"] = value["secteur"]\n        row["annee"] = 2025\n        row["type_comptes_resolu"] = "sociaux"\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "contrôle RFA/publication 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n        controls.append({\n            "societe": value["societe"], "is_2025": value["is_mad"],\n            "ecart_identite": value["ecart_identite_fiscale"],\n            "variables_renseignees": row["nombre_variables_prevalidees"],\n        })\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n    pd.DataFrame(controls).to_excel(CONTROL_FILE, index=False)\n    print(pd.DataFrame(controls).to_string(index=False))\n    print("Identités fiscales exactes:",\n          values["ecart_identite_fiscale"].abs().le(1).sum(), "/", len(values))\n\n\nif __name__ == "__main__":\n    main()\n',
    '67_integrer_cmgp_sgtm_tgcc_2025.py': '"""Intégrer les comptes sociaux 2025 de CMGP, SGTM et TGCC.\n\nLes chiffres sont issus des tableaux CPC/ESG des publications officielles\nAMMC. L\'identité RCAI - résultat net = IS est contrôlée avant intégration.\n"""\n\nfrom pathlib import Path\nimport shutil\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_cmgp_sgtm_tgcc_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_cmgp_sgtm_tgcc_2025.xlsx"\n\nROWS = [\n    {\n        "societe": "CMGP GROUP", "secteur": "Industrie",\n        "chiffre_affaires": 26_787_027.66, "ebit": 8_173_897.64,\n        "resultat_financier": 114_253_661.46,\n        "resultat_avant_impot": 124_211_405.73,\n        "is_mad": 373_469.00, "resultat_net": 123_837_936.73,\n        "source": "CMGP_2025.pdf, ESG social",\n    },\n    {\n        "societe": "SGTM S.A", "secteur": "Bâtiment",\n        "ebit": 1_918_770_912.02,\n        "resultat_financier": -86_135_727.58,\n        "resultat_avant_impot": 1_830_926_577.75,\n        "is_mad": 655_609_313.03, "resultat_net": 1_175_317_264.72,\n        "source": "SGTM_2025.pdf, CPC social",\n    },\n    {\n        "societe": "TGCC S.A", "secteur": "Bâtiment",\n        "ebit": 1_196_414_660.30,\n        "resultat_financier": 5_070_756.42,\n        "resultat_avant_impot": 1_169_326_837.91,\n        "is_mad": 451_699_378.00, "resultat_net": 717_627_459.91,\n        "source": "TGCC_RFA_2025.pdf, ESG social",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    values = pd.DataFrame(ROWS)\n    values.insert(1, "annee", 2025)\n    values.insert(2, "type_comptes_resolu", "sociaux")\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale n\'est pas vérifiée.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n                for sheet in pd.ExcelFile(PANEL_FILE).sheet_names}\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES)\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "contrôle publication officielle 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n    print(values[["societe", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '68_integrer_vicenne_2025.py': '"""Intégrer les comptes sociaux 2025 vérifiés de Vicenne.\n\nSource officielle :\ndata/reports_2025_extension/vicenne_rfa_complet_2025.pdf, page PDF 41.\n\nLe périmètre social est retenu pour rester cohérent avec la base historique\nde l\'impôt sur les sociétés. L\'identité RCAI - résultat net = IS est contrôlée.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_vicenne_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_vicenne_2025.xlsx"\n\nROW = {\n    "societe": "Vicenne",\n    "secteur": "Santé",\n    "annee": 2025,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 33_328_615.70,\n    "ebit": -10_681_642.55,\n    "resultat_financier": 109_409_954.08,\n    "resultat_avant_impot": 98_385_952.95,\n    "is_mad": 365_832.00,\n    "resultat_net": 98_020_120.95,\n    "source": (\n        "vicenne_rfa_complet_2025.pdf, page PDF 41, "\n        "compte de produits et charges social"\n    ),\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle les chiffres, archive le panel et intègre Vicenne 2025."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n\n    values["is_calcule"] = (\n        values["resultat_avant_impot"] - values["resultat_net"]\n    )\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale de Vicenne n\'est pas vérifiée.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "contrôle publication officielle 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    # Une éventuelle ancienne ligne Vicenne 2025 est remplacée sans doublon.\n    keep = ~(\n        panel["societe"].astype(str).str.casefold().eq("vicenne")\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2025)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '69_integrer_totalenergies_2025.py': '"""Intégrer les comptes sociaux 2025 de TotalEnergies Marketing Maroc.\n\nSource : rapport financier annuel officiel AMMC, pages PDF 3 à 6.\nLes valeurs sont en dirhams. Le total de l\'IS comptabilisé est retenu :\n427 922 490 MAD propres à 2025 + 16 950 162 MAD d\'exercices antérieurs.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_totalenergies_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_totalenergies_2025.xlsx"\n\nROW = {\n    "societe": "TOTAL MAROC",\n    "secteur": "Distributeurs",\n    "annee": 2025,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 17_261_259_311.02,\n    "ebit": 1_264_630_812.55,\n    "resultat_financier": 25_873_843.47,\n    "resultat_avant_impot": 1_247_440_185.86,\n    "is_mad": 444_872_652.00,\n    "resultat_net": 802_567_533.86,\n    "total_actif": 7_254_948_012.95,\n    "capitaux_propres": 1_785_691_157.18,\n    "total_dettes": 5_469_256_855.77,\n    "dettes_financieres": 697_186_278.48,\n    "tresorerie_equivalents": 998_218_604.56,\n    "ebitda": 1_588_995_195.23,\n    "immobilisations_corporelles": 2_239_726_140.00,\n    "source": (\n        "totalenergies_marketing_maroc_2025.pdf, pages PDF 3-6, "\n        "états de synthèse sociaux"\n    ),\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide l\'identité fiscale puis remplace la ligne sociale 2025."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale de TotalEnergies n\'est pas vérifiée.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "contrôle publication officielle 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    aliases = {"total maroc", "totalenergies marketing maroc"}\n    keep = ~(\n        panel["societe"].astype(str).str.strip().str.casefold().isin(aliases)\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2025)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '70_integrer_stroc_2025.py': '"""Intégrer les comptes sociaux 2025 vérifiés de Stroc Industrie.\n\nSource : rapport financier 2025 publié sur le site officiel de Stroc,\npages PDF 14 à 18. Les états étant incorporés sous forme d\'images,\nles montants ont été relevés puis contrôlés par l\'identité fiscale.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_stroc_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_stroc_2025.xlsx"\n\nROW = {\n    "societe": "STROC INDUSTRIE",\n    "secteur": "Ingénieries et biens d\'équipement industriels",\n    "annee": 2025,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 173_880_539.70,\n    "ebit": 16_152_030.57,\n    "resultat_financier": -515_127.77,\n    "resultat_avant_impot": 1_369_063.82,\n    "is_mad": 893_044.00,\n    "resultat_net": 476_019.82,\n    "total_actif": 387_072_949.74,\n    "capitaux_propres": -340_892_435.83,\n    "total_dettes": 727_965_385.57,\n    "dettes_financieres": 145_746_142.74,\n    "tresorerie_equivalents": 3_511_510.40,\n    "ebitda": 23_510_127.36,\n    "immobilisations_corporelles": 243_194_859.14,\n    "source": (\n        "stroc_rapport_financier_complet_2025.pdf, pages PDF 14-18, "\n        "états de synthèse sociaux"\n    ),\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle l\'IS et ajoute une unique ligne Stroc pour 2025."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale de Stroc n\'est pas vérifiée.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "contrôle publication officielle 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    keep = ~(\n        panel["societe"].astype(str).str.strip().str.casefold().eq("stroc industrie")\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2025)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '71_integrer_ennakl_2025.py': '"""Intégrer les comptes individuels 2025 d\'Ennakl après conversion TND/MAD.\n\nSources :\n- rapport annuel officiel Ennakl 2025, pages PDF 34 à 40 ;\n- cours de fin de mois TND/MAD 2025 de Bank Al-Maghrib.\n\nConvention : moyenne des 12 cours de fin de mois (3,1293) pour les flux\ndu CPC et taux de décembre (3,1561) pour les postes du bilan.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_ennakl_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_ennakl_2025.xlsx"\n\nTAUX_FLUX = 3.1293\nTAUX_CLOTURE = 3.1561\nTAUX_MENSUELS = [\n    3.1458, 3.1343, 3.1064, 3.1090, 3.1010, 3.1201,\n    3.1395, 3.1104, 3.1322, 3.1493, 3.1475, 3.1561,\n]\n\n\ndef flux(montant_tnd):\n    """Convertit un flux annuel TND en MAD au taux moyen documenté."""\n    return montant_tnd * TAUX_FLUX\n\n\ndef stock(montant_tnd):\n    """Convertit un poste de bilan TND en MAD au taux de clôture."""\n    return montant_tnd * TAUX_CLOTURE\n\n\nROW = {\n    "societe": "ENNAKL",\n    "secteur": "Distributeurs",\n    "annee": 2025,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": flux(615_041_123),\n    "ebit": flux(55_761_830),\n    # Charges financières nettes + produits des placements.\n    "resultat_financier": flux(-1_670_340 + 20_408_933),\n    "resultat_avant_impot": flux(76_476_197),\n    "is_mad": flux(24_890_455),\n    "resultat_net": flux(51_585_742),\n    "total_actif": stock(436_505_061),\n    "capitaux_propres": stock(221_413_468),\n    "total_dettes": stock(215_091_593),\n    "dettes_financieres": stock(391_080 + 1_102_078),\n    "tresorerie_equivalents": stock(10_197_824),\n    # Approximation comptable : résultat d\'exploitation + amortissements.\n    "ebitda": flux(55_761_830 + 6_355_205),\n    "immobilisations_corporelles": stock(63_852_317),\n    "source": (\n        "ennakl_automobiles_2025.pdf, comptes individuels pages 34-40; "\n        "conversion Bank Al-Maghrib, moyenne mensuelle 3,1293 et clôture 3,1561"\n    ),\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Archive les taux et ajoute Ennakl sans mélanger TND et MAD."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    values["devise_origine"] = "TND"\n    values["taux_flux_tnd_mad"] = TAUX_FLUX\n    values["taux_cloture_tnd_mad"] = TAUX_CLOTURE\n    values["is_tnd"] = 24_890_455\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale convertie d\'Ennakl n\'est pas vérifiée.")\n\n    taux = pd.DataFrame({\n        "mois": range(1, 13),\n        "taux_fin_mois_tnd_mad": TAUX_MENSUELS,\n        "source": "Bank Al-Maghrib",\n    })\n    with pd.ExcelWriter(EXTRACTION_FILE, engine="openpyxl") as writer:\n        values.to_excel(writer, sheet_name="Extraction Ennakl", index=False)\n        taux.to_excel(writer, sheet_name="Taux BAM 2025", index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "publication officielle + conversion BAM"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    keep = ~(\n        panel["societe"].astype(str).str.strip().str.casefold().eq("ennakl")\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2025)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "is_tnd", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '72_figer_base_finale.py': '"""Figer la base financière finale avant la modélisation définitive.\n\nLe classeur produit conserve :\n- le panel historique complet ;\n- l\'échantillon officiel 2025 de 76 sociétés exploitables ;\n- le registre des 80 valeurs et les motifs de non-inclusion ;\n- des contrôles reproductibles de qualité et de cohérence.\n\nAucune valeur manquante n\'est inventée ou imputée dans cette étape.\n"""\n\nfrom pathlib import Path\nimport hashlib\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nAUDIT_FILE = OUT / "rapprochement_80_valeurs_officielles_2025.xlsx"\nFINAL_FILE = OUT / "base_is_financiere_finale_v26.xlsx"\nFROZEN_PANEL = OUT / "panel_historique_final_v26.csv"\n\nEXCLUSIONS = {\n    "DELATTRE LEVIVIER MAROC": {\n        "situation": "Donnée 2025 non exploitable",\n        "motif": "Aucun IS 2025 vérifié n\'est disponible dans le panel.",\n    },\n    "DIAC SALAF": {\n        "situation": "Absente du panel exploitable",\n        "motif": "Aucune observation financière 2025 exploitable n\'a été intégrée.",\n    },\n    "IB MAROC.COM": {\n        "situation": "Société cotée, publication indisponible",\n        "motif": "Aucune publication financière officielle 2025 complète n\'a été retrouvée.",\n    },\n    "SAMIR": {\n        "situation": "Donnée 2025 non exploitable",\n        "motif": "Aucun IS 2025 vérifié et comparable n\'est disponible dans le panel.",\n    },\n}\n\nDICTIONNAIRE = [\n    ("societe", "Identifiant harmonisé de l\'entreprise"),\n    ("secteur", "Secteur d\'activité"),\n    ("annee", "Exercice comptable"),\n    ("type_comptes_resolu", "Périmètre retenu : sociaux ou consolidés"),\n    ("chiffre_affaires", "Chiffre d\'affaires en MAD"),\n    ("ebit", "Résultat d\'exploitation en MAD"),\n    ("resultat_financier", "Résultat financier en MAD"),\n    ("resultat_avant_impot", "Résultat avant impôt en MAD"),\n    ("resultat_net", "Résultat net en MAD"),\n    ("is_mad", "Impôt sur le résultat, variable cible, en MAD"),\n    ("total_actif", "Total de l\'actif en MAD"),\n    ("capitaux_propres", "Capitaux propres en MAD"),\n    ("total_dettes", "Total des dettes en MAD"),\n    ("dettes_financieres", "Dettes financières en MAD"),\n    ("tresorerie_equivalents", "Trésorerie et équivalents en MAD"),\n    ("ebitda", "EBITDA ou EBE selon la publication, en MAD"),\n    ("immobilisations_corporelles", "Immobilisations corporelles nettes en MAD"),\n    ("impot_differe", "Impôt différé en MAD lorsqu\'il est publié"),\n    ("statut_perimetre_is", "Niveau de validation du rapprochement de l\'IS"),\n    ("ecart_identite_fiscale", "IS - (résultat avant impôt - résultat net)"),\n]\n\n\ndef empreinte(path):\n    """Calcule l\'empreinte SHA-256 du fichier pour identifier la version figée."""\n    hachage = hashlib.sha256()\n    with path.open("rb") as fichier:\n        for bloc in iter(lambda: fichier.read(1024 * 1024), b""):\n            hachage.update(bloc)\n    return hachage.hexdigest()\n\n\ndef main():\n    """Construit le classeur final et arrête si un contrôle critique échoue."""\n    panel = pd.read_excel(PANEL_FILE, sheet_name="Panel provisoire")\n    registre = pd.read_excel(AUDIT_FILE, sheet_name="Rapprochement 80")\n\n    # Une clé société-année-type doit identifier une seule observation.\n    colonnes_cle = ["societe", "annee", "type_comptes_resolu"]\n    doublons = int(panel.duplicated(colonnes_cle, keep=False).sum())\n\n    # Le panel historique utilisable conserve uniquement une cible IS observée.\n    historique = panel[panel["is_mad"].notna()].copy()\n    historique = historique.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    noms_inclus = set(\n        registre.loc[\n            registre["statut_rapprochement"].eq("IS 2025 intégré"),\n            "nom_panel_propose",\n        ].dropna()\n    )\n    panel_2025 = panel[\n        panel["annee"].eq(2025)\n        & panel["societe"].isin(noms_inclus)\n        & panel["is_mad"].notna()\n    ].copy()\n    panel_2025 = panel_2025.sort_values("societe").reset_index(drop=True)\n\n    # On enrichit le registre sans modifier les noms officiels.\n    registre["decision_modelisation"] = registre["statut_rapprochement"].map(\n        lambda statut: "Incluse" if statut == "IS 2025 intégré" else "Non incluse"\n    )\n    registre["situation_documentee"] = registre["valeur_officielle_2025"].map(\n        lambda nom: EXCLUSIONS.get(nom, {}).get("situation", "IS 2025 intégré")\n    )\n    registre["motif_decision"] = registre["valeur_officielle_2025"].map(\n        lambda nom: EXCLUSIONS.get(nom, {}).get(\n            "motif", "Observation 2025 disponible et IS vérifié."\n        )\n    )\n    exclusions = registre[registre["decision_modelisation"].eq("Non incluse")].copy()\n\n    ecarts = pd.to_numeric(\n        panel_2025["ecart_identite_fiscale"], errors="coerce"\n    ).dropna()\n    identites_invalides = int((ecarts.abs() > 1).sum())\n    valeurs_is_negatives = int(\n        (pd.to_numeric(panel_2025["is_mad"], errors="coerce") < 0).sum()\n    )\n\n    controles = pd.DataFrame(\n        [\n            ("Valeurs officielles recensées", len(registre), 80, "Information"),\n            ("Sociétés 2025 incluses", len(panel_2025), 76, "Critique"),\n            ("Sociétés 2025 non incluses", len(exclusions), 4, "Critique"),\n            ("Doublons société-année-type", doublons, 0, "Critique"),\n            ("Identités fiscales invalides en 2025", identites_invalides, 0, "Critique"),\n            ("IS négatifs en 2025", valeurs_is_negatives, 0, "Alerte"),\n            ("Observations historiques avec IS", len(historique), None, "Information"),\n            ("Entreprises historiques avec IS", historique["societe"].nunique(), None, "Information"),\n        ],\n        columns=["controle", "valeur_observee", "valeur_attendue", "niveau"],\n    )\n    controles["statut"] = controles.apply(\n        lambda ligne: (\n            "À examiner"\n            if pd.notna(ligne["valeur_attendue"])\n            and ligne["valeur_observee"] != ligne["valeur_attendue"]\n            else "OK"\n        ),\n        axis=1,\n    )\n\n    couverture = pd.DataFrame(\n        {\n            "variable": [\n                "is_mad", "resultat_avant_impot", "resultat_net",\n                "chiffre_affaires", "ebit", "resultat_financier",\n                "total_actif", "capitaux_propres", "total_dettes",\n                "dettes_financieres", "tresorerie_equivalents",\n                "ebitda", "immobilisations_corporelles", "impot_differe",\n            ]\n        }\n    )\n    couverture["disponibles_2025"] = couverture["variable"].map(\n        panel_2025.notna().sum()\n    )\n    couverture["couverture_2025_pct"] = (\n        couverture["disponibles_2025"] / len(panel_2025) * 100\n    ).round(2)\n\n    # Les contrôles critiques doivent réussir avant la création de la version finale.\n    echecs = controles[\n        controles["niveau"].eq("Critique") & ~controles["statut"].eq("OK")\n    ]\n    if not echecs.empty:\n        raise ValueError(\n            "La base ne peut pas être figée :\\n" + echecs.to_string(index=False)\n        )\n\n    historique.to_csv(FROZEN_PANEL, index=False, encoding="utf-8-sig")\n    metadata = pd.DataFrame(\n        [\n            ("nom_version", "Base_IS_financiere_finale_V26"),\n            ("date_arret_donnees", "2025-12-31"),\n            ("valeurs_officielles_2025", 80),\n            ("societes_incluses_2025", 76),\n            ("observations_historiques_avec_is", len(historique)),\n            ("empreinte_source_panel_sha256", empreinte(PANEL_FILE)),\n            ("regle_imputation", "Aucune imputation dans la base figée"),\n            ("unite_monetaire", "MAD; Ennakl convertie depuis TND et documentée séparément"),\n        ],\n        columns=["parametre", "valeur"],\n    )\n\n    with pd.ExcelWriter(FINAL_FILE, engine="openpyxl") as writer:\n        metadata.to_excel(writer, sheet_name="Métadonnées", index=False)\n        historique.to_excel(writer, sheet_name="Panel historique", index=False)\n        panel_2025.to_excel(writer, sheet_name="Échantillon 2025", index=False)\n        registre.to_excel(writer, sheet_name="Registre 80", index=False)\n        exclusions.to_excel(writer, sheet_name="Non incluses", index=False)\n        couverture.to_excel(writer, sheet_name="Couverture 2025", index=False)\n        controles.to_excel(writer, sheet_name="Contrôles", index=False)\n        pd.DataFrame(DICTIONNAIRE, columns=["variable", "definition"]).to_excel(\n            writer, sheet_name="Dictionnaire", index=False\n        )\n\n    # Copie de sécurité immuable du panel source utilisé pour ce gel.\n    sauvegarde = OUT / "diagnostic_panel_source_base_finale_v26.xlsx"\n    if not sauvegarde.exists():\n        shutil.copy2(PANEL_FILE, sauvegarde)\n\n    print(controles.to_string(index=False))\n    print(f"\\nCréé : {FINAL_FILE}")\n    print(f"Créé : {FROZEN_PANEL}")\n\n\nif __name__ == "__main__":\n    main()\n',
    '73_integrer_comparatifs_2024.py': '"""Intégrer les comparatifs sociaux 2024 publiés dans les RFA 2025.\n\nPremière vague :\n- TotalEnergies Marketing Maroc, pages PDF 3 à 6 ;\n- Stroc Industrie, pages PDF 14 à 18.\n\nLes montants comparatifs proviennent des mêmes tableaux officiels que 2025.\nChaque identité RCAI - résultat net = IS est vérifiée avant intégration.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_comparatifs_2024_vague1.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_comparatifs_2024_vague1.xlsx"\n\nROWS = [\n    {\n        "societe": "TOTAL MAROC",\n        "secteur": "Distributeurs",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 18_348_026_022.08,\n        "ebit": 1_332_671_876.68,\n        "resultat_financier": 34_500_952.39,\n        "resultat_avant_impot": 1_310_807_233.50,\n        "is_mad": 466_189_051.00,\n        "resultat_net": 844_618_182.50,\n        "total_actif": 7_823_328_116.20,\n        "capitaux_propres": 2_595_923_623.32,\n        "total_dettes": 5_227_404_492.88,\n        "dettes_financieres": 697_106_199.43,\n        "tresorerie_equivalents": 1_402_976_634.40,\n        "ebitda": 1_649_117_943.79,\n        "immobilisations_corporelles": 2_214_812_884.40,\n        "source": "RFA TotalEnergies 2025, colonnes comparatives sociales 2024",\n    },\n    {\n        "societe": "STROC INDUSTRIE",\n        "secteur": "Ingénieries et biens d\'équipement industriels",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 117_669_378.45,\n        "ebit": -13_952_952.65,\n        "resultat_financier": -1_163_518.70,\n        "resultat_avant_impot": -12_225_732.63,\n        "is_mad": 351_615.00,\n        "resultat_net": -12_577_347.63,\n        "total_actif": 400_557_494.03,\n        "capitaux_propres": -341_368_455.65,\n        "total_dettes": 741_925_949.68,\n        "dettes_financieres": 145_872_104.39,\n        "tresorerie_equivalents": 9_663_743.95,\n        "ebitda": -7_814_346.72,\n        "immobilisations_corporelles": 250_074_848.83,\n        "source": "RFA Stroc 2025, colonnes comparatives sociales 2024",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle les deux observations puis les insère sans doublon."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale comparative 2024 est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '74_integrer_ennakl_2024.py': '"""Intégrer les comptes individuels comparatifs 2024 d\'Ennakl.\n\nLes chiffres TND proviennent des colonnes 2024 du rapport annuel Ennakl 2025.\nConversion :\n- flux : moyenne des 12 cours de fin de mois BAM 2024 ;\n- bilan : cours de fin décembre 2024.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_ennakl_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_ennakl_2024.xlsx"\n\nTAUX_MENSUELS = [\n    3.2161, 3.2326, 3.2283, 3.2122, 3.1910, 3.1710,\n    3.1933, 3.1919, 3.2057, 3.1817, 3.1791, 3.1741,\n]\nTAUX_FLUX = sum(TAUX_MENSUELS) / len(TAUX_MENSUELS)\nTAUX_CLOTURE = 3.1741\n\n\ndef flux(montant_tnd):\n    """Convertit un flux TND au taux moyen annuel documenté."""\n    return montant_tnd * TAUX_FLUX\n\n\ndef stock(montant_tnd):\n    """Convertit un poste de bilan TND au taux de clôture."""\n    return montant_tnd * TAUX_CLOTURE\n\n\nROW = {\n    "societe": "ENNAKL",\n    "secteur": "Distributeurs",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": flux(594_989_200),\n    "ebit": flux(49_024_095),\n    "resultat_financier": flux(-4_347_724 + 16_750_039),\n    "resultat_avant_impot": flux(61_239_244),\n    "is_mad": flux(17_020_771),\n    "resultat_net": flux(44_218_473),\n    "total_actif": stock(380_946_396),\n    "capitaux_propres": stock(197_047_584),\n    "total_dettes": stock(183_898_812),\n    "dettes_financieres": stock(1_493_158 + 9_237_383),\n    "tresorerie_equivalents": stock(29_739_516),\n    "ebitda": flux(49_024_095 + 6_300_030),\n    "immobilisations_corporelles": stock(63_270_702),\n    "source": (\n        "RFA Ennakl 2025, colonnes individuelles comparatives 2024; "\n        "conversion aux cours de fin de mois Bank Al-Maghrib"\n    ),\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle, documente et insère l\'observation convertie."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    values["devise_origine"] = "TND"\n    values["is_tnd"] = 17_020_771\n    values["taux_flux_tnd_mad"] = TAUX_FLUX\n    values["taux_cloture_tnd_mad"] = TAUX_CLOTURE\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale convertie d\'Ennakl 2024 est invalide.")\n\n    taux = pd.DataFrame(\n        {\n            "mois": range(1, 13),\n            "taux_fin_mois_tnd_mad": TAUX_MENSUELS,\n            "source": "Bank Al-Maghrib",\n        }\n    )\n    with pd.ExcelWriter(EXTRACTION_FILE, engine="openpyxl") as writer:\n        values.to_excel(writer, sheet_name="Extraction Ennakl", index=False)\n        taux.to_excel(writer, sheet_name="Taux BAM 2024", index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel + conversion BAM"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    keep = ~(\n        panel["societe"].astype(str).str.strip().str.casefold().eq("ennakl")\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2024)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_tnd", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '75_integrer_comparatifs_2024_vague2.py': '"""Intégrer les comparatifs sociaux 2024 d\'AFMA, Aradei et Jet Contractors.\n\nLes valeurs sont issues des colonnes comparatives des publications officielles\n2025 déjà archivées localement. Les montants AFMA publiés en KDH sont\nconvertis en MAD. Les identités fiscales sont contrôlées avant insertion.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_comparatifs_2024_vague2.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_comparatifs_2024_vague2.xlsx"\n\nROWS = [\n    {\n        "societe": "AFMA",\n        "secteur": "Assurances et courtage",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 239_503_000.00,\n        "ebit": 87_248_000.00,\n        "resultat_financier": 6_450_000.00,\n        "resultat_avant_impot": 87_124_000.00,\n        "is_mad": 22_022_000.00,\n        "resultat_net": 65_102_000.00,\n        "total_actif": 866_269_000.00,\n        "capitaux_propres": 78_989_000.00,\n        "total_dettes": 787_280_000.00,\n        "dettes_financieres": 15_495_000.00,\n        "tresorerie_equivalents": 5_644_000.00,\n        "immobilisations_corporelles": 20_159_000.00,\n        "source": "Publication AFMA 2025, comparatifs sociaux 2024 en KDH",\n    },\n    {\n        "societe": "ARADEI Capital",\n        "secteur": "Sociétés de placement immobilier",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 199_977_503.15,\n        "ebit": 20_722_458.59,\n        "resultat_financier": 134_213_170.33,\n        "resultat_avant_impot": 143_814_333.19,\n        "is_mad": 5_772_362.00,\n        "resultat_net": 138_041_971.19,\n        "total_actif": 5_063_012_758.00,\n        "capitaux_propres": 2_681_443_537.26,\n        "total_dettes": 2_381_569_220.74,\n        "dettes_financieres": 1_639_061_901.14,\n        "tresorerie_equivalents": 17_540_413.66,\n        "immobilisations_corporelles": 681_019_027.54,\n        "source": "Publication Aradei Capital 2025, comparatifs sociaux 2024",\n    },\n    {\n        "societe": "JALU (JET CONTRACTORS)",\n        "secteur": "Bâtiment",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 2_695_481_931.37,\n        "ebit": 200_030_084.57,\n        "resultat_financier": -60_195_239.23,\n        "resultat_avant_impot": 141_189_074.60,\n        "is_mad": 64_371_995.31,\n        "resultat_net": 76_817_079.29,\n        "source": "Publication Jet Contractors 2025, CPC social comparatif 2024",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide et insère les trois lignes comparatives sans doublon."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale de la vague 2 est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '76_integrer_disway_2024.py': '"""Intégrer le comparatif social 2024 de Disway.\n\nSource : communication financière Disway, comptes sociaux au 31 décembre\n2025, page PDF 2, colonne 31/12/2024.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_disway_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_disway_2024.xlsx"\n\nROW = {\n    "societe": "DISWAY",\n    "secteur": "Distributeurs",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 1_601_013_160.52,\n    "ebit": 76_456_849.53,\n    "resultat_financier": 14_897_481.27,\n    "resultat_avant_impot": 87_348_236.79,\n    "is_mad": 20_159_189.00,\n    "resultat_net": 67_189_047.79,\n    "total_actif": 1_170_994_480.62,\n    "capitaux_propres": 625_444_434.25,\n    "total_dettes": 545_550_046.37,\n    "dettes_financieres": 68_162_603.40,\n    "tresorerie_equivalents": 41_306_391.48,\n    "immobilisations_corporelles": 185_485_513.76,\n    "source": "disway_2025.pdf, page PDF 2, comparatifs sociaux 2024",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle l\'identité fiscale et insère la ligne 2024 sans doublon."""\n    values = pd.DataFrame([ROW])\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("L\'identité fiscale de Disway 2024 est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = values.iloc[0][column]\n    row["societe_is"] = ROW["societe"]\n    for variable in VARIABLES:\n        row[variable] = values.iloc[0][variable]\n    row["is_mad"] = ROW["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(ROW.get(variable)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = values.iloc[0]["is_calcule"]\n    row["ecart_identite_fiscale"] = values.iloc[0]["ecart_identite_fiscale"]\n\n    keep = ~(\n        panel["societe"].astype(str).str.strip().str.casefold().eq("disway")\n        & pd.to_numeric(panel["annee"], errors="coerce").eq(2024)\n    )\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '77_integrer_afric_akdital_bcp_2024.py': '"""Intégrer les comparatifs sociaux 2024 d\'Afric Industries, Akdital et BCP.\n\nAfric Industries et BCP publient certains tableaux en KDH : les valeurs sont\nconverties en MAD. Pour BCP, le produit net bancaire est utilisé comme mesure\nd\'activité, conformément au traitement appliqué à son observation 2025.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_afric_akdital_bcp_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_afric_akdital_bcp_2024.xlsx"\n\nROWS = [\n    {\n        "societe": "AFRIC INDUSTRIES SA",\n        "secteur": "Industrie",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 43_110_000.00,\n        "ebit": 9_586_000.00,\n        "resultat_financier": 5_052_000.00,\n        "resultat_avant_impot": 12_095_000.00,\n        "is_mad": 2_178_000.00,\n        "resultat_net": 9_917_000.00,\n        "source": "RFA Afric Industries 2025, rapport de gestion comparatif 2024 KDH",\n    },\n    {\n        "societe": "AKDITAL",\n        "secteur": "Santé",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 119_755_123.00,\n        "ebit": -1_875_703.00,\n        "resultat_financier": 188_567_764.00,\n        "resultat_avant_impot": 209_141_951.00,\n        "is_mad": 3_517_549.00,\n        "resultat_net": 205_624_402.00,\n        "total_actif": 3_040_436_931.00,\n        "capitaux_propres": 2_298_712_215.00,\n        "total_dettes": 741_724_716.00,\n        "dettes_financieres": 90_489_321.00,\n        "tresorerie_equivalents": 306_278_377.00,\n        "immobilisations_corporelles": 16_339_879.00,\n        "source": "Publication Akdital 2025, comptes sociaux comparatifs 2024",\n    },\n    {\n        "societe": "BCP",\n        "secteur": "Banques",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 10_018_334_000.00,  # Produit net bancaire.\n        "ebit": 4_876_294_000.00,  # Résultat courant bancaire.\n        "resultat_avant_impot": 4_667_429_000.00,\n        "is_mad": 1_727_506_000.00,\n        "resultat_net": 2_939_923_000.00,\n        "total_actif": 345_976_160_000.00,\n        "capitaux_propres": 33_378_191_000.00,\n        "total_dettes": 312_597_969_000.00,\n        "immobilisations_corporelles": 2_686_750_000.00,\n        "source": "RFA BCP 2025, comptes sociaux comparatifs 2024 en KDH",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide les identités fiscales et insère les observations."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale Afric/Akdital/BCP est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '78_integrer_sonasid_taqa_s2m_2024.py': '"""Intégrer les comparatifs sociaux 2024 de Sonasid, Taqa Morocco et S2M.\n\nSources : rapports financiers annuels officiels 2025, colonnes comparatives\n2024. Seules les variables explicitement lisibles sont renseignées.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_sonasid_taqa_s2m_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_sonasid_taqa_s2m_2024.xlsx"\n\nROWS = [\n    {\n        "societe": "Sonasid",\n        "secteur": "Mines",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 5_374_880_003.12,\n        "ebit": 220_531_377.72,\n        "resultat_financier": 14_858_551.65,\n        "resultat_avant_impot": 224_595_740.87,\n        "is_mad": 73_731_175.00,\n        "resultat_net": 150_864_565.87,\n        "total_actif": 4_233_078_998.19,\n        "capitaux_propres": 1_430_165_800.95,\n        "total_dettes": 2_802_913_197.24,\n        "dettes_financieres": 0.00,\n        "tresorerie_equivalents": 179_635_163.40,\n        "immobilisations_corporelles": 700_342_052.84,\n        "source": "RFA Sonasid 2025, comptes sociaux comparatifs 2024",\n    },\n    {\n        "societe": "TAQA MOROCCO",\n        "secteur": "Electricité",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 6_068_100_870.29,\n        "ebit": 801_156_035.23,\n        "resultat_financier": 551_231_936.14,\n        "resultat_avant_impot": 1_304_778_197.55,\n        "is_mad": 244_285_642.00,\n        "resultat_net": 1_060_492_555.55,\n        "total_actif": 11_705_677_010.97,\n        "capitaux_propres": 6_478_163_115.43,\n        "total_dettes": 5_227_513_895.54,\n        "dettes_financieres": 3_048_926_525.46,\n        "tresorerie_equivalents": 17_186_219.11,\n        "ebitda": 1_078_500_549.25,\n        "immobilisations_corporelles": 313_459_881.72,\n        "source": "RFA Taqa Morocco 2025, comptes sociaux comparatifs 2024",\n    },\n    {\n        "societe": "S2M",\n        "secteur": "Matériels, logiciels et services informatiques",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 308_105_627.93,\n        "ebit": 53_649_987.34,\n        "resultat_financier": -1_614_516.49,\n        "resultat_avant_impot": 43_957_487.18,\n        "is_mad": 10_040_520.00,\n        "resultat_net": 33_916_967.18,\n        "total_actif": 219_961_244.35,\n        "tresorerie_equivalents": 34_202_037.71,\n        "immobilisations_corporelles": 18_577_840.15,\n        "source": "RFA S2M 2025, comptes sociaux comparatifs 2024",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle puis insère les trois observations sans doublon."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values["resultat_avant_impot"] - values["resultat_net"]\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale Sonasid/Taqa/S2M est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(values[["societe", "annee", "is_mad", "ecart_identite_fiscale"]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
    '79_integrer_vicenne_2024.py': '"""Intégrer les comptes sociaux comparatifs 2024 de Vicenne.\n\nSource : Rapport financier annuel Vicenne 2025, comptes sociaux,\ncolonnes « exercice précédent » des pages 78 à 85 du rapport.\nLes montants sont exprimés en dirhams marocains.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_vicenne_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_vicenne_2024.xlsx"\n\nVALUES = {\n    "societe": "Vicenne",\n    "secteur": "Santé",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 24_957_175.17,\n    "ebit": -1_439_719.02,\n    "resultat_financier": 52_864_855.98,\n    "resultat_avant_impot": 51_352_145.71,\n    "is_mad": 168_371.00,\n    "resultat_net": 51_183_774.71,\n    "total_actif": 387_588_897.28,\n    "capitaux_propres": 238_848_114.82,\n    "total_dettes": 148_740_782.46,\n    "dettes_financieres": 51_612_502.29,\n    "tresorerie_equivalents": 1_549_944.78,\n    "ebitda": 528_536.01,\n    "immobilisations_corporelles": 1_765_484.56,\n    "source": "RFA Vicenne 2025, comptes sociaux comparatifs 2024",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide l\'identité fiscale puis insère Vicenne 2024 sans doublon."""\n    value = pd.Series(VALUES)\n    is_calcule = value["resultat_avant_impot"] - value["resultat_net"]\n    ecart = value["is_mad"] - is_calcule\n    if abs(ecart) > 1:\n        raise ValueError("L\'identité fiscale de Vicenne 2024 est invalide.")\n\n    extraction = pd.DataFrame([VALUES])\n    extraction["is_calcule"] = is_calcule\n    extraction["ecart_identite_fiscale"] = ecart\n    extraction.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = value[column]\n    row["societe_is"] = value["societe"]\n    for variable in VARIABLES:\n        row[variable] = value.get(variable, pd.NA)\n    row["is_mad"] = value["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(value.get(variable, pd.NA)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = is_calcule\n    row["ecart_identite_fiscale"] = ecart\n\n    # Le remplacement rend le script réexécutable sans créer de doublon.\n    keep = ~((panel["societe"] == "Vicenne") & (panel["annee"] == 2024))\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(\n        extraction[\n            ["societe", "annee", "is_mad", "ecart_identite_fiscale"]\n        ].to_string(index=False)\n    )\n\n\nif __name__ == "__main__":\n    main()\n',
    '80_integrer_involys_2024.py': '"""Intégrer les comptes sociaux comparatifs 2024 d\'Involys.\n\nSource : RFA Involys 2025, états sociaux comparatifs, pages PDF 32 à 35.\nLes valeurs ambiguës ou non directement lisibles, dont l\'EBITDA, restent vides.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_involys_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_involys_2024.xlsx"\n\nVALUES = {\n    "societe": "Involys",\n    "secteur": "Matériels, logiciels et services informatiques",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 37_516_821.87,\n    "ebit": 1_664_692.50,\n    "resultat_financier": -2_429_914.31,\n    "resultat_avant_impot": -23_486.36,\n    "is_mad": 99_982.89,\n    "resultat_net": -123_469.25,\n    "total_actif": 124_924_150.46,\n    "capitaux_propres": 90_252_994.60,\n    # Calculé par l\'identité bilan : total actif - capitaux propres.\n    "total_dettes": 34_671_155.86,\n    "dettes_financieres": 8_672_951.73,\n    "tresorerie_equivalents": 254_940.40,\n    "immobilisations_corporelles": 661_793.60,\n    "source": "RFA Involys 2025, comptes sociaux comparatifs 2024",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide l\'identité fiscale puis insère Involys 2024 sans doublon."""\n    value = pd.Series(VALUES)\n    is_calcule = value["resultat_avant_impot"] - value["resultat_net"]\n    ecart = value["is_mad"] - is_calcule\n    if abs(ecart) > 1:\n        raise ValueError("L\'identité fiscale d\'Involys 2024 est invalide.")\n\n    extraction = pd.DataFrame([VALUES])\n    extraction["is_calcule"] = is_calcule\n    extraction["ecart_identite_fiscale"] = ecart\n    extraction.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = value[column]\n    row["societe_is"] = value["societe"]\n    for variable in VARIABLES:\n        row[variable] = value.get(variable, pd.NA)\n    row["is_mad"] = value["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(value.get(variable, pd.NA)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = is_calcule\n    row["ecart_identite_fiscale"] = ecart\n\n    keep = ~((panel["societe"] == "Involys") & (panel["annee"] == 2024))\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(\n        extraction[\n            ["societe", "annee", "is_mad", "ecart_identite_fiscale"]\n        ].to_string(index=False)\n    )\n\n\nif __name__ == "__main__":\n    main()\n',
    '81_integrer_cash_plus_2024.py': '"""Intégrer les comptes sociaux comparatifs 2024 de Cash Plus.\n\nSource : RFA Cash Plus 2025, pages 158 à 163, montants publiés en KMAD.\nCash Plus étant un établissement de paiement, le produit net bancaire (PNB)\nest utilisé comme mesure d\'activité dans ``chiffre_affaires``, conformément\nà la convention déjà appliquée à son observation 2025.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_cash_plus_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_cash_plus_2024.xlsx"\n\nVALUES = {\n    "societe": "CASH PLUS S.A",\n    "secteur": "Services de paiement",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 562_081_000.00,  # Produit net bancaire.\n    "ebit": 397_655_000.00,  # Résultat courant, indicateur adapté au PCEC.\n    "ebitda": 409_037_000.00,  # Résultat brut d\'exploitation.\n    "resultat_avant_impot": 396_568_000.00,\n    "is_mad": 178_171_000.00,\n    "resultat_net": 218_397_000.00,\n    "total_actif": 2_572_088_000.00,\n    "capitaux_propres": 473_402_000.00,\n    "total_dettes": 2_098_686_000.00,\n    "dettes_financieres": 91_985_000.00,\n    "tresorerie_equivalents": 1_616_074_000.00,\n    "immobilisations_corporelles": 61_770_000.00,\n    "source": "RFA Cash Plus 2025, comptes sociaux comparatifs 2024 (KMAD)",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Contrôle l\'identité fiscale puis insère Cash Plus 2024."""\n    value = pd.Series(VALUES)\n    is_calcule = value["resultat_avant_impot"] - value["resultat_net"]\n    ecart = value["is_mad"] - is_calcule\n    if abs(ecart) > 1:\n        raise ValueError("L\'identité fiscale de Cash Plus 2024 est invalide.")\n\n    extraction = pd.DataFrame([VALUES])\n    extraction["is_calcule"] = is_calcule\n    extraction["ecart_identite_fiscale"] = ecart\n    extraction["precision_source_mad"] = 1_000\n    extraction.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = value[column]\n    row["societe_is"] = value["societe"]\n    for variable in VARIABLES:\n        row[variable] = value.get(variable, pd.NA)\n    row["is_mad"] = value["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(value.get(variable, pd.NA)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel RFA 2025 en KMAD"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = is_calcule\n    row["ecart_identite_fiscale"] = ecart\n\n    keep = ~((panel["societe"] == value["societe"]) & (panel["annee"] == 2024))\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(\n        extraction[\n            ["societe", "annee", "is_mad", "ecart_identite_fiscale"]\n        ].to_string(index=False)\n    )\n\n\nif __name__ == "__main__":\n    main()\n',
    '82_integrer_cmgp_2024.py': '"""Intégrer les comptes sociaux comparatifs 2024 de CMGP Group.\n\nSource : RFA officiel CMGP Group 2025 publié par l\'AMMC, comptes sociaux,\npages 106 à 111. Les montants sont en dirhams.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_cmgp_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_cmgp_2024.xlsx"\n\nVALUES = {\n    "societe": "CMGP GROUP",\n    "secteur": "Agriculture",\n    "annee": 2024,\n    "type_comptes_resolu": "sociaux",\n    "chiffre_affaires": 20_347_094.23,\n    "ebit": -82_839.16,\n    "ebitda": 275_648.84,\n    "resultat_financier": 102_809_049.17,\n    "resultat_avant_impot": 102_718_210.01,\n    "is_mad": 314_457.00,\n    "resultat_net": 102_403_753.01,\n    "total_actif": 2_274_317_058.08,\n    "capitaux_propres": 2_229_269_508.68,\n    "total_dettes": 45_047_549.40,\n    "dettes_financieres": 27_435_953.50,\n    "tresorerie_equivalents": 291_101_710.79,\n    "immobilisations_corporelles": 0.00,\n    "source": "RFA CMGP Group 2025, comptes sociaux comparatifs 2024",\n}\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide l\'identité fiscale et l\'identité bilan, puis insère la ligne."""\n    value = pd.Series(VALUES)\n    is_calcule = value["resultat_avant_impot"] - value["resultat_net"]\n    ecart = value["is_mad"] - is_calcule\n    ecart_bilan = (\n        value["total_actif"] - value["capitaux_propres"] - value["total_dettes"]\n    )\n    if abs(ecart) > 1 or abs(ecart_bilan) > 1:\n        raise ValueError("Une identité comptable de CMGP 2024 est invalide.")\n\n    extraction = pd.DataFrame([VALUES])\n    extraction["is_calcule"] = is_calcule\n    extraction["ecart_identite_fiscale"] = ecart\n    extraction["ecart_identite_bilan"] = ecart_bilan\n    extraction.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    row = pd.Series({column: pd.NA for column in panel.columns})\n    for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n        row[column] = value[column]\n    row["societe_is"] = value["societe"]\n    for variable in VARIABLES:\n        row[variable] = value.get(variable, pd.NA)\n    row["is_mad"] = value["is_mad"]\n    row["nombre_variables_prevalidees"] = sum(\n        pd.notna(value.get(variable, pd.NA)) for variable in VARIABLES\n    )\n    row["score_correspondance_nom"] = 1.0\n    row["methode_correspondance_nom"] = "comparatif officiel du RFA 2025"\n    row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n    row["is_implicite_mad"] = is_calcule\n    row["ecart_identite_fiscale"] = ecart\n\n    keep = ~((panel["societe"] == value["societe"]) & (panel["annee"] == 2024))\n    panel = pd.concat([panel[keep], row.to_frame().T], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(\n        extraction[\n            ["societe", "annee", "is_mad", "ecart_identite_fiscale",\n             "ecart_identite_bilan"]\n        ].to_string(index=False)\n    )\n\n\nif __name__ == "__main__":\n    main()\n',
    '83_integrer_tgcc_sgtm_2024.py': '"""Intégrer les comptes sociaux 2024 de TGCC et SGTM.\n\nSources officielles AMMC :\n- RFA TGCC 2025, colonnes comparatives sociales 2024 (montants en MAD) ;\n- Document de référence SGTM 2024/S1-2025 (montants en KMAD).\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_tgcc_sgtm_2024.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_tgcc_sgtm_2024.xlsx"\n\nROWS = [\n    {\n        "societe": "TGCC S.A",\n        "secteur": "Bâtiment et matériaux de construction",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 6_608_281_599.17,\n        "ebit": 678_892_131.35,\n        "ebitda": 853_590_157.79,\n        "resultat_financier": -23_501_776.27,\n        "resultat_avant_impot": 583_259_218.64,\n        "is_mad": 162_568_916.00,\n        "resultat_net": 420_690_302.64,\n        "total_actif": 6_658_560_361.81,\n        "capitaux_propres": 1_449_888_650.47,\n        "total_dettes": 5_208_671_711.34,\n        "dettes_financieres": 494_448_363.79,\n        "tresorerie_equivalents": 474_341_559.55,\n        "immobilisations_corporelles": 170_466_009.52,\n        "precision_source_mad": 0.01,\n        "source": "RFA TGCC 2025, comptes sociaux comparatifs 2024",\n    },\n    {\n        "societe": "SGTM S.A",\n        "secteur": "Bâtiment et matériaux de construction",\n        "annee": 2024,\n        "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 10_452_484_000.00,\n        "ebit": 1_129_422_000.00,\n        "ebitda": 1_220_667_000.00,\n        "resultat_financier": 1_053_000.00,\n        "resultat_avant_impot": 1_138_414_000.00,\n        "is_mad": 374_322_000.00,\n        "resultat_net": 764_092_000.00,\n        "total_actif": 9_881_398_000.00,\n        "capitaux_propres": 2_648_774_000.00,\n        "total_dettes": 7_232_624_000.00,\n        "dettes_financieres": 39_286_000.00,\n        "tresorerie_equivalents": 733_766_000.00,\n        "immobilisations_corporelles": 204_772_000.00,\n        "precision_source_mad": 1_000,\n        "source": "Document de référence SGTM 2024/S1-2025, comptes sociaux",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide les identités fiscales et bilancielles, puis insère les lignes."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = (\n        values["resultat_avant_impot"] - values["resultat_net"]\n    )\n    values["ecart_identite_fiscale"] = values["is_mad"] - values["is_calcule"]\n    values["ecart_identite_bilan"] = (\n        values["total_actif"]\n        - values["capitaux_propres"]\n        - values["total_dettes"]\n    )\n    if not values["ecart_identite_fiscale"].abs().le(1).all():\n        raise ValueError("Une identité fiscale TGCC/SGTM est invalide.")\n    if not values["ecart_identite_bilan"].abs().le(1).all():\n        raise ValueError("Une identité bilan TGCC/SGTM est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        row = pd.Series({column: pd.NA for column in panel.columns})\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(value[variable]) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "document officiel AMMC"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions["societe"], additions["annee"]))\n    keep = ~panel.apply(lambda r: (r["societe"], r["annee"]) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n\n    print(\n        values[\n            ["societe", "annee", "is_mad", "ecart_identite_fiscale",\n             "ecart_identite_bilan"]\n        ].to_string(index=False)\n    )\n\n\nif __name__ == "__main__":\n    main()\n',
    '84_integrer_lot_recent_2024_et_corriger_2025.py': '"""Compléter 2024 et corriger les périmètres 2025 de trois sociétés.\n\nSources : rapports financiers annuels officiels 2025.\n- Maroc Leasing : comptes sociaux PCEC, montants publiés en KMAD ;\n- Fenie Brossette : comptes sociaux en MAD ;\n- Label Vie : comptes consolidés en MAD, périmètre correspondant à l\'IS 2025\n  déjà présent dans la base.\n"""\n\nfrom pathlib import Path\nimport shutil\n\nimport pandas as pd\n\n\nOUT = Path("data/output")\nPANEL_FILE = OUT / "diagnostic_panel_is_financier.xlsx"\nEXTRACTION_FILE = OUT / "extraction_validee_lot_recent_2024_2025.xlsx"\nBACKUP_FILE = OUT / "diagnostic_panel_avant_lot_recent_2024_2025.xlsx"\n\nROWS = [\n    {\n        "societe": "Maroc Leasing", "secteur": "Sociétés de financement",\n        "annee": 2024, "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 379_187_000.00,  # Produit net bancaire.\n        "ebit": 183_385_000.00,  # Résultat courant PCEC.\n        "resultat_avant_impot": 174_971_000.00,\n        "is_mad": 69_667_000.00, "resultat_net": 105_304_000.00,\n        "source": "RFA Maroc Leasing 2025, comparatif social 2024 (KMAD)",\n    },\n    {\n        "societe": "Fenie Brossette", "secteur": "Distributeurs",\n        "annee": 2024, "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 698_037_146.33,\n        "ebit": 24_611_298.36,\n        "resultat_financier": -4_719_131.59,\n        "resultat_avant_impot": 19_804_698.61,\n        "is_mad": 5_397_221.00, "resultat_net": 14_407_477.61,\n        "source": "RFA Fenie Brossette 2025, comparatif social 2024",\n    },\n    {\n        "societe": "Fenie Brossette", "secteur": "Distributeurs",\n        "annee": 2025, "type_comptes_resolu": "sociaux",\n        "chiffre_affaires": 756_514_194.28,\n        "ebit": 32_235_739.39,\n        "resultat_financier": -6_040_164.04,\n        "resultat_avant_impot": 24_055_529.83,\n        "is_mad": 6_155_337.00, "resultat_net": 17_900_192.83,\n        "source": "RFA Fenie Brossette 2025, comptes sociaux",\n    },\n    {\n        "societe": "LABEL VIE", "secteur": "Distributeurs",\n        "annee": 2024, "type_comptes_resolu": "consolides",\n        "chiffre_affaires": 16_417_976_508.23,\n        "ebit": 803_599_896.06,\n        "resultat_financier": 43_902_736.25,\n        "resultat_avant_impot": 819_130_374.34,\n        "is_mad": 260_016_729.18, "resultat_net": 559_113_645.16,\n        "total_actif": 15_458_511_089.42,\n        "capitaux_propres": 3_409_746_949.01,\n        "total_dettes": 12_048_764_140.41,\n        "dettes_financieres": 5_723_611_615.42,\n        "source": "RFA Label Vie 2025, comparatif consolidé 2024",\n    },\n    {\n        "societe": "LABEL VIE", "secteur": "Distributeurs",\n        "annee": 2025, "type_comptes_resolu": "consolides",\n        "chiffre_affaires": 18_534_397_910.76,\n        "ebit": 838_715_916.89,\n        "resultat_financier": 43_086_765.51,\n        "resultat_avant_impot": 831_487_637.41,\n        "is_mad": 237_829_644.28, "resultat_net": 593_657_993.13,\n        "total_actif": 17_504_590_757.64,\n        "capitaux_propres": 3_670_153_999.90,\n        "total_dettes": 13_834_436_757.74,\n        "dettes_financieres": 6_391_365_262.29,\n        "source": "RFA Label Vie 2025, comptes consolidés",\n    },\n]\n\nVARIABLES = [\n    "capitaux_propres", "chiffre_affaires", "dettes_financieres", "ebit",\n    "ebitda", "immobilisations_corporelles", "impot_differe",\n    "resultat_avant_impot", "resultat_financier", "resultat_net",\n    "total_actif", "total_dettes", "tresorerie_equivalents",\n]\n\n\ndef main():\n    """Valide les identités et remplace les observations concernées."""\n    values = pd.DataFrame(ROWS)\n    for variable in VARIABLES:\n        if variable not in values:\n            values[variable] = pd.NA\n    values["is_calcule"] = values.resultat_avant_impot - values.resultat_net\n    values["ecart_identite_fiscale"] = values.is_mad - values.is_calcule\n    if not values.ecart_identite_fiscale.abs().le(1).all():\n        raise ValueError("Une identité fiscale du lot récent est invalide.")\n    values.to_excel(EXTRACTION_FILE, index=False)\n\n    workbook = {\n        sheet: pd.read_excel(PANEL_FILE, sheet_name=sheet)\n        for sheet in pd.ExcelFile(PANEL_FILE).sheet_names\n    }\n    panel = workbook["Panel provisoire"].copy()\n    additions = []\n    for _, value in values.iterrows():\n        # Préserve les variables existantes valides lors d\'une correction 2025.\n        old = panel[\n            (panel.societe == value.societe) & (panel.annee == value.annee)\n        ]\n        row = (\n            old.iloc[0].copy()\n            if not old.empty\n            else pd.Series({column: pd.NA for column in panel.columns})\n        )\n        for column in ["societe", "secteur", "annee", "type_comptes_resolu"]:\n            row[column] = value[column]\n        row["societe_is"] = value["societe"]\n        for variable in VARIABLES:\n            if pd.notna(value[variable]):\n                row[variable] = value[variable]\n        row["is_mad"] = value["is_mad"]\n        row["nombre_variables_prevalidees"] = sum(\n            pd.notna(row.get(variable, pd.NA)) for variable in VARIABLES\n        )\n        row["score_correspondance_nom"] = 1.0\n        row["methode_correspondance_nom"] = "comparatif officiel RFA 2025"\n        row["statut_perimetre_is"] = "vérifié_par_impôt_du_pdf"\n        row["is_implicite_mad"] = value["is_calcule"]\n        row["ecart_identite_fiscale"] = value["ecart_identite_fiscale"]\n        additions.append(row)\n\n    additions = pd.DataFrame(additions)\n    keys = set(zip(additions.societe, additions.annee))\n    keep = ~panel.apply(lambda r: (r.societe, r.annee) in keys, axis=1)\n    panel = pd.concat([panel[keep], additions], ignore_index=True)\n    panel = panel.sort_values(["societe", "annee"]).reset_index(drop=True)\n    if not BACKUP_FILE.exists():\n        shutil.copy2(PANEL_FILE, BACKUP_FILE)\n    with pd.ExcelWriter(PANEL_FILE, engine="openpyxl") as writer:\n        panel.to_excel(writer, sheet_name="Panel provisoire", index=False)\n        for sheet, frame in workbook.items():\n            if sheet != "Panel provisoire":\n                frame.to_excel(writer, sheet_name=sheet, index=False)\n    print(values[[\n        "societe", "annee", "type_comptes_resolu", "is_mad",\n        "ecart_identite_fiscale"\n    ]].to_string(index=False))\n\n\nif __name__ == "__main__":\n    main()\n',
}


def list_scripts() -> None:
    """Affiche les étapes historiques disponibles dans ce regroupement."""
    for script_name in sorted(SCRIPTS):
        print(script_name)


def run_script(script_name: str) -> None:
    """Exécute un script historique dans un espace de noms isolé."""
    normalized = script_name if script_name.endswith(".py") else f"{script_name}.py"
    if normalized not in SCRIPTS:
        choices = ", ".join(sorted(SCRIPTS))
        raise SystemExit(f"Script inconnu : {script_name}\nChoix disponibles : {choices}")

    previous_directory = Path.cwd()
    os.chdir(PROJECT_ROOT)
    namespace = {
        "__name__": "__main__",
        "__file__": str(PROJECT_ROOT / normalized),
        "__package__": None,
    }
    try:
        source = SCRIPTS[normalized]
        exec(compile(source, namespace["__file__"], "exec"), namespace)
    finally:
        os.chdir(previous_directory)


def complete_priority_2024() -> None:
    """Compléter un premier lot 2024 vérifié sans écraser la base v26.

    Les montants proviennent des colonnes comparatives des publications 2025.
    Seules les cases encore vides sont complétées. Les valeurs d'IS et leur
    statut ne sont pas modifiés par cette opération.
    """
    output_dir = PROJECT_ROOT / "data" / "output"
    source_xlsx = output_dir / "base_is_financiere_finale_v26.xlsx"
    source_csv = output_dir / "panel_historique_final_v26.csv"
    target_xlsx = output_dir / "base_is_financiere_finale_v27.xlsx"
    target_csv = output_dir / "panel_historique_final_v27.csv"
    trace_file = output_dir / "controle_completion_prioritaire_2024_v27.xlsx"

    # Les cinq variables centrales sont renseignées dans le même périmètre
    # comptable que l'IS déjà associé à l'observation entreprise-année.
    verified = [
        {
            "societe": "Balima",
            "annee": 2024,
            "type_comptes_resolu": "consolides",
            "resultat_net": 14_280_669.00,
            "capitaux_propres": 128_892_668.00,
            "resultat_avant_impot": 20_777_751.00,
            "chiffre_affaires": 63_152_948.00,
            "immobilisations_corporelles": 87_272_662.00,
            "source": "RFA Balima 2025, comptes consolidés comparatifs 2024",
            "pages": "p.44-45 et p.60",
        },
        {
            "societe": "Microdata",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 67_814_205.42,
            "capitaux_propres": 193_090_661.08,
            "resultat_avant_impot": 91_955_293.42,
            "chiffre_affaires": 900_445_777.78,
            "immobilisations_corporelles": 14_079_604.56,
            "source": "RFA Microdata 2025, comptes sociaux comparatifs 2024",
            "pages": "p.14-15 et états sociaux p.21-24",
        },
        {
            "societe": "Unimer",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": -23_508_152.99,
            "capitaux_propres": 1_532_049_342.84,
            "resultat_avant_impot": -20_822_670.99,
            "chiffre_affaires": 806_449_256.64,
            "immobilisations_corporelles": 147_870_937.92,
            "source": "RFA Unimer 2025, comptes sociaux comparatifs 2024",
            "pages": "p.48-51",
            "corrections_autorisees": {
                "chiffre_affaires": (
                    "La valeur antérieure de 61 M MAD provenait des numéros "
                    "de pages 60-61 ; le CPC social publie 806 449 256,64 MAD."
                )
            },
        },
        {
            "societe": "DISTY RFA",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 19_364_056.78,
            "capitaux_propres": 175_625_645.78,
            "resultat_avant_impot": 22_293_214.78,
            "chiffre_affaires": 547_834_555.13,
            "immobilisations_corporelles": 2_163_010.08,
            "source": "RFA Disty Technologies 2025, comptes sociaux comparatifs 2024",
            "pages": "p.40-49",
        },
        {
            "societe": "DELTA HOLDING S.A",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 176_151_674.63,
            "capitaux_propres": 1_781_003_527.76,
            "resultat_avant_impot": 185_643_175.63,
            "chiffre_affaires": 64_222_892.42,
            "immobilisations_corporelles": 16_508_148.97,
            "source": "RFA Delta Holding 2025, comptes sociaux comparatifs 2024",
            "pages": "p.25-28",
            "corrections_autorisees": {
                "resultat_net": (
                    "Le CPC social 2024 publie 176 151 674,63 MAD ; avec le "
                    "RCAI et l'IS existant, l'identité fiscale est exacte."
                ),
                "capitaux_propres": (
                    "Le bilan social comparatif 2024 publie "
                    "1 781 003 527,76 MAD."
                ),
            },
        },
        {
            "societe": "Atlanta",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 456_350_915.23,
            "capitaux_propres": 4_029_546_016.08,
            "resultat_avant_impot": 511_264_379.23,
            # Le chiffre d'affaires d'une assurance n'est pas forcé à partir
            # des produits totaux, qui ne sont pas directement comparables.
            "chiffre_affaires": pd.NA,
            "immobilisations_corporelles": 116_051_432.93,
            "source": "RFA AtlantaSanad 2025, comptes sociaux comparatifs 2024",
            "pages": "p.120-124",
        },
        {
            "societe": "Cosumar",
            "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 856_457_574.42,
            "capitaux_propres": 4_216_647_389.13,
            "resultat_avant_impot": 1_206_407_816.42,
            "chiffre_affaires": 9_293_598_547.40,
            "immobilisations_corporelles": 1_836_204_732.82,
            "source": "RFA Cosumar 2023, comptes sociaux comparatifs 2022",
            "pages": "p.193-195 du rapport (PDF p.97-98)",
            "corrections_autorisees": {
                "capitaux_propres": "Remplacement par le total des capitaux propres du bilan social.",
            },
        },
        {
            "societe": "Microdata",
            "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 42_613_398.37,
            "capitaux_propres": 167_193_647.01,
            "resultat_avant_impot": 62_682_699.37,
            "chiffre_affaires": 694_841_840.09,
            "immobilisations_corporelles": 15_156_203.53,
            "source": "RFA Microdata 2023, comptes sociaux comparatifs 2022",
            "pages": "PDF p.45-48",
            "corrections_autorisees": {
                "immobilisations_corporelles": (
                    "Le bilan social publie une valeur nette de 15 156 203,53 MAD."
                ),
            },
        },
        {
            "societe": "Microdata",
            "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 57_202_808.65,
            "capitaux_propres": 182_396_455.66,
            "resultat_avant_impot": 80_474_971.65,
            "chiffre_affaires": 751_169_851.53,
            "immobilisations_corporelles": 14_511_031.48,
            "source": "RFA Microdata 2024, comptes sociaux comparatifs 2023",
            "pages": "PDF p.20-24",
            "corrections_autorisees": {
                "chiffre_affaires": (
                    "Remplacement de la valeur arrondie par le montant exact du CPC social."
                ),
            },
        },
        {
            "societe": "Unimer",
            "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 33_041_450.96,
            "capitaux_propres": 1_564_261_823.89,
            "resultat_avant_impot": 45_442_423.96,
            "chiffre_affaires": 897_687_894.27,
            "immobilisations_corporelles": 173_047_613.41,
            "source": "RFA Unimer 2023, comptes sociaux comparatifs 2022",
            "pages": "PDF p.21-22",
            "corrections_autorisees": {
                "immobilisations_corporelles": (
                    "Correction d'un facteur 1 000 et sélection de la colonne nette comparative."
                ),
            },
        },
        {
            "societe": "Unimer",
            "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 14_123_431.94,
            "capitaux_propres": 1_566_971_375.83,
            "resultat_avant_impot": 20_314_000.94,
            "chiffre_affaires": 904_614_741.30,
            "immobilisations_corporelles": 156_988_098.21,
            "source": "RFA Unimer 2024, comptes sociaux comparatifs 2023",
            "pages": "PDF p.21-22",
            "corrections_autorisees": {
                "capitaux_propres": "Correction d'un facteur 1 000 issu de l'unité mal détectée.",
                "immobilisations_corporelles": (
                    "Correction d'un facteur 1 000 et sélection de la valeur nette."
                ),
            },
        },
        {
            "societe": "Lydec",
            "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 11_023_665.73,
            "capitaux_propres": 1_779_636_817.98,
            "resultat_avant_impot": 91_357_868.73,
            "chiffre_affaires": 7_380_908_784.86,
            "immobilisations_corporelles": 54_186_092.91,
            "source": "RFA Lydec 2023, comptes sociaux comparatifs 2022",
            "pages": "PDF p.112-113",
            "corrections_autorisees": {
                "chiffre_affaires": (
                    "La valeur antérieure provenait d'un indicateur arrondi en MDH ; "
                    "le montant retenu est la somme des ventes publiée dans le CPC social."
                ),
            },
        },
        {
            "societe": "Lydec",
            "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 38_386_450.93,
            "capitaux_propres": 1_818_023_268.91,
            "resultat_avant_impot": 165_694_775.75,
            "chiffre_affaires": 7_598_475_749.67,
            "immobilisations_corporelles": 57_708_422.14,
            "source": "RFA Lydec 2023, comptes sociaux 2023",
            "pages": "PDF p.112-113",
            "corrections_autorisees": {
                "chiffre_affaires": (
                    "La valeur antérieure était un indicateur arrondi mal mis à l'échelle ; "
                    "le CPC social publie les deux composantes des ventes."
                ),
            },
        },
        {
            "societe": "Risma",
            "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 233_324_339.41,
            "capitaux_propres": 2_151_334_485.08,
            "resultat_avant_impot": 235_634_865.64,
            "chiffre_affaires": 889_035_566.53,
            "immobilisations_corporelles": 1_827_128_670.64,
            "source": "RFA Risma 2024, comptes sociaux comparatifs 2023",
            "pages": "p.98-101 du rapport (PDF p.50-51)",
            "corrections_autorisees": {
                "immobilisations_corporelles": (
                    "La valeur antérieure ne correspondait pas à la colonne nette "
                    "comparative du bilan social de Risma SA."
                ),
            },
        },
        {
            "societe": "Managem",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 215_924_925.23,
            "capitaux_propres": 6_360_493_281.12,
            "resultat_avant_impot": 251_343_203.23,
            "chiffre_affaires": 467_157_384.92,
            "immobilisations_corporelles": 64_022_487.37,
            "source": "RFA Managem 2025, comptes sociaux comparatifs 2024",
            "pages": "p.140-143 du rapport (PDF p.71-72)",
            "corrections_autorisees": {
                "capitaux_propres": (
                    "La valeur négative antérieure était une extraction parasite ; "
                    "le total du bilan social est 6 360 493 281,12 MAD."
                ),
            },
        },
        {
            "societe": "SMI",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 397_108_594.01,
            "capitaux_propres": 1_660_223_158.08,
            "resultat_avant_impot": 588_164_741.01,
            "chiffre_affaires": 1_566_033_534.59,
            "immobilisations_corporelles": 515_420_144.78,
            "source": "RFA SMI 2025, comptes sociaux 2025",
            "pages": "p.84-87 du rapport (PDF p.43-44)",
            "corrections_autorisees": {
                "resultat_net": "Remplacement du montant arrondi par le montant exact du CPC social.",
                "capitaux_propres": "Remplacement du montant arrondi par le total exact du bilan social.",
                "chiffre_affaires": "Remplacement du montant arrondi par le montant exact du CPC social.",
            },
        },
        {
            "societe": "LABEL VIE",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 593_657_993.13,
            "capitaux_propres": 3_670_153_999.90,
            "resultat_avant_impot": 831_487_637.41,
            "chiffre_affaires": 18_534_397_910.76,
            "immobilisations_corporelles": 4_150_790_956.20,
            "source": "RFA Label Vie 2025, comptes consolidés 2025",
            "pages": "p.104-106 du rapport (PDF p.53-54)",
        },
        {
            "societe": "MINIERE TOUISSIT",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 203_399_077.93,
            "capitaux_propres": 898_404_885.10,
            "resultat_avant_impot": 325_037_385.93,
            "chiffre_affaires": 691_209_425.13,
            "immobilisations_corporelles": 516_547_421.04,
            "source": "RFA Minière Touissit 2025, comptes sociaux 2025",
            "pages": "p.76-79 du rapport (PDF p.39-40)",
            "corrections_autorisees": {
                "resultat_net": "La valeur -2 provenait du numéro de renvoi (2), pas du résultat net.",
                "resultat_avant_impot": (
                    "Le total de l'exercice inclut les opérations concernant les exercices précédents."
                ),
                "immobilisations_corporelles": (
                    "Remplacement du montant brut par la valeur nette du bilan social."
                ),
            },
        },
        {
            "societe": "SNEP",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": -192_455_323.51,
            "capitaux_propres": 535_071_599.49,
            "resultat_avant_impot": -190_564_625.51,
            "chiffre_affaires": 745_691_524.57,
            "immobilisations_corporelles": 572_538_250.51,
            "source": "RFA SNEP 2025, comptes sociaux 2025",
            "pages": "p.66-69 du rapport (PDF p.34-35)",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur 2024 arrondie par le résultat social 2025.",
                "capitaux_propres": "Remplacement par le total des capitaux propres du bilan social 2025.",
                "resultat_avant_impot": "Remplacement par le total 2025 publié dans le CPC social.",
                "immobilisations_corporelles": "Remplacement du montant brut par la valeur nette 2025.",
            },
        },
        {
            "societe": "Maghreb Oxygène",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 8_493_001.13,
            "capitaux_propres": 261_022_100.75,
            "resultat_avant_impot": 9_911_380.13,
            "chiffre_affaires": 332_350_856.51,
            "immobilisations_corporelles": 255_788_546.70,
            "source": "RFA Maghreb Oxygène 2025, comptes sociaux 2025",
            "pages": "p.24-26 du rapport (PDF p.26-28)",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure était un montant mal extrait et mal mis à l'échelle.",
                "immobilisations_corporelles": "Remplacement du montant brut par la valeur nette du bilan social.",
            },
        },
        {
            "societe": "Rebab Company",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 1_054_255.05,
            "capitaux_propres": 25_864_154.36,
            "resultat_avant_impot": 1_057_255.05,
            # La rubrique chiffre d'affaires est vide dans le CPC : il s'agit
            # d'un zéro structurel, les 30 000 MAD étant classés en autres produits.
            "chiffre_affaires": 0.00,
            # Aucun actif corporel n'est publié ; l'ancien montant appartenait
            # aux immobilisations financières (titres de participation).
            "immobilisations_corporelles": 0.00,
            "source": "RFA Rebab Company 2025, comptes sociaux 2025",
            "pages": "PDF p.21-24",
            "corrections_autorisees": {
                "resultat_net": "Remplacement du montant arrondi et signé à tort par le total du CPC social.",
                "resultat_avant_impot": "Remplacement du montant arrondi par le total exact du CPC social.",
                "immobilisations_corporelles": (
                    "La valeur antérieure correspondait aux immobilisations financières, pas corporelles."
                ),
            },
        },
        {
            "societe": "AGMA",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 71_027_537.51,
            "capitaux_propres": 153_612_030.91,
            "resultat_avant_impot": 93_667_265.11,
            "chiffre_affaires": 186_607_885.22,
            "immobilisations_corporelles": 12_143_733.12,
            "source": "RFA AGMA 2025, comptes sociaux 2025 (bilan contrôlé visuellement)",
            "pages": "PDF p.13-15",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure était le résultat 2024 arrondi du tableau comparatif.",
                "capitaux_propres": "La valeur antérieure était celle de 2024 arrondie.",
                "resultat_avant_impot": "La valeur antérieure était le RCAI 2024 arrondi.",
                "chiffre_affaires": "La valeur antérieure était le chiffre d'affaires 2024 arrondi.",
            },
        },
        {
            "societe": "Risma",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 180_639_924.32,
            "capitaux_propres": 2_256_730_359.73,
            "resultat_avant_impot": 186_561_593.58,
            "chiffre_affaires": 957_104_462.96,
            "immobilisations_corporelles": 2_006_268_846.31,
            "source": "RFA Risma 2025, comptes sociaux 2025",
            "pages": "p.96-100 du rapport (PDF p.49-50)",
            "corrections_autorisees": {
                "resultat_net": "La valeur 16,29 était un ratio ou un montant parasite, pas le résultat net.",
                "capitaux_propres": "Remplacement de la valeur 2024 par le total du bilan social 2025.",
                "immobilisations_corporelles": "Remplacement de la valeur nette 2024 par celle de 2025.",
            },
        },
        {
            "societe": "STOKVIS",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 18_030_296.39,
            "capitaux_propres": 67_623_151.90,
            "resultat_avant_impot": 18_067_617.39,
            "chiffre_affaires": 12_447_476.34,
            "immobilisations_corporelles": 386_100.33,
            "source": "RFA Stokvis Nord Afrique 2025, comptes sociaux 2025",
            "pages": "bilan et CPC sociaux, PDF p.10-13; immobilisations nettes PDF p.10",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur -2 était une extraction parasite ; le CPC social publie "
                    "un résultat net de 18 030 296,39 MAD."
                ),
                "immobilisations_corporelles": (
                    "La valeur antérieure de 17 847 018,76 MAD correspondait au brut "
                    "d'ouverture ; le bilan social 2025 publie un net de 386 100,33 MAD."
                ),
            },
        },
        {
            "societe": "Sothema",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 325_360_568.66,
            "capitaux_propres": 2_232_402_013.24,
            "resultat_avant_impot": 525_976_330.66,
            "chiffre_affaires": 3_038_826_399.81,
            "immobilisations_corporelles": 392_575_324.08,
            "source": "RFA Sothema 2025, comptes sociaux 2025",
            "pages": "bilan social PDF p.55; CPC social PDF p.56",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur antérieure ne correspondait pas au résultat net social 2025 ; "
                    "le CPC certifié publie 325 360 568,66 MAD."
                ),
                "immobilisations_corporelles": (
                    "La valeur antérieure de 1 108 489 109,84 MAD était le brut "
                    "d'ouverture ; le bilan social publie un net 2025 de 392 575 324,08 MAD."
                ),
            },
        },
        {
            "societe": "Lesieur cristal",
            "annee": 2025,
            # La ligne source était étiquetée « consolidés », alors que son IS
            # de 74 601 350 MAD est celui du CPC social certifié.
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": -50_266_102.93,
            "capitaux_propres": 1_505_166_204.75,
            "resultat_avant_impot": 24_335_247.07,
            "chiffre_affaires": 4_740_439_473.92,
            "immobilisations_corporelles": 440_539_319.56,
            "source": "RFA Lesieur Cristal 2025, comptes sociaux 2025",
            "pages": "bilan social PDF p.70; CPC social PDF p.71",
            "corrections_autorisees": {
                "resultat_net": "Remplacement du montant social arrondi par la valeur exacte du CPC certifié.",
                "capitaux_propres": (
                    "La valeur antérieure mélangeait les capitaux propres sociaux avec les "
                    "capitaux propres assimilés ; le total A social est retenu."
                ),
                "chiffre_affaires": "Remplacement du montant social arrondi par la valeur exacte du CPC.",
                "immobilisations_corporelles": (
                    "La valeur antérieure provenait d'un autre périmètre ou d'un tableau brut ; "
                    "le bilan social publie un net de 440 539 319,56 MAD."
                ),
            },
        },
        {
            "societe": "Attijari wafa bank",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 7_649_292_000.00,
            "capitaux_propres": 56_357_157_000.00,
            "resultat_avant_impot": 11_538_939_000.00,
            # Pour une banque, le produit net bancaire remplace le chiffre
            # d'affaires afin de mesurer le revenu de l'activité principale.
            "chiffre_affaires": 19_585_813_000.00,
            "immobilisations_corporelles": 3_975_345_000.00,
            "source": "RFA Attijariwafa bank 2025, comptes sociaux 2025 (KMAD)",
            "pages": "états sociaux PDF p.119-121; indicateurs sociaux PDF p.133",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur antérieure de 22 226 671 000 MAD provenait d'un autre "
                    "agrégat ; le CPC social certifié publie 7 649 292 000 MAD."
                ),
            },
        },
        {
            "societe": "Auto hall",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 104_436_346.20,
            "capitaux_propres": 1_659_905_010.86,
            "resultat_avant_impot": 169_071_434.20,
            "chiffre_affaires": 4_445_234_884.58,
            "immobilisations_corporelles": 330_088_942.11,
            "source": "RFA Auto Hall 2025, comptes sociaux 2025",
            "pages": "bilan social PDF p.46; CPC social PDF p.47",
            "corrections_autorisees": {
                "capitaux_propres": (
                    "La valeur antérieure correspondait au seul capital social ; "
                    "le total A du passif social est retenu."
                ),
                "resultat_avant_impot": (
                    "La valeur antérieure était le total des capitaux propres mal classé ; "
                    "le RCAI du CPC social est 169 071 434,20 MAD."
                ),
                "immobilisations_corporelles": (
                    "La valeur antérieure était le brut d'ouverture du tableau des mouvements ; "
                    "le bilan social publie un net 2025 de 330 088 942,11 MAD."
                ),
            },
        },
        # Chiffres d'affaires sociaux historiques d'IB Maroc.com, relevés dans
        # les CPC publiés et leurs colonnes comparatives.
        {
            "societe": "IB Maroc.com", "annee": 2008,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 220_375_152.90,
            "source": "États sociaux IB Maroc.com 2009, comparatif 2008",
            "pages": "PDF p.2",
        },
        {
            "societe": "IB Maroc.com", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 314_457_278.82,
            "source": "États sociaux IB Maroc.com 2009",
            "pages": "PDF p.2",
        },
        {
            "societe": "IB Maroc.com", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 231_219_621.70,
            "source": "États sociaux IB Maroc.com 2011, comparatif 2010",
            "pages": "PDF p.2",
        },
        # Mutandis publie à la fois des comptes sociaux et consolidés. Pour
        # 2020-2021, le chiffre d'affaires ci-dessous provient exclusivement
        # du CPC de la société mère, afin de conserver le périmètre de l'IS.
        {
            "societe": "MUTANDIS SCA", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 33_338_339.17,
            "source": "RFA Mutandis SCA 2021, comptes sociaux, comparatif 2020",
            "pages": "PDF p.35 et p.44",
        },
        {
            "societe": "MUTANDIS SCA", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 52_662_611.70,
            "source": "RFA Mutandis SCA 2021, comptes sociaux",
            "pages": "PDF p.35 et p.44",
        },
        # En 2024, l'observation fiscale du panel est consolidée : le montant
        # retenu est donc le chiffre d'affaires consolidé, publié en KMAD.
        {
            "societe": "MUTANDIS SCA", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_116_550_000.00,
            "source": "RFA Mutandis SCA 2024, comptes consolidés (KMAD)",
            "pages": "PDF p.42",
        },
        {
            "societe": "CGI", "annee": 2007,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 926_986_000.00,
            "source": "États sociaux CGI 2008, colonne comparative 2007 (KDH)",
            "pages": "PDF p.3",
        },
        {
            "societe": "M2M", "annee": 2007,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 92_646_659.56,
            "source": "Résultats annuels consolidés M2M Group 2008, comparatif 2007",
            "pages": "PDF p.1",
        },
        {
            "societe": "Cosumar", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_241_920_127.19,
            "source": "États sociaux Cosumar 2010, colonne comparative 2009",
            "pages": "PDF p.2",
        },
        {
            "societe": "Auto Nejma", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 2_216_431_383.09,
            "source": "RFA Auto Nejma 2021, CPC social comparatif 2020",
            "pages": "PDF p.41 et p.49",
        },
        {
            "societe": "Lesieur cristal", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 3_803_090_061.28,
            "source": "RFA Lesieur Cristal 2021, CPC social comparatif 2020",
            "pages": "PDF p.42",
        },
        {
            "societe": "Lesieur cristal", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_415_351_439.06,
            "source": "RFA Lesieur Cristal 2021, CPC social",
            "pages": "PDF p.42",
        },
        {
            "societe": "Lesieur cristal", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_986_266_228.07,
            "source": "RFA Lesieur Cristal 2023, CPC social comparatif 2022",
            "pages": "PDF p.57",
        },
        {
            "societe": "DISTY RFA", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 456_071_359.39,
            "source": "RFA Disty Technologies 2022, CPC social comparatif 2021",
            "pages": "PDF p.19",
        },
        {
            "societe": "SODEP-Marsa Maroc", "annee": 2022,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_949_069_000.00,
            "source": "RFA Marsa Maroc 2023, compte consolidé comparatif 2022 (KMAD)",
            "pages": "PDF p.107",
        },
        {
            "societe": "Rebab Company", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 30_000.00,
            "source": "RFA Rebab Company 2025, CPC social comparatif 2024",
            "pages": "PDF p.23",
        },
        {
            "societe": "Auto hall", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 3_652_632_674.61,
            "source": "RFA Auto Hall 2025, CPC social comparatif 2024",
            "pages": "PDF p.47",
        },
        {
            "societe": "Risma", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 957_681_450.56,
            "source": "RFA Risma 2025, états sociaux, historique 2023-2025",
            "pages": "PDF p.60",
        },
        {
            "societe": "Sothema", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 2_644_071_649.88,
            "source": "RFA Sothema 2025, chiffre d'affaires social comparatif 2024",
            "pages": "PDF p.46-47",
        },
        {
            "societe": "CTM", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 321_285_799.89,
            "source": "États sociaux CTM 2011, ESG comparatif 2010",
            "pages": "PDF p.1",
        },
        {
            "societe": "SCE", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 223_157_349.49,
            "source": "États sociaux SCE 2011, CPC comparatif 2010",
            "pages": "PDF p.2",
        },
        {
            "societe": "Lydec", "annee": 2011,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_776_802_096.32,
            "source": "États sociaux Lydec 2012, CPC comparatif 2011",
            "pages": "PDF p.2",
        },
        {
            "societe": "MarocTelecom", "annee": 2012,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 22_267_626_000.00,
            "source": "Comptes sociaux Maroc Telecom 2013, comparatif 2012 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Colorado", "annee": 2013,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 559_694_500.66,
            "source": "États sociaux Colorado 2014, CPC comparatif 2013",
            "pages": "PDF p.2",
        },
        {
            "societe": "Managem", "annee": 2013,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 171_235_124.35,
            "source": "États sociaux Managem 2014, CPC comparatif 2013",
            "pages": "PDF p.2",
        },
        {
            "societe": "Managem", "annee": 2014,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 171_703_119.83,
            "source": "États sociaux Managem 2015, CPC comparatif 2014",
            "pages": "PDF p.5",
        },
        {
            "societe": "Managem", "annee": 2015,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 185_692_932.09,
            "source": "États sociaux Managem 2016, CPC comparatif 2015",
            "pages": "PDF p.2",
        },
        {
            "societe": "DELATTRE LEVIVIER MAROC", "annee": 2014,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 689_538_197.42,
            "source": "États sociaux DLM 2015, CPC comparatif 2014",
            "pages": "PDF p.2",
        },
        {
            "societe": "DELATTRE LEVIVIER MAROC", "annee": 2015,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 757_382_048.45,
            "source": "États sociaux DLM 2016, CPC comparatif 2015",
            "pages": "PDF p.1",
        },
        {
            "societe": "Microdata", "annee": 2015,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 364_381_171.51,
            "source": "États sociaux Microdata 2016, CPC comparatif 2015",
            "pages": "PDF p.1",
        },
        {
            "societe": "CTM", "annee": 2016,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 484_506_753.31,
            "source": "États sociaux CTM 2017, CPC comparatif 2016",
            "pages": "PDF p.1-2",
        },
        {
            "societe": "IMMORENTE INVEST", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 24_189_971.03,
            "source": "RFA Immorente Invest 2021, CPC social comparatif 2020",
            "pages": "PDF p.8",
        },
        # Pour les établissements financiers, le PNB remplace le chiffre
        # d'affaires. Pour l'assurance, les primes acquises constituent le
        # proxy d'activité sectoriel. Ces conventions sont tracées ci-dessous.
        {
            "societe": "BMCI", "annee": 2007,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_330_156_000.00,
            "source": "Comptes consolidés BMCI 2008, PNB comparatif 2007 (KMAD)",
            "pages": "PDF p.7",
        },
        {
            "societe": "ONA", "annee": 2007,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 222_355_509.07,
            "source": "États sociaux ONA 2008, chiffre d'affaires comparatif 2007",
            "pages": "PDF p.4",
        },
        {
            "societe": "CIH", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_234_865_000.00,
            "source": "États sociaux CIH 2011, PNB comparatif 2010 (KMAD)",
            "pages": "PDF p.3",
        },
        {
            "societe": "Atlanta", "annee": 2014,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_574_376_346.84,
            "source": "États sociaux Atlanta 2015, primes acquises comparatives 2014",
            "pages": "PDF p.2",
        },
        {
            "societe": "Atlanta", "annee": 2015,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_744_180_217.29,
            "source": "États sociaux Atlanta 2015, primes acquises 2015",
            "pages": "PDF p.2",
        },
        {
            "societe": "Attijari wafa bank", "annee": 2016,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 14_235_602_000.00,
            "source": "États sociaux Attijariwafa bank 2016, PNB (KMAD)",
            "pages": "PDF p.2 et p.11",
        },
        {
            "societe": "Attijari wafa bank", "annee": 2018,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 12_186_555_000.00,
            "source": "RFA Attijariwafa bank 2019, PNB social comparatif 2018 (KMAD)",
            "pages": "PDF p.129-130",
        },
        {
            "societe": "CFG", "annee": 2019,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 169_250_000.00,
            "source": "États sociaux CFG Bank 2020, PNB comparatif 2019 (KMAD)",
            "pages": "PDF p.37 et p.39",
        },
        {
            "societe": "SALAFIN", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 366_714_000.00,
            "source": "États sociaux Salafin 2021, PNB comparatif 2020 (KMAD)",
            "pages": "PDF p.21-22",
        },
        {
            "societe": "SALAFIN", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 389_127_000.00,
            "source": "États sociaux Salafin 2022, PNB comparatif 2021 (KMAD)",
            "pages": "PDF p.20-21",
        },
        {
            "societe": "Crédit du Maroc", "annee": 2023,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_926_916_000.00,
            "source": "RFA Crédit du Maroc 2024, PNB consolidé comparatif 2023 (KMAD)",
            "pages": "PDF p.14",
        },
        {
            "societe": "BMCI", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_788_722_000.00,
            "source": "RFA BMCI 2025, PNB consolidé comparatif 2024 (KMAD)",
            "pages": "PDF p.15",
        },
        {
            "societe": "Crédit du Maroc", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_303_182_000.00,
            "source": "RFA Crédit du Maroc 2025, PNB consolidé comparatif 2024 (KMAD)",
            "pages": "PDF p.13",
        },
        {
            "societe": "CTM", "annee": 2018,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 375_404_000.00,
            "source": "RFA CTM 2019, immobilisations corporelles nettes sociales comparatives (KDH)",
            "pages": "PDF p.57",
        },
        {
            "societe": "SRM", "annee": 2018,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 1_037_851.88,
            "source": "RFA SRM 2019, bilan social comparatif 2018",
            "pages": "PDF p.106",
        },
        {
            "societe": "SRM", "annee": 2019,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 787_466.02,
            "source": "RFA SRM 2020, bilan social comparatif 2019",
            "pages": "PDF p.6",
        },
        {
            "societe": "Aluminium du Maroc", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 83_877_191.95,
            "source": "RFA Aluminium du Maroc 2021, bilan social comparatif 2020",
            "pages": "PDF p.18",
        },
        {
            "societe": "SMI", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 641_444_515.88,
            "source": "RFA SMI 2022, bilan social comparatif 2021",
            "pages": "PDF p.33",
        },
        {
            "societe": "Wafa Assurance", "annee": 2023,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 243_861_000.00,
            "source": "RFA Wafa Assurance 2024, immeubles d'exploitation et autres immobilisations corporelles consolidés comparatifs (KMAD)",
            "pages": "PDF p.16",
        },
        {
            "societe": "ALLIANCES", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 686_231_000.00,
            "source": "RFA Alliances 2025, bilan consolidé comparatif 2024 (KMAD)",
            "pages": "PDF p.21",
        },
        {
            "societe": "CTM", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 358_399_739.84,
            "source": "RFA CTM 2025, bilan social comparatif 2024",
            "pages": "PDF p.52",
        },
        {
            "societe": "SMI", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 539_719_025.86,
            "source": "RFA SMI 2025, bilan social comparatif 2024",
            "pages": "PDF p.43",
        },
        {
            "societe": "SNEP", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 587_613_705.09,
            "source": "RFA SNEP 2025, bilan social comparatif 2024",
            "pages": "PDF p.34",
        },
        {
            "societe": "ALLIANCES", "annee": 2019,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 46_865_734.28,
            "source": "RFA Alliances 2020, bilan social comparatif 2019",
            "pages": "PDF p.20",
        },
        {
            "societe": "Aluminium du Maroc", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 79_502_285.39,
            "source": "RFA Aluminium du Maroc 2021, bilan social 2021",
            "pages": "PDF p.18",
        },
        {
            "societe": "M2M", "annee": 2021,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 4_295_960.00,
            "source": "RFA M2M 2022, bilan consolidé comparatif 2021",
            "pages": "PDF p.59",
        },
        {
            "societe": "Risma", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 43_811_149.78,
            "source": "RFA Risma 2022, bilan social comparatif 2021",
            "pages": "PDF p.68",
        },
        {
            "societe": "Risma", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 46_009_692.78,
            "source": "RFA Risma 2022, bilan social 2022",
            "pages": "PDF p.68",
        },
        {
            "societe": "Managem", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 70_715_556.29,
            "source": "RFA Managem 2023, bilan social comparatif 2022",
            "pages": "PDF p.68",
        },
        {
            "societe": "SMI", "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 555_585_825.59,
            "source": "RFA SMI 2024, bilan social comparatif 2023",
            "pages": "PDF p.42",
        },
        {
            "societe": "LABEL VIE", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 7_487_400_000.00,
            "source": "RFA Label Vie 2025, immobilisations corporelles nettes IFRS comparatives 2024 (MMAD)",
            "pages": "PDF p.84",
        },
        {
            "societe": "MUTANDIS SCA", "annee": 2017,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 382_757_000.00,
            "source": "RFA Mutandis 2018, tableau consolidé des immobilisations comparatif 2017 (KMAD)",
            "pages": "PDF p.1, annexe consolidée",
        },
        {
            "societe": "Maghrebail", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 20_589_000.00,
            "source": "RFA Maghrebail 2023, bilan social comparatif 2022 (KMAD)",
            "pages": "PDF p.37",
        },
        # Capitaux propres historiques manquants, relevés au passif des bilans
        # sociaux ou consolidés selon le périmètre de chaque observation.
        {
            "societe": "Samir", "annee": 2008,
            "type_comptes_resolu": "consolides",
            "capitaux_propres": 4_295_083_000.00,
            "source": "Comptes consolidés IFRS SAMIR 2008 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "MarocTelecom", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "capitaux_propres": 17_781_282_000.00,
            "source": "États sociaux Itissalat Al-Maghrib 2009 (KMAD)",
            "pages": "PDF p.2 et p.4",
        },
        {
            "societe": "Samir", "annee": 2011,
            "type_comptes_resolu": "consolides",
            "capitaux_propres": 5_191_511_000.00,
            "source": "Comptes consolidés IFRS SAMIR 2011 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Lesieur cristal", "annee": 2013,
            "type_comptes_resolu": "consolides",
            "capitaux_propres": 1_461_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2014, comparatif 2013 (MDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "HPS", "annee": 2023,
            "type_comptes_resolu": "consolides",
            "capitaux_propres": 757_160_757.00,
            "source": "RFA HPS 2023, bilan consolidé",
            "pages": "PDF p.39",
        },
        {
            "societe": "HPS", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "capitaux_propres": 774_719_895.00,
            "source": "RFA HPS 2024, bilan consolidé",
            "pages": "PDF p.69",
        },
        # Immobilisations corporelles nettes consolidées de Lesieur Cristal.
        # Les publications historiques présentent ces montants en MDH.
        {
            "societe": "Lesieur cristal", "annee": 2014,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 687_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2014 (MDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Lesieur cristal", "annee": 2015,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 715_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2016, comparatif 2015 (MDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Lesieur cristal", "annee": 2016,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 764_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2016 (MDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Lesieur cristal", "annee": 2017,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 825_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2018, comparatif 2017 (MDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Lesieur cristal", "annee": 2018,
            "type_comptes_resolu": "consolides",
            "immobilisations_corporelles": 872_000_000.00,
            "source": "Comptes consolidés IFRS Lesieur Cristal 2018 (MDH)",
            "pages": "PDF p.1",
        },
        # Immobilisations corporelles nettes d'AGMA, relevées au bilan social
        # après déduction des amortissements et provisions.
        {
            "societe": "AGMA", "annee": 2019,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 5_640_651.99,
            "source": "RFA AGMA 2019, bilan social",
            "pages": "PDF p.42",
        },
        {
            "societe": "AGMA", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 7_644_881.08,
            "source": "RFA AGMA 2021, bilan social",
            "pages": "PDF p.38",
        },
        {
            "societe": "AGMA", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 10_911_210.23,
            "source": "RFA AGMA 2023, comparatif social 2022",
            "pages": "PDF p.12",
        },
        {
            "societe": "AGMA", "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 13_972_956.72,
            "source": "RFA AGMA 2023, bilan social",
            "pages": "PDF p.12",
        },
        {
            "societe": "AGMA", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "immobilisations_corporelles": 14_207_409.74,
            "source": "RFA AGMA 2024, bilan social",
            "pages": "PDF p.12",
        },
        # Ventes sociales de biens et services produits de SMI, utilisées
        # comme chiffre d'affaires dans les états de soldes de gestion.
        {
            "societe": "SMI", "annee": 2011,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 802_660_272.77,
            "source": "États sociaux SMI 2012, comparatif 2011",
            "pages": "PDF p.3",
        },
        {
            "societe": "SMI", "annee": 2012,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_035_784_775.99,
            "source": "États sociaux SMI 2012",
            "pages": "PDF p.3",
        },
        {
            "societe": "SMI", "annee": 2013,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_123_068_939.51,
            "source": "États sociaux SMI 2013",
            "pages": "PDF p.3",
        },
        {
            "societe": "SMI", "annee": 2014,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_184_721_884.23,
            "source": "États sociaux SMI 2014",
            "pages": "PDF p.4",
        },
        # Chiffres d'affaires STOKVIS : consolidés en 2018-2019, puis sociaux
        # en 2023-2024 selon le périmètre associé à l'IS.
        {
            "societe": "STOKVIS", "annee": 2018,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 650_239_000.00,
            "source": "RFA STOKVIS 2019, comparatif consolidé 2018 (KDH)",
            "pages": "PDF p.40",
        },
        {
            "societe": "STOKVIS", "annee": 2019,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 324_682_000.00,
            "source": "RFA STOKVIS 2019, compte de résultat consolidé (KDH)",
            "pages": "PDF p.40",
        },
        {
            "societe": "STOKVIS", "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 10_221_288.81,
            "source": "RFA STOKVIS 2023, CPC social",
            "pages": "PDF p.16",
        },
        {
            "societe": "STOKVIS", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 7_231_906.80,
            "source": "RFA STOKVIS 2024, CPC social",
            "pages": "PDF p.13",
        },
        # Chiffres d'affaires de Résidences Dar Saada, avec respect du
        # périmètre social en 2017 et consolidé pour les années récentes.
        {
            "societe": "RES DAR SAADA", "annee": 2017,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_823_786_694.48,
            "source": "États sociaux Résidences Dar Saada 2017",
            "pages": "PDF p.1",
        },
        {
            "societe": "RES DAR SAADA", "annee": 2021,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 776_243_000.00,
            "source": "RFA Résidences Dar Saada 2021, comptes consolidés (KDH)",
            "pages": "PDF p.23-24",
        },
        {
            "societe": "RES DAR SAADA", "annee": 2023,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 421_183_000.00,
            "source": "RFA Résidences Dar Saada 2024, comparatif consolidé 2023 (KDH)",
            "pages": "PDF p.20-21",
        },
        {
            "societe": "RES DAR SAADA", "annee": 2024,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 135_909_000.00,
            "source": "RFA Résidences Dar Saada 2024, comptes consolidés (KDH)",
            "pages": "PDF p.20-21",
        },
        # Chiffres d'affaires sociaux des Eaux Minérales d'Oulmès.
        {
            "societe": "Oulmès", "annee": 2008,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_140_172_573.96,
            "source": "États sociaux Oulmès 2009, comparatif 2008",
            "pages": "PDF p.1",
        },
        {
            "societe": "Oulmès", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_145_610_627.70,
            "source": "États sociaux Oulmès 2009",
            "pages": "PDF p.1",
        },
        {
            "societe": "Oulmès", "annee": 2012,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_129_289_489.36,
            "source": "États sociaux Oulmès 2012",
            "pages": "PDF p.2",
        },
        {
            "societe": "Oulmès", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 2_873_703_222.00,
            "source": "RFA Oulmès 2024, CPC social",
            "pages": "PDF p.57-58 et p.64",
        },
        # Chiffres d'affaires sociaux de la Compagnie Minière de Touissit,
        # relevés dans les CPC en dirhams.
        {
            "societe": "MINIERE TOUISSIT", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 518_352_931.61,
            "source": "États sociaux CMT 2010",
            "pages": "PDF p.2",
        },
        {
            "societe": "MINIERE TOUISSIT", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 462_094_033.89,
            "source": "RFA CMT 2021, CPC social",
            "pages": "PDF p.34 et p.41",
        },
        {
            "societe": "MINIERE TOUISSIT", "annee": 2022,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 591_886_291.27,
            "source": "RFA CMT 2022, CPC social",
            "pages": "PDF p.32 et p.36",
        },
        {
            "societe": "MINIERE TOUISSIT", "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 592_047_531.52,
            "source": "RFA CMT 2024, comparatif social 2023",
            "pages": "PDF p.38 et p.49",
        },
        {
            "societe": "MINIERE TOUISSIT", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 586_946_432.16,
            "source": "RFA CMT 2024, CPC social",
            "pages": "PDF p.38 et p.49",
        },
        # Chiffres d'affaires SNEP : comptes consolidés pour 2011-2015 et
        # comptes sociaux pour 2021 et 2024, conformément au périmètre de l'IS.
        {
            "societe": "SNEP", "annee": 2011,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 891_669_000.00,
            "source": "Comptes consolidés SNEP 2011 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "SNEP", "annee": 2013,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 787_677_000.00,
            "source": "Comptes consolidés SNEP 2014, comparatif 2013 (KDH)",
            "pages": "PDF p.2",
        },
        {
            "societe": "SNEP", "annee": 2014,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 754_563_000.00,
            "source": "Comptes consolidés SNEP 2014 (KDH)",
            "pages": "PDF p.2",
        },
        {
            "societe": "SNEP", "annee": 2015,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 666_615_000.00,
            "source": "Comptes consolidés SNEP 2015 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "SNEP", "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_082_780_000.00,
            "source": "RFA SNEP 2022, comparatif social 2021 (KDH)",
            "pages": "PDF p.10 et p.23",
        },
        {
            "societe": "SNEP", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 633_333_000.00,
            "source": "RFA SNEP 2024, indicateurs sociaux (KDH)",
            "pages": "PDF p.42-43",
            "corrections_autorisees": {
                "chiffre_affaires": (
                    "La valeur antérieure de 9 931 000 MAD ne correspond pas au "
                    "chiffre d'affaires social 2024 ; le RFA publie 633 333 KDH."
                ),
            },
        },
        # Produits des activités ordinaires consolidés d'Afriquia Gaz,
        # équivalents au chiffre d'affaires dans ses états IFRS (KMAD).
        {
            "societe": "Afriquia Gaz", "annee": 2006,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_178_200_000.00,
            "source": "Comptes consolidés IFRS Afriquia Gaz 2007, comparatif 2006 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Afriquia Gaz", "annee": 2007,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_503_772_000.00,
            "source": "Comptes consolidés IFRS Afriquia Gaz 2007 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Afriquia Gaz", "annee": 2008,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_811_722_000.00,
            "source": "Comptes consolidés IFRS Afriquia Gaz 2008 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Afriquia Gaz", "annee": 2015,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_402_350_000.00,
            "source": "Comptes consolidés IFRS Afriquia Gaz 2015 (KDH)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Afriquia Gaz", "annee": 2016,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_561_909_000.00,
            "source": "Comptes consolidés IFRS Afriquia Gaz 2016 (KDH)",
            "pages": "PDF p.1",
        },
        # Chiffres d'affaires sociaux historiques de Douja Promotion Groupe
        # Addoha. Les comparatifs sont utilisés lorsque le rapport de l'année
        # cible n'est pas disponible localement.
        {
            "societe": "Addoha", "annee": 2008,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 2_566_409_310.85,
            "source": "États sociaux Addoha 2008",
            "pages": "PDF p.4",
        },
        {
            "societe": "Addoha", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 3_283_178_997.96,
            "source": "États sociaux Addoha 2009",
            "pages": "PDF p.3",
        },
        {
            "societe": "Addoha", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_483_660_237.95,
            "source": "États sociaux Addoha 2011, comparatif 2010",
            "pages": "PDF p.3",
        },
        {
            "societe": "Addoha", "annee": 2011,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_366_057_062.28,
            "source": "États sociaux Addoha 2011",
            "pages": "PDF p.3",
        },
        {
            "societe": "Addoha", "annee": 2012,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_516_346_716.89,
            "source": "États sociaux Addoha 2013, comparatif 2012",
            "pages": "PDF p.1",
        },
        {
            "societe": "Addoha", "annee": 2013,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_774_388_906.68,
            "source": "États sociaux Addoha 2013",
            "pages": "PDF p.1",
        },
        {
            "societe": "Addoha", "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 882_949_455.47,
            "source": "RFA Addoha 2023, CPC social",
            "pages": "PDF p.22 et p.39",
        },
        {
            "societe": "Addoha", "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 1_184_491_111.12,
            "source": "RFA Addoha 2024, CPC social",
            "pages": "PDF p.23 et p.40",
        },
        # Chiffres d'affaires consolidés historiques de Ciments du Maroc,
        # contrôlés dans les comptes de résultat publiés (montants en KMAD).
        {
            "societe": "Ciments du Maroc", "annee": 2004,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_281_989_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2005, comparatif 2004 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2005,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_427_507_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2005 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2006,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 2_700_041_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2007, comparatif 2006 (KMAD)",
            "pages": "PDF p.2",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2008,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_510_802_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2009, comparatif 2008 (KMAD)",
            "pages": "PDF p.2",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2009,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_607_668_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2009 (KMAD)",
            "pages": "PDF p.2",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2010,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_640_616_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2011, comparatif 2010 (KMAD)",
            "pages": "PDF p.2 et p.4",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2011,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_977_509_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2011 (KMAD)",
            "pages": "PDF p.2",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2013,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_632_367_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2013 (KMAD)",
            "pages": "PDF p.2",
        },
        {
            "societe": "Ciments du Maroc", "annee": 2015,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_740_130_000.00,
            "source": "Comptes consolidés Ciments du Maroc 2015 (KMAD)",
            "pages": "PDF p.2",
        },
        # Compléments historiques BMCE/Bank of Africa. Pour une banque, le
        # produit net bancaire (PNB) est retenu comme équivalent sectoriel du
        # chiffre d'affaires. Les publications sont en milliers de dirhams :
        # chaque montant ci-dessous a donc été multiplié par 1 000.
        {
            "societe": "BMCE BANK", "annee": 2006,
            "type_comptes_resolu": "consolides",
            "chiffre_affaires": 3_606_493_000.00,
            "source": "États consolidés BMCE 2007, comparatif 2006 (KMAD)",
            "pages": "PDF p.1",
        },
        {
            "societe": "BMCE BANK", "annee": 2009,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 3_713_830_000.00,
            "source": "États sociaux BMCE 2010, comparatif 2009 (KMAD)",
            "pages": "PDF p.2 et p.5",
        },
        {
            "societe": "BMCE BANK", "annee": 2010,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 3_951_016_000.00,
            "source": "États sociaux BMCE 2010 (KMAD)",
            "pages": "PDF p.2 et p.5",
        },
        {
            "societe": "BMCE BANK", "annee": 2011,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_063_507_000.00,
            "source": "États sociaux BMCE 2011 (KMAD)",
            "pages": "PDF p.2 et p.5",
        },
        {
            "societe": "BMCE BANK", "annee": 2013,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 4_809_284_000.00,
            "source": "États sociaux BMCE 2013 (KMAD)",
            "pages": "PDF p.3 et p.6",
        },
        {
            "societe": "BMCE BANK", "annee": 2014,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_518_532_000.00,
            "source": "États sociaux BMCE 2014 (KMAD)",
            "pages": "PDF p.3 et p.6",
        },
        {
            "societe": "BMCE BANK", "annee": 2015,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 5_374_331_000.00,
            "source": "États sociaux BMCE 2016, comparatif 2015 (KMAD)",
            "pages": "PDF p.3 et p.6",
        },
        {
            "societe": "BMCE BANK", "annee": 2016,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 6_136_373_000.00,
            "source": "États sociaux BMCE 2016 (KMAD)",
            "pages": "PDF p.3 et p.6",
        },
        {
            "societe": "BMCE BANK", "annee": 2018,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 6_019_305_000.00,
            "source": "États sociaux BMCE 2018 (KMAD)",
            "pages": "PDF p.3 et p.6",
        },
        {
            "societe": "BMCE BANK", "annee": 2019,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 6_476_729_000.00,
            "source": "RFA Bank of Africa 2020, comparatif social 2019 (KMAD)",
            "pages": "PDF p.82 et p.91",
        },
        {
            "societe": "BMCE BANK", "annee": 2020,
            "type_comptes_resolu": "sociaux",
            "chiffre_affaires": 6_300_631_000.00,
            "source": "RFA Bank of Africa 2020, comptes sociaux (KMAD)",
            "pages": "PDF p.82 et p.91",
        },
        {
            "societe": "BMCE BANK",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 2_170_762_000.00,
            "capitaux_propres": 36_436_887_000.00,
            "resultat_avant_impot": 3_281_456_000.00,
            # Le produit net bancaire est l'équivalent sectoriel du chiffre
            # d'affaires pour les établissements bancaires.
            "chiffre_affaires": 9_433_341_000.00,
            "immobilisations_corporelles": 3_176_656_000.00,
            "source": "RFA Bank of Africa 2025, comptes sociaux 2025 (KMAD)",
            "pages": "états sociaux PDF p.137 et p.143-145; indicateurs PDF p.155",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur antérieure de 1 886 195 000 MAD ne correspondait pas "
                    "au bénéfice net social certifié de 2 170 762 000 MAD."
                ),
            },
        },
        {
            "societe": "CIH",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 918_696_000.00,
            "capitaux_propres": 8_833_740_000.00,
            "resultat_avant_impot": 1_523_279_000.00,
            "chiffre_affaires": 4_212_363_000.00,
            "immobilisations_corporelles": 1_437_094_000.00,
            "source": "RFA CIH Bank 2025, comptes sociaux 2025 (KMAD)",
            "pages": "bilan social PDF p.39; CPC social PDF p.40-41; indicateurs PDF p.55",
            "corrections_autorisees": {
                "immobilisations_corporelles": (
                    "La valeur antérieure de 184 574 000 MAD était la dotation annuelle "
                    "aux amortissements ; le bilan social publie un stock net de "
                    "1 437 094 000 MAD."
                ),
            },
        },
        {
            "societe": "CTM",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 70_171_925.75,
            "capitaux_propres": 410_532_466.14,
            "resultat_avant_impot": 91_725_417.75,
            "chiffre_affaires": 556_039_243.41,
            "immobilisations_corporelles": 347_337_636.96,
            "source": "RFA CTM 2025, comptes sociaux 2025",
            "pages": "bilan social PDF p.52; CPC social PDF p.53",
            "corrections_autorisees": {
                "resultat_net": "Remplacement du montant arrondi par la valeur exacte du CPC social.",
                "resultat_avant_impot": "Remplacement du montant arrondi par la valeur exacte du CPC social.",
                "chiffre_affaires": "Remplacement du montant arrondi par la valeur exacte du CPC social.",
            },
        },
        {
            "societe": "Cartier Saada",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 5_736_516.56,
            "capitaux_propres": 152_299_965.73,
            "resultat_avant_impot": 6_491_136.56,
            "chiffre_affaires": 296_694_031.26,
            "immobilisations_corporelles": 134_808_781.14,
            "source": "RFA Cartier Saada 2024/2025, comptes sociaux clos au 31/03/2025",
            "pages": "bilan social PDF p.31-32; CPC social PDF p.33-34",
            "corrections_autorisees": {},
        },
        {
            "societe": "IMMORENTE INVEST",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": -2_400_346.84,
            "capitaux_propres": 637_527_007.41,
            "resultat_avant_impot": -2_274_943.84,
            "chiffre_affaires": 37_335_674.63,
            "immobilisations_corporelles": 230_148_893.42,
            "source": "RFA Immorente Invest 2025, comptes sociaux 2025",
            "pages": "bilan social PDF p.49-50; CPC social PDF p.51-52",
            "corrections_autorisees": {
                "immobilisations_corporelles": (
                    "La valeur antérieure de 309 451 366,87 MAD était brute ; "
                    "le bilan social publie une valeur nette de 230 148 893,42 MAD."
                ),
            },
        },
        {
            "societe": "MUTANDIS SCA",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            # Le résultat net total est retenu pour respecter le même périmètre
            # que l'impôt et le résultat avant impôt consolidés.
            "resultat_net": 126_774_000.00,
            "capitaux_propres": 1_553_781_000.00,
            "resultat_avant_impot": 180_023_000.00,
            "chiffre_affaires": 2_021_823_000.00,
            "immobilisations_corporelles": 936_532_000.00,
            "source": "RFA Mutandis SCA 2025, comptes consolidés 2025 (KMAD)",
            "pages": "état consolidé PDF p.54; immobilisations nettes PDF p.61",
            "corrections_autorisees": {
                "capitaux_propres": (
                    "La valeur antérieure correspondait aux comptes sociaux 2024 ; "
                    "le total consolidé 2025 est retenu."
                ),
                "resultat_avant_impot": (
                    "La valeur antérieure ne correspondait pas au compte de résultat "
                    "consolidé ; le RCAI 2025 publié est 180 023 KMAD."
                ),
                "chiffre_affaires": (
                    "La valeur antérieure était le chiffre d'affaires consolidé 2024 ; "
                    "le montant 2025 est 2 021 823 KMAD."
                ),
            },
        },
        {
            "societe": "Microdata",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 69_547_790.96,
            "capitaux_propres": 195_438_452.04,
            "resultat_avant_impot": 91_471_712.96,
            "chiffre_affaires": 979_416_352.36,
            "immobilisations_corporelles": 13_484_127.16,
            "source": "RFA Microdata 2025, comptes sociaux 2025 (MAD)",
            "pages": (
                "indicateurs d'activité PDF p.15; tableau de variation "
                "des capitaux propres PDF p.50"
            ),
        },
        {
            "societe": "Balima",
            "annee": 2025,
            # L'IS, le RCAI, le résultat net et le chiffre d'affaires de la
            # ligne initiale proviennent des états sociaux, pas du consolidé.
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": 10_855_773.60,
            "capitaux_propres": 138_245_139.83,
            "resultat_avant_impot": 15_123_586.60,
            "chiffre_affaires": 50_984_600.14,
            "immobilisations_corporelles": 79_599_866.63,
            "source": "RFA Balima 2025, comptes sociaux 2025 (MAD)",
            "pages": "bilan actif/passif PDF p.10-11; état C3 PDF p.39",
        },
        {
            "societe": "Zellidja",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            # Le résultat net total est retenu, car l'IS et le RCAI sont ceux
            # de l'ensemble consolidé et non la seule part du groupe.
            "resultat_net": 27_819_000.00,
            "capitaux_propres": 141_874_000.00,
            "resultat_avant_impot": 33_990_000.00,
            "chiffre_affaires": 756_514_000.00,
            "immobilisations_corporelles": 59_570_000.00,
            "source": "RFA Zellidja 2025, comptes consolidés 2025 (KMAD)",
            "pages": "compte de résultat PDF p.8; bilan consolidé PDF p.9",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur antérieure de 23 775 KMAD était le résultat net "
                    "social ; le résultat net consolidé total est 27 819 KMAD."
                ),
                "immobilisations_corporelles": (
                    "La valeur antérieure de 32 563 KMAD était le brut social ; "
                    "les immobilisations corporelles consolidées nettes sont "
                    "59 570 KMAD."
                ),
            },
        },
        {
            "societe": "Crédit du Maroc",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 863_551_000.00,
            "capitaux_propres": 8_203_010_000.00,
            "resultat_avant_impot": 1_543_821_000.00,
            # Pour une banque, le produit net bancaire remplace le chiffre
            # d'affaires comme mesure homogène de l'activité.
            "chiffre_affaires": 3_568_401_000.00,
            "immobilisations_corporelles": 1_481_592_000.00,
            "source": (
                "RFA Crédit du Maroc 2025, états financiers consolidés IFRS "
                "2025 (KMAD)"
            ),
            "pages": "bilan et compte de résultat consolidés PDF p.13",
            "corrections_autorisees": {
                "resultat_net": (
                    "La valeur antérieure de 886 859 KMAD correspondait au "
                    "segment Banque Maroc et internationale ; le résultat net "
                    "consolidé total est 863 551 KMAD."
                ),
                "capitaux_propres": (
                    "La valeur antérieure de 2 410 234 KMAD correspondait aux "
                    "actifs financiers à la juste valeur par capitaux propres ; "
                    "les capitaux propres consolidés totalisent 8 203 010 KMAD."
                ),
                "resultat_avant_impot": (
                    "Le RCAI consolidé publié est 1 543 821 KMAD et vérifie "
                    "exactement l'identité avec l'IS de la base."
                ),
                "immobilisations_corporelles": (
                    "La valeur antérieure de 1 606 804 KMAD était celle du "
                    "segment Banque ; le total consolidé net est 1 481 592 KMAD."
                ),
            },
        },
        {
            "societe": "AFRIC INDUSTRIES SA",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            # Les trois agrégats de résultat sont conservés dans leur version
            # arrondie en KMAD, identique à celle utilisée pour l'IS initial.
            "resultat_net": 7_530_000.00,
            "capitaux_propres": 49_153_558.80,
            "resultat_avant_impot": 9_908_000.00,
            "chiffre_affaires": 43_952_000.00,
            "immobilisations_corporelles": 1_652_884.71,
            "source": "RFA Afric Industries 2025, comptes sociaux 2025 (MAD)",
            "pages": "bilan actif/passif PDF p.17-18; synthèse PDF p.7",
        },
        {
            "societe": "CASH PLUS S.A",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 251_455_420.00,
            "capitaux_propres": 882_413_000.00,
            "resultat_avant_impot": 463_558_430.00,
            # Cash Plus étant un établissement de paiement, le PNB est utilisé
            # comme mesure de l'activité à la place du chiffre d'affaires.
            "chiffre_affaires": 693_098_450.00,
            "immobilisations_corporelles": 66_830_000.00,
            "source": "RFA Cash Plus 2025, comptes sociaux 2025",
            "pages": (
                "bilan et CPC sociaux PDF p.80-81; variation des capitaux "
                "propres PDF p.89"
            ),
        },
        {
            "societe": "CMGP GROUP",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 123_837_936.73,
            "capitaux_propres": 2_246_001_775.41,
            "resultat_avant_impot": 124_211_405.73,
            "chiffre_affaires": 26_787_027.66,
            # Le bilan social de la holding publie explicitement une valeur
            # nulle : ce zéro est observé et ne constitue pas une imputation.
            "immobilisations_corporelles": 0.00,
            "source": "RFA CMGP Group 2025, comptes sociaux 2025 (MAD)",
            "pages": "bilan social PDF p.54; CPC social PDF p.55",
        },
        {
            "societe": "DISWAY",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 67_189_047.79,
            "capitaux_propres": 611_984_281.44,
            "resultat_avant_impot": 87_348_236.79,
            "chiffre_affaires": 1_585_037_428.91,
            "immobilisations_corporelles": 178_055_203.50,
            "source": "Publication annuelle Disway 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.2",
        },
        {
            "societe": "Vicenne",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 98_020_120.95,
            "capitaux_propres": 1_006_785_952.87,
            "resultat_avant_impot": 98_385_952.95,
            "chiffre_affaires": 33_328_615.70,
            "immobilisations_corporelles": 3_622_043.69,
            "source": "RFA Vicenne 2025, comptes sociaux 2025 (MAD)",
            "pages": "bilan social PDF p.40; rapport de gestion PDF p.39",
        },
        {
            "societe": "AFMA",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 64_430_000.00,
            "capitaux_propres": 83_419_000.00,
            "resultat_avant_impot": 83_022_000.00,
            "chiffre_affaires": 263_897_000.00,
            "immobilisations_corporelles": 20_615_000.00,
            "source": "Publication annuelle AFMA 2025, comptes sociaux (KMAD)",
            "pages": "bilan et CPC sociaux PDF p.2",
        },
        {
            "societe": "AKDITAL",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 365_024_673.00,
            "capitaux_propres": 2_522_144_818.00,
            "resultat_avant_impot": 370_702_249.00,
            "chiffre_affaires": 160_082_903.00,
            "immobilisations_corporelles": 17_224_605.00,
            "source": "Publication annuelle Akdital 2025, comptes sociaux (MAD)",
            "pages": "CPC et bilan sociaux PDF p.3",
        },
        {
            "societe": "ARADEI Capital",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 75_589_798.57,
            "capitaux_propres": 2_480_534_475.83,
            "resultat_avant_impot": 89_076_420.20,
            "chiffre_affaires": 215_512_273.89,
            "immobilisations_corporelles": 667_237_959.98,
            "source": "Publication annuelle Aradei Capital 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.4",
        },
        {
            "societe": "JALU (JET CONTRACTORS)",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 139_962_333.47,
            "capitaux_propres": 1_109_866_931.01,
            "resultat_avant_impot": 238_956_471.42,
            "chiffre_affaires": 3_553_982_968.14,
            "immobilisations_corporelles": 486_487_500.31,
            "source": "Publication annuelle JET Contractors 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.1",
        },
        {
            "societe": "TAQA MOROCCO",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 951_449_157.07,
            "capitaux_propres": 6_556_836_218.50,
            "resultat_avant_impot": 1_183_967_232.07,
            "chiffre_affaires": 6_100_365_562.36,
            "immobilisations_corporelles": 313_706_534.89,
            "source": "RFA TAQA Morocco 2025, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.9; état C3 PDF p.15",
        },
        {
            "societe": "Afriquia Gaz",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 633_058_101.71,
            "capitaux_propres": 3_304_626_946.70,
            "resultat_avant_impot": 969_713_613.71,
            "chiffre_affaires": 8_739_230_630.13,
            "immobilisations_corporelles": 2_625_394_462.34,
            "source": "RFA Afriquia Gaz 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.33-35",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure était mal dimensionnée; remplacement par le résultat net du CPC social.",
                "chiffre_affaires": "La valeur antérieure était mal dimensionnée; remplacement par le chiffre d'affaires du CPC social.",
            },
        },
        {
            "societe": "SRM",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 12_066_216.42,
            "capitaux_propres": 177_784_941.01,
            "resultat_avant_impot": 15_732_947.42,
            "chiffre_affaires": 393_652_383.84,
            "immobilisations_corporelles": 594_068.79,
            "source": "RFA SRM 2025, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.102; tableaux B2/B2 bis PDF p.112-113",
        },
        {
            "societe": "ALLIANCES",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 401_758_000.00,
            "capitaux_propres": 4_084_918_000.00,
            "resultat_avant_impot": 519_199_000.00,
            "chiffre_affaires": 2_431_512_000.00,
            "immobilisations_corporelles": 709_504_000.00,
            "source": "RFA Alliances 2025, comptes consolidés (KMAD convertis en MAD)",
            "pages": "bilan et CPC consolidés PDF p.21-22; note 5.2.1.3 PDF p.26",
            "corrections_autorisees": {
                "capitaux_propres": "La valeur antérieure était restée en KMAD; remplacement par le total consolidé incluant les minoritaires, converti en MAD.",
                "chiffre_affaires": "La valeur antérieure provenait d'une ancienne année et était restée en KMAD; remplacement par le CA consolidé 2025 en MAD.",
            },
        },
        {
            "societe": "Aluminium du Maroc",
            "annee": 2025,
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": 61_978_359.15,
            "capitaux_propres": 443_720_515.50,
            "resultat_avant_impot": 87_230_270.15,
            "chiffre_affaires": 1_267_749_565.69,
            "immobilisations_corporelles": 190_273_002.98,
            "source": "RFA Aluminium du Maroc 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.25-27; ESG PDF p.29",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure provenait des comptes consolidés et était restée en KMAD; remplacement par le résultat net social correspondant à l'IS.",
                "capitaux_propres": "La valeur antérieure était le seul capital social; remplacement par le total des capitaux propres sociaux.",
            },
        },
        {
            "societe": "Auto Nejma",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 300_005_997.98,
            "capitaux_propres": 1_434_094_312.44,
            "resultat_avant_impot": 486_418_195.98,
            "chiffre_affaires": 4_133_588_091.66,
            "immobilisations_corporelles": 514_809_876.92,
            "source": "RFA Auto Nejma 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.80-82",
            "corrections_autorisees": {
                "capitaux_propres": "Remplacement de la valeur arrondie par le total exact publié au bilan social.",
                "resultat_avant_impot": "Remplacement de la valeur arrondie par le montant exact du CPC social.",
            },
        },
        {
            "societe": "DISTY RFA",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 25_878_107.91,
            "capitaux_propres": 185_034_938.69,
            "resultat_avant_impot": 29_615_892.91,
            "chiffre_affaires": 637_384_403.73,
            "immobilisations_corporelles": 1_980_917.01,
            "source": "RFA Disty Technologies 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.24-25",
        },
        {
            "societe": "HPS",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 105_777_740.00,
            "capitaux_propres": 816_636_777.00,
            "resultat_avant_impot": 160_623_057.00,
            "chiffre_affaires": 1_476_348_064.00,
            "immobilisations_corporelles": 60_946_599.00,
            "source": "RFA HPS 2025, comptes consolidés (MAD)",
            "pages": "bilan et CPC consolidés PDF p.58-59",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur antérieure par le résultat net de l'ensemble consolidé 2025.",
                "chiffre_affaires": "Remplacement de la valeur antérieure mal dimensionnée par le chiffre d'affaires consolidé 2025.",
            },
        },
        {
            "societe": "M2M",
            "annee": 2025,
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": 3_742_524.28,
            "capitaux_propres": 248_286_630.89,
            "resultat_avant_impot": 6_149_738.28,
            "chiffre_affaires": 43_410_959.16,
            "immobilisations_corporelles": 191_253.64,
            "source": "RFA M2M Group 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.20-23",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur antérieure par le résultat net social correspondant exactement à l'IS.",
                "chiffre_affaires": "Remplacement de la valeur arrondie par le chiffre d'affaires social exact.",
            },
        },
        {
            "societe": "Maghrebail",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 148_199_000.00,
            "capitaux_propres": 1_228_220_000.00,
            "resultat_avant_impot": 261_841_000.00,
            "chiffre_affaires": 438_374_000.00,
            "immobilisations_corporelles": 70_000.00,
            "source": "RFA Maghrebail 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "bilan PDF p.43; CPC PDF p.46; capitaux propres PDF p.57",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur antérieure par le résultat net social 2025 publié.",
            },
        },
        {
            "societe": "Maroc Leasing",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 107_295_000.00,
            "capitaux_propres": 1_227_913_000.00,
            "resultat_avant_impot": 192_281_000.00,
            "chiffre_affaires": 387_199_000.00,
            "immobilisations_corporelles": 16_382_000.00,
            "source": "RFA Maroc Leasing 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "bilan PDF p.37; CPC PDF p.40; capitaux propres PDF p.55",
        },
        {
            "societe": "MarocTelecom",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 5_805_375_000.00,
            "capitaux_propres": 21_247_673_000.00,
            "resultat_avant_impot": 8_205_880_000.00,
            "chiffre_affaires": 18_131_524_000.00,
            "immobilisations_corporelles": 16_479_908_000.00,
            "source": "RFA Maroc Telecom 2025, comptes sociaux (KMAD convertis en MAD)",
            "pages": "bilan et CPC sociaux PDF p.79-81",
            "corrections_autorisees": {
                "immobilisations_corporelles": "Remplacement de la valeur brute par la valeur nette du bilan social.",
            },
        },
        {
            "societe": "Papelera de Tetuan",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 9_666_867.24,
            "capitaux_propres": 41_145_968.11,
            "resultat_avant_impot": 9_943_451.24,
            "chiffre_affaires": 88_408_885.33,
            "immobilisations_corporelles": 94_681_624.08,
            "source": "RFA MED Paper 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.37-40",
            "corrections_autorisees": {
                "resultat_avant_impot": "Remplacement de la valeur antérieure par le RCAI exact du CPC social.",
                "chiffre_affaires": "Remplacement de la valeur antérieure par le chiffre d'affaires exact du CPC social.",
            },
        },
        {
            "societe": "SODEP-Marsa Maroc",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 1_393_703_488.45,
            "capitaux_propres": 2_793_112_625.99,
            "resultat_avant_impot": 1_982_925_481.45,
            "chiffre_affaires": 3_336_686_500.57,
            "immobilisations_corporelles": 1_848_998_789.92,
            "source": "RFA Marsa Maroc 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.135-138; tableau triennal PDF p.150",
            "corrections_autorisees": {
                "immobilisations_corporelles": "Remplacement de la valeur brute par la valeur nette du bilan social.",
            },
        },
        {
            "societe": "Sofac-Crédit",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 185_009_000.00,
            "capitaux_propres": 1_844_274_000.00,
            "resultat_avant_impot": 287_977_000.00,
            "chiffre_affaires": 1_004_105_000.00,
            "immobilisations_corporelles": 70_607_000.00,
            "source": "RFA Sofac 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "CPC PDF p.55; bilan PDF p.56; tableau triennal PDF p.62; opinion d'audit PDF p.65",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur antérieure par le bénéfice net social audité 2025.",
                "immobilisations_corporelles": "Remplacement de la valeur brute par la valeur nette du bilan social.",
            },
        },
        {
            "societe": "TGCC S.A",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 717_627_459.91,
            "capitaux_propres": 3_968_760_742.38,
            "resultat_avant_impot": 1_169_326_837.91,
            "chiffre_affaires": 7_473_647_851.20,
            "immobilisations_corporelles": 259_734_395.17,
            "source": "RFA TGCC 2025, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.78; tableau triennal PDF p.91",
        },
        {
            "societe": "Colorado",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 65_479_341.98,
            "capitaux_propres": 359_119_876.03,
            "resultat_avant_impot": 85_853_290.98,
            "chiffre_affaires": 624_013_253.82,
            "immobilisations_corporelles": 113_649_288.59,
            "source": "RFA Colorado 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.11-15; tableau triennal PDF p.34",
        },
        {
            "societe": "Ciments du Maroc",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 1_242_674_880.15,
            "capitaux_propres": 3_574_353_640.71,
            "resultat_avant_impot": 1_793_733_465.15,
            "chiffre_affaires": 4_140_705_374.65,
            "immobilisations_corporelles": 1_593_788_183.33,
            "source": "RFA Ciments du Maroc 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.46-48; tableau triennal PDF p.55",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure correspondait au résultat 2024; remplacement par le résultat social 2025.",
            },
        },
        {
            "societe": "Unimer",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": -9_469_612.92,
            "capitaux_propres": 1_522_579_729.92,
            "resultat_avant_impot": -7_641_469.92,
            "chiffre_affaires": 688_370_924.69,
            "immobilisations_corporelles": 133_583_067.89,
            "source": "RFA Unimer 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.25-26",
            "corrections_autorisees": {
                "chiffre_affaires": "Remplacement de la valeur antérieure erronée par le chiffre d'affaires social 2025.",
            },
        },
        {
            "societe": "Addoha",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": -90_057_953.04,
            "capitaux_propres": 10_363_635_188.45,
            "resultat_avant_impot": -88_892_102.04,
            "chiffre_affaires": 473_375_466.86,
            "immobilisations_corporelles": 630_812_048.47,
            "source": "RFA Addoha 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.25-28",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur parasite -2 par la perte nette sociale publiée.",
            },
        },
        {
            "societe": "Managem",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 531_853_684.20,
            "capitaux_propres": 6_417_759_925.32,
            "resultat_avant_impot": 536_175_609.20,
            "chiffre_affaires": 531_120_142.59,
            "immobilisations_corporelles": 66_542_736.49,
            "source": "RFA Managem 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.71-73; tableau triennal PDF p.84",
        },
        {
            "societe": "RES DAR SAADA",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 4_491_000.00,
            "capitaux_propres": 3_739_578_000.00,
            "resultat_avant_impot": 18_530_000.00,
            "chiffre_affaires": 468_513_000.00,
            "immobilisations_corporelles": 59_641_000.00,
            "source": "RFA Résidences Dar Saada 2025, comptes consolidés (KMAD convertis en MAD)",
            "pages": "compte de résultat et bilan consolidés PDF p.22-26",
            "corrections_autorisees": {
                "resultat_avant_impot": "Conversion de la valeur restée en KMAD vers les MAD.",
            },
        },
        {
            "societe": "Eqdom",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 95_498_000.00,
            "capitaux_propres": 1_464_722_000.00,
            "resultat_avant_impot": 151_139_000.00,
            "chiffre_affaires": 589_865_000.00,
            "immobilisations_corporelles": 39_179_000.00,
            "source": "RFA Eqdom 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "bilan PDF p.37; CPC PDF p.38-39; tableau triennal PDF p.52",
            "corrections_autorisees": {
                "resultat_avant_impot": "Remplacement du montant arrondi par le résultat avant impôt social exact.",
            },
        },
        {
            "societe": "SALAFIN",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 96_117_000.00,
            "capitaux_propres": 888_506_000.00,
            "resultat_avant_impot": 191_443_000.00,
            "chiffre_affaires": 384_035_000.00,
            "immobilisations_corporelles": 70_864_000.00,
            "source": "RFA Salafin 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "bilan PDF p.67; CPC PDF p.69-70; tableau triennal PDF p.90",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure correspondait à 2024; remplacement par le résultat social 2025.",
            },
        },
        {
            "societe": "CFG",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 314_226_000.00,
            "capitaux_propres": 1_865_000_000.00,
            "resultat_avant_impot": 369_748_000.00,
            "chiffre_affaires": 927_743_000.00,
            "immobilisations_corporelles": 728_978_000.00,
            "source": "RFA CFG Bank 2025, comptes sociaux PCEC (KMAD convertis en MAD)",
            "pages": "synthèse sociale PDF p.31; bilan PDF p.50; CPC PDF p.51",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur provisoire par le résultat social 2025, cohérent avec l'IS publié.",
            },
        },
        {
            "societe": "Wafa Assurance",
            "annee": 2025,
            "type_comptes_resolu": "consolides",
            "resultat_net": 1_100_403_000.00,
            "capitaux_propres": 15_231_064_000.00,
            "resultat_avant_impot": 1_321_140_000.00,
            "chiffre_affaires": 9_064_653_000.00,
            "immobilisations_corporelles": 105_556_000.00,
            "source": "RFA Wafa Assurance 2025, comptes consolidés IFRS (KMAD convertis en MAD)",
            "pages": "bilan consolidé PDF p.16; résultat consolidé PDF p.17; information sectorielle PDF p.33",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure était le revenu d'assurance; remplacement par le résultat net de l'ensemble consolidé.",
                "capitaux_propres": "Remplacement de la valeur sectorielle parasite par les capitaux propres totaux consolidés.",
            },
        },
        {
            "societe": "Atlanta",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 466_227_926.11,
            "capitaux_propres": 4_146_129_091.19,
            "resultat_avant_impot": 506_789_178.11,
            "chiffre_affaires": 5_964_000_000.00,
            "immobilisations_corporelles": 116_431_021.87,
            "source": "RFA AtlantaSanad 2025, comptes sociaux (MAD; primes acquises issues du rapport de gestion)",
            "pages": "indicateurs PDF p.53-54; bilan PDF p.120-121; CPC PDF p.124",
            "corrections_autorisees": {
                "chiffre_affaires": "Remplacement de la valeur parasite par les primes acquises 2025, indicateur d'activité retenu pour l'assurance.",
            },
        },
        {
            "societe": "CNIA SAADA",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 451_629_897.95,
            "capitaux_propres": 5_449_481_507.24,
            "resultat_avant_impot": 604_726_458.25,
            "chiffre_affaires": 6_194_640_478.06,
            "immobilisations_corporelles": 76_779_690.70,
            "source": "RFA Sanlam Maroc 2025, comptes sociaux (MAD; ancien libellé CNIA SAADA dans la base)",
            "pages": "bilan et CPC sociaux PDF p.4-5; opinion d'audit PDF p.7",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de la valeur 2024 mal dimensionnée par le résultat net social exact 2025.",
            },
        },
        {
            "societe": "SGTM S.A",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 1_175_317_264.72,
            "capitaux_propres": 3_424_090_796.03,
            "resultat_avant_impot": 1_830_926_577.75,
            "chiffre_affaires": 14_629_584_050.54,
            "immobilisations_corporelles": 214_680_299.19,
            "source": "RFA SGTM 2025 officiel AMMC, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.62; CPC social PDF p.63; tableau triennal PDF p.83",
        },
        {
            "societe": "DELTA HOLDING S.A",
            "annee": 2008,
            "type_comptes_resolu": "sociaux",
            "resultat_net": pd.NA,
            "capitaux_propres": 512_022_480.11,
            "resultat_avant_impot": pd.NA,
            "chiffre_affaires": pd.NA,
            "immobilisations_corporelles": pd.NA,
            "source": "États financiers Delta Holding 2008, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.1",
            "corrections_autorisees": {
                "capitaux_propres": "Correction d'une confusion d'unité et de rubrique; remplacement par le total des capitaux propres sociaux.",
            },
        },
        {
            "societe": "Unimer",
            "annee": 2021,
            "type_comptes_resolu": "sociaux",
            "resultat_net": pd.NA,
            "capitaux_propres": pd.NA,
            "resultat_avant_impot": pd.NA,
            "chiffre_affaires": pd.NA,
            "immobilisations_corporelles": 187_324_332.58,
            "source": "RFA Unimer 2021, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.24",
            "corrections_autorisees": {
                "immobilisations_corporelles": "Correction d'une valeur mal dimensionnée; remplacement par la valeur nette du bilan social.",
            },
        },
        {
            "societe": "Zellidja",
            "annee": 2021,
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": 268_143.45,
            "capitaux_propres": 47_752_300.73,
            "resultat_avant_impot": 278_394.45,
            "chiffre_affaires": 24_022.00,
            "immobilisations_corporelles": 439_223.14,
            "source": "RFA Zellidja 2021, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.37-38; CPC social PDF p.39-40",
            "corrections_autorisees": {
                "resultat_net": "L'IS de la base est l'impôt social exact; remplacement du résultat consolidé par le résultat social.",
                "capitaux_propres": "Remplacement des capitaux propres consolidés par les capitaux propres sociaux cohérents avec l'IS.",
                "chiffre_affaires": "Remplacement du chiffre d'affaires consolidé par les produits de participation sociaux publiés.",
                "immobilisations_corporelles": "Remplacement des immobilisations consolidées par la valeur nette sociale.",
            },
        },
        {
            "societe": "Zellidja",
            "annee": 2022,
            "type_comptes_source": "consolides",
            "type_comptes_resolu": "sociaux",
            "resultat_net": 11_100_004.05,
            "capitaux_propres": 58_852_304.78,
            "resultat_avant_impot": 11_110_100.05,
            "chiffre_affaires": 59_912.00,
            "immobilisations_corporelles": 439_223.14,
            "source": "RFA Zellidja 2022, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.40-41; CPC social PDF p.42-43",
            "corrections_autorisees": {
                "resultat_net": "Correction de l'unité et du périmètre avec le résultat social exact correspondant à l'IS.",
                "capitaux_propres": "Remplacement des capitaux propres consolidés par les capitaux propres sociaux cohérents avec l'IS.",
                "chiffre_affaires": "Remplacement d'un indicateur d'une filiale par les produits de participation sociaux publiés.",
                "immobilisations_corporelles": "Remplacement des immobilisations consolidées par la valeur nette sociale.",
            },
        },
        {
            "societe": "Zellidja",
            "annee": 2023,
            "type_comptes_resolu": "consolides",
            "resultat_net": 1_722_000.00,
            "capitaux_propres": 100_680_000.00,
            "resultat_avant_impot": 3_513_000.00,
            "chiffre_affaires": 603_030_000.00,
            "immobilisations_corporelles": 61_452_000.00,
            "source": "RFA Zellidja 2023, comptes consolidés (KMAD convertis en MAD)",
            "pages": "compte de résultat consolidé PDF p.8; bilan consolidé PDF p.9-10",
            "corrections_autorisees": {
                "resultat_net": "Remplacement d'une valeur parasite par le résultat net de l'ensemble consolidé cohérent avec l'IS.",
                "capitaux_propres": "Remplacement de la part du groupe par les capitaux propres de l'ensemble consolidé.",
                "chiffre_affaires": "Correction d'une extraction partielle; remplacement par le chiffre d'affaires consolidé publié.",
            },
        },
        {
            "societe": "Cosumar",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 694_683_454.26,
            "capitaux_propres": 4_434_619_383.71,
            "resultat_avant_impot": 1_069_853_883.26,
            "chiffre_affaires": 9_776_161_240.38,
            "immobilisations_corporelles": 1_668_942_984.36,
            "source": "RFA Cosumar 2025, comptes sociaux (MAD)",
            "pages": "bilan social PDF p.137; tableau triennal PDF p.148; opinion d'audit PDF p.154",
            "corrections_autorisees": {
                "resultat_net": "Remplacement de l'indicateur résumé arrondi par le résultat net exact des comptes sociaux audités.",
                "capitaux_propres": "Remplacement de la situation nette élargie par le total des capitaux propres (A) du bilan social.",
            },
        },
        {
            "societe": "DELTA HOLDING S.A",
            "annee": 2025,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 340_894_450.46,
            "capitaux_propres": 1_924_797_978.22,
            "resultat_avant_impot": 357_498_465.46,
            "chiffre_affaires": 84_115_527.42,
            "immobilisations_corporelles": 15_332_853.38,
            "source": "RFA Delta Holding 2025, comptes sociaux (MAD)",
            "pages": "bilan et CPC sociaux PDF p.25-27; tableau triennal PDF p.40; opinion d'audit PDF p.42",
            "corrections_autorisees": {
                "resultat_net": "La valeur antérieure était le résultat net 2024; remplacement par le résultat social 2025.",
                "capitaux_propres": "La valeur antérieure provenait d'une ancienne situation nette; remplacement par le total des capitaux propres 2025.",
            },
        },
        {
            "societe": "Cosumar",
            "annee": 2023,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 1_136_886_823.21,
            "capitaux_propres": 4_692_124_211.34,
            "resultat_avant_impot": 1_645_160_497.21,
            "chiffre_affaires": 9_462_216_869.73,
            "immobilisations_corporelles": 1_707_978_657.49,
            "source": "RFA Cosumar 2024, comptes sociaux comparatifs 2023",
            "pages": "p.222-225 du rapport (PDF p.112-113)",
            "corrections_autorisees": {
                "capitaux_propres": "Remplacement par le total des capitaux propres du bilan social.",
                "chiffre_affaires": "La valeur 202 M provenait d'un indicateur ESG, pas du CPC social.",
            },
        },
        {
            "societe": "Cosumar",
            "annee": 2024,
            "type_comptes_resolu": "sociaux",
            "resultat_net": 937_554_578.11,
            "capitaux_propres": 4_684_807_359.45,
            "resultat_avant_impot": 1_425_429_517.11,
            "chiffre_affaires": 9_643_112_303.24,
            "immobilisations_corporelles": 1_666_110_264.86,
            "source": "RFA Cosumar 2025, comptes sociaux comparatifs 2024",
            "pages": "p.272-275 du rapport (PDF p.137-138)",
            "corrections_autorisees": {
                "capitaux_propres": "Remplacement par le total des capitaux propres du bilan social.",
                "chiffre_affaires": "La valeur 51 M provenait d'un indicateur ESG, pas du CPC social.",
            },
        },
    ]
    values = pd.DataFrame(verified)
    panel = pd.read_csv(source_csv)
    financial_columns = [
        "capitaux_propres", "chiffre_affaires", "dettes_financieres",
        "ebit", "ebitda", "immobilisations_corporelles", "impot_differe",
        "resultat_avant_impot", "resultat_financier", "resultat_net",
        "total_actif", "total_dettes", "tresorerie_equivalents",
    ]
    value_columns = [
        "resultat_net", "capitaux_propres", "resultat_avant_impot",
        "chiffre_affaires", "immobilisations_corporelles",
    ]
    trace_rows: list[dict] = []

    for _, extracted in values.iterrows():
        source_type = extracted.get("type_comptes_source", extracted["type_comptes_resolu"])
        if pd.isna(source_type):
            source_type = extracted["type_comptes_resolu"]
        mask = (
            panel["societe"].eq(extracted["societe"])
            & panel["annee"].eq(int(extracted["annee"]))
            & panel["type_comptes_resolu"].eq(source_type)
        )
        if int(mask.sum()) != 1:
            raise ValueError(
                "Observation introuvable ou non unique : "
                f"{extracted['societe']} {extracted['annee']} "
                f"{source_type}"
            )
        index = panel.index[mask][0]
        # Le périmètre n'est modifié que lorsqu'un IS publié permet de prouver
        # formellement que l'étiquette source était erronée.
        if source_type != extracted["type_comptes_resolu"]:
            panel.at[index, "type_comptes_resolu"] = extracted["type_comptes_resolu"]
            trace_rows.append(
                {
                    "societe": extracted["societe"],
                    "annee": int(extracted["annee"]),
                    "type_comptes": extracted["type_comptes_resolu"],
                    "variable": "type_comptes_resolu",
                    "ancienne_valeur": source_type,
                    "valeur_extraite": extracted["type_comptes_resolu"],
                    "decision": "corrigée_sur_preuve",
                    "source": extracted["source"],
                    "pages": extracted["pages"],
                    "justification_correction": (
                        "L'IS de la base est exactement celui du CPC social publié."
                    ),
                }
            )
        corrections = extracted.get("corrections_autorisees", {})
        if not isinstance(corrections, dict):
            corrections = {}
        for variable in value_columns:
            previous = panel.at[index, variable]
            if pd.isna(extracted[variable]):
                continue
            new_value = float(extracted[variable])
            if pd.isna(previous):
                panel.at[index, variable] = new_value
                decision = "complétée"
            elif abs(float(previous) - new_value) <= max(1.0, abs(new_value) * 1e-6):
                decision = "déjà identique"
            elif variable in corrections:
                panel.at[index, variable] = new_value
                decision = "corrigée_sur_preuve"
            else:
                # Une valeur existante contradictoire n'est jamais écrasée sans audit.
                decision = "conflit_non_remplacé"
            trace_rows.append(
                {
                    "societe": extracted["societe"],
                    "annee": int(extracted["annee"]),
                    "type_comptes": extracted["type_comptes_resolu"],
                    "variable": variable,
                    "ancienne_valeur": previous,
                    "valeur_extraite": new_value,
                    "decision": decision,
                    "source": extracted["source"],
                    "pages": extracted["pages"],
                    "justification_correction": corrections.get(variable, ""),
                }
            )
        panel.at[index, "nombre_variables_prevalidees"] = int(
            panel.loc[index, financial_columns].notna().sum()
        )

    keys = ["societe", "annee", "type_comptes_resolu"]
    if panel.duplicated(keys).any():
        raise ValueError("La complétion a introduit un doublon dans le panel.")
    trace = pd.DataFrame(trace_rows)
    conflicts = trace[trace["decision"].eq("conflit_non_remplacé")]
    if not conflicts.empty:
        raise ValueError(
            "Des valeurs existantes contredisent le lot vérifié ; consulter la trace."
        )

    panel.to_csv(target_csv, index=False, encoding="utf-8-sig")
    workbook = {
        sheet: pd.read_excel(source_xlsx, sheet_name=sheet)
        for sheet in pd.ExcelFile(source_xlsx).sheet_names
    }
    workbook["Panel historique"] = panel
    with pd.ExcelWriter(target_xlsx, engine="openpyxl") as writer:
        for sheet, frame in workbook.items():
            frame.to_excel(writer, sheet_name=sheet[:31], index=False)
        trace.to_excel(writer, sheet_name="Compléments v27", index=False)
    with pd.ExcelWriter(trace_file, engine="openpyxl") as writer:
        trace.to_excel(writer, sheet_name="Valeurs contrôlées", index=False)
        values.to_excel(writer, sheet_name="Sources", index=False)
        # Le dernier contrôle distingue une absence documentaire d'une valeur
        # volontairement laissée vide parce que le périmètre de l'IS est ambigu.
        audit_2025 = panel.loc[panel["annee"].eq(2025), [
            "societe", "type_comptes_resolu", "is_mad", *value_columns,
        ]].copy()
        audit_2025["nombre_variables_manquantes"] = audit_2025[
            value_columns
        ].isna().sum(axis=1)
        audit_2025["statut_completion_2025"] = audit_2025[
            "nombre_variables_manquantes"
        ].map(lambda count: "complet" if count == 0 else "à arbitrer")
        audit_2025.to_excel(writer, sheet_name="Audit 2025", index=False)
        unresolved = audit_2025.loc[
            audit_2025["nombre_variables_manquantes"].gt(0)
        ].copy()
        unresolved["motif"] = unresolved["societe"].map({
            "BMCI": (
                "L'IS de la base (340 045 000 MAD) ne correspond ni à l'impôt "
                "social publié (339 529 000 MAD), ni à l'impôt consolidé publié "
                "(318 575 000 MAD). Le chiffre d'affaires/PNB n'est donc pas "
                "affecté sans validation du périmètre de la variable cible."
            ),
        }).fillna("Source ou périmètre non résolu après contrôle.")
        unresolved.to_excel(writer, sheet_name="Cas non résolus", index=False)

    print(trace["decision"].value_counts().to_string())
    print(f"Panel v27 : {target_csv}")
    print(f"Classeur v27 : {target_xlsx}")
    print(f"Traçabilité : {trace_file}")


def main() -> None:
    """Afficher le catalogue interne ou lancer une intégration récente."""
    parser = argparse.ArgumentParser(
        description="Lister ou exécuter une étape historique regroupée."
    )
    parser.add_argument("script", nargs="?", help="Nom du script à exécuter.")
    parser.add_argument(
        "--list", action="store_true", help="Afficher les scripts disponibles."
    )
    parser.add_argument(
        "--complete-priority-2024",
        action="store_true",
        help="Créer la v27 avec le premier lot 2024 contrôlé.",
    )
    args = parser.parse_args()

    if args.complete_priority_2024:
        complete_priority_2024()
        return
    if args.list or not args.script:
        list_scripts()
        return
    run_script(args.script)


if __name__ == "__main__":
    main()
