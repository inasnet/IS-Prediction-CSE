"""Agent supervisé de veille et de nowcasting mensuel de l'IS marocain.

Flux : bulletin PDF -> extraction candidate -> contrôles -> validation humaine ->
registre officiel. L'agent ne valide jamais seul une nouvelle donnée fiscale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import fitz
import pandas as pd
import requests


ROOT = Path("data/agent_is")
INBOX = ROOT / "inbox"
PENDING = ROOT / "pending"
VALIDATED = ROOT / "validated"
REGISTRY = ROOT / "registre_is_mensuel.csv"
LOG = ROOT / "journal_agent.jsonl"
IS_PATTERN = re.compile(
    r"imp[oô]t\s+sur\s+les\s+soci[eé]t[eé]s.{0,180}?([0-9]{1,3}(?:[ .\u00a0\u202f][0-9]{3})+)",
    re.IGNORECASE | re.DOTALL,
)
MONTHS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4,
          "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
          "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}


def prepare_dirs():
    for folder in [INBOX, PENDING, VALIDATED]:
        folder.mkdir(parents=True, exist_ok=True)


def log(event, **details):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"date": datetime.now().isoformat(), "event": event, **details}, ensure_ascii=False) + "\n")


def acquire(source: str) -> Path:
    """Copie logique d'un PDF local ou téléchargement d'une URL officielle."""
    prepare_dirs()
    if source.lower().startswith(("http://", "https://")):
        # La TGR refuse fréquemment les clients HTTP sans en-têtes explicites.
        # Ces en-têtes identifient une consultation académique normale et
        # permettent de télécharger le document public sans contourner l'accès.
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; RechercheAcademique-IS-DEPF/1.0)",
            "Accept": "application/pdf,text/html;q=0.9,*/*;q=0.8",
            "Referer": "https://www.tgr.gov.ma/",
        }
        response = requests.get(source, headers=headers, timeout=90)
        response.raise_for_status()
        content = response.content
        name = source.split("?")[0].rsplit("/", 1)[-1] or "bulletin.pdf"
    else:
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(path)
        content = path.read_bytes()
        name = path.name
    digest = hashlib.sha256(content).hexdigest()
    target = INBOX / f"{digest[:12]}_{name}"
    if not target.exists():
        target.write_bytes(content)
    return target


def extract_text(pdf: Path):
    document = fitz.open(pdf)
    pages = [(number + 1, page.get_text("text")) for number, page in enumerate(document)]
    document.close()
    return pages


def detect_period(text: str):
    normalized = " ".join(text.lower().split())
    years = [int(x) for x in re.findall(r"\b20\d{2}\b", normalized)]
    month_hits = [(normalized.find(name), number) for name, number in MONTHS.items() if name in normalized]
    return (max(years) if years else None,
            min(month_hits)[1] if month_hits else None)


def analyze(source: str):
    pdf = acquire(source)
    candidates = []
    pages = extract_text(pdf)
    full_text = "\n".join(text for _, text in pages)
    year, month = detect_period(full_text[:10000])
    for page_number, text in pages:
        for match in IS_PATTERN.finditer(text):
            raw = match.group(1)
            value_mdh = float(re.sub(r"[^0-9]", "", raw))
            context = " ".join(text[max(0, match.start()-160):match.end()+160].split())
            candidates.append({"annee": year, "mois": month, "is_cumule_mdh": value_mdh,
                               "is_cumule_mmdh": value_mdh/1000, "page_pdf": page_number,
                               "contexte": context, "source_pdf": str(pdf),
                               "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
                               "statut": "en_attente_validation"})
    if not candidates:
        raise RuntimeError("Aucune ligne IS détectée automatiquement; revue manuelle requise.")
    frame = pd.DataFrame(candidates).drop_duplicates(["annee", "mois", "is_cumule_mdh", "page_pdf"])
    # Contrôles automatiques non décisionnels.
    frame["source_tgr_probable"] = frame.contexte.str.contains("impôt sur les sociétés", case=False, na=False)
    frame["periode_detectee"] = frame.annee.notna() & frame.mois.notna()
    frame["montant_plausible"] = frame.is_cumule_mdh.between(1_000, 300_000)
    output = PENDING / f"candidats_{pdf.stem}.xlsx"
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Candidats", index=False)
        pd.DataFrame({"instruction": [
            "Vérifier la page, la colonne Réalisation et non la prévision LF.",
            "Confirmer qu'il s'agit du cumul depuis janvier et de l'unité MDH.",
            "Valider avec --approve seulement après contrôle humain."]}).to_excel(writer, sheet_name="Revue humaine", index=False)
    log("analysis_complete", source=source, pdf=str(pdf), candidates=len(frame), pending=str(output))
    print(frame[["annee", "mois", "is_cumule_mdh", "page_pdf", "statut"]].to_string(index=False))
    print(f"\nÀ contrôler : {output}")


def approve(candidate_file: str, row: int):
    """Valide explicitement une ligne candidate numérotée à partir de zéro."""
    frame = pd.read_excel(candidate_file, sheet_name="Candidats")
    if row < 0 or row >= len(frame):
        raise IndexError("Numéro de ligne candidat invalide")
    selected = frame.iloc[[row]].copy()
    if not selected[["annee", "mois", "is_cumule_mdh"]].notna().all(axis=None):
        raise ValueError("Année, mois ou montant absent")
    selected["statut"] = "valide_humainement"
    selected["date_validation"] = datetime.now().isoformat()
    if REGISTRY.exists():
        registry = pd.read_csv(REGISTRY)
        registry = registry[~(registry.annee.eq(selected.annee.iloc[0]) & registry.mois.eq(selected.mois.iloc[0]))]
        registry = pd.concat([registry, selected], ignore_index=True)
    else:
        registry = selected
    registry.sort_values(["annee", "mois"]).to_csv(REGISTRY, index=False, encoding="utf-8-sig")
    proof = VALIDATED / f"validation_{int(selected.annee.iloc[0])}_{int(selected.mois.iloc[0]):02d}.xlsx"
    selected.to_excel(proof, index=False)
    log("candidate_approved", candidate_file=candidate_file, row=row, registry=str(REGISTRY))
    print(selected[["annee", "mois", "is_cumule_mdh", "statut"]].to_string(index=False))
    print(f"\nRegistre actualisé : {REGISTRY}")


def status():
    prepare_dirs()
    registry = pd.read_csv(REGISTRY) if REGISTRY.exists() else pd.DataFrame()
    print(f"Bulletins archivés : {len(list(INBOX.glob('*')))}")
    print(f"Dossiers en attente : {len(list(PENDING.glob('*.xlsx')))}")
    print(f"Observations validées : {len(registry)}")
    if len(registry):
        print(registry.tail(12)[["annee", "mois", "is_cumule_mdh", "statut"]].to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description="Agent supervisé de veille IS/TGR")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze_parser = commands.add_parser("analyze"); analyze_parser.add_argument("source")
    approve_parser = commands.add_parser("approve"); approve_parser.add_argument("candidate_file"); approve_parser.add_argument("--row", type=int, required=True)
    commands.add_parser("status")
    args = parser.parse_args()
    if args.command == "analyze": analyze(args.source)
    elif args.command == "approve": approve(args.candidate_file, args.row)
    else: status()


if __name__ == "__main__":
    main()
