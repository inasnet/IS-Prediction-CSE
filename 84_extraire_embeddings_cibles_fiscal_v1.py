"""Extrait un embedding ciblé par recherche sémantique sur les segments les plus pertinents.

Troisième piste du Transfer Learning par embeddings de texte, après le score
sentiment (rejeté) et la PCA sur l'embedding moyen de tout le document
(négatif). Hypothèse testée ici : moyenner l'intégralité d'un rapport de
150 pages noie le signal utile (essentiellement gouvernance, mentions
légales, tableaux) -- en ne gardant que les segments sémantiquement les plus
proches d'une requête sur le résultat fiscal, le signal pourrait être moins
dilué.

Spécification fixée avant tout résultat :
- Requête unique, écrite avant de lancer l'extraction : évolution du
  résultat avant impôt, de l'IS, de la charge fiscale et des perspectives de
  rentabilité.
- Pour chaque rapport, les K=10 segments (parmi ceux déjà retenus par le
  filtre anti-tableaux de 79/82) les plus proches de la requête (similarité
  cosinus) sont moyennés pour former le vecteur du document -- au lieu de la
  moyenne sur tous les segments.
- Le vecteur brut est conservé (pas de score résumé) pour un test PCA+Ridge
  en walk-forward identique à 83 (script 85).
"""

from pathlib import Path

import numpy as np
import pandas as pd

CORPUS = Path("data/output/corpus_rapports_annuels_v1.xlsx")
OUTPUT = Path("data/output/embeddings_cibles_fiscal_rapports_v1.npz")
OUTPUT_META = Path("data/output/embeddings_cibles_fiscal_rapports_v1_meta.csv")

CHUNK_SIZE = 800
MAX_DIGIT_RATIO = 0.30
MAX_CHUNKS_PAR_RAPPORT = 200
TOP_K = 10

REQUETE = (
    "Évolution du résultat avant impôt, de l'impôt sur les sociétés, de la "
    "charge fiscale et des perspectives de rentabilité de l'entreprise pour "
    "l'exercice suivant."
)


def decouper_texte(texte: str) -> list[str]:
    segments = [texte[i:i + CHUNK_SIZE] for i in range(0, len(texte), CHUNK_SIZE)]
    retenus = []
    for s in segments:
        s = s.strip()
        if len(s) < 100:
            continue
        digit_ratio = sum(c.isdigit() for c in s) / len(s)
        if digit_ratio > MAX_DIGIT_RATIO:
            continue
        retenus.append(s)
    return retenus[:MAX_CHUNKS_PAR_RAPPORT]


def main() -> None:
    import fitz
    from sentence_transformers import SentenceTransformer

    corpus = pd.read_excel(CORPUS, sheet_name="Corpus")
    corpus = corpus.loc[corpus["rapport_complet"]].reset_index(drop=True)

    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    requete_emb = model.encode([REQUETE], normalize_embeddings=True)[0]

    vecteurs = []
    meta_rows = []
    for i, row in corpus.iterrows():
        chemin = Path(row["chemin_pdf"])
        try:
            doc = fitz.open(chemin)
            texte = "".join(page.get_text() for page in doc)
        except Exception as exc:
            print(f"[{i+1}/{len(corpus)}] {row['societe']} {row['annee']} -> ERREUR {exc}")
            continue

        segments = decouper_texte(texte)
        if not segments:
            print(f"[{i+1}/{len(corpus)}] {row['societe']} {row['annee']} -> aucun segment")
            continue

        embeddings = model.encode(segments, normalize_embeddings=True, show_progress_bar=False)
        similarites = embeddings @ requete_emb
        k = min(TOP_K, len(segments))
        top_idx = np.argsort(-similarites)[:k]

        doc_embedding = embeddings[top_idx].mean(axis=0)
        doc_embedding = doc_embedding / (np.linalg.norm(doc_embedding) + 1e-9)

        vecteurs.append(doc_embedding)
        meta_rows.append(
            {
                "societe": row["societe"], "annee": int(row["annee"]), "annee_cible": int(row["annee_cible"]),
                "n_segments_total": len(segments), "similarite_max": float(similarites[top_idx[0]]),
                "similarite_moyenne_top_k": float(similarites[top_idx].mean()),
            }
        )
        print(f"[{i+1}/{len(corpus)}] {row['societe']} {row['annee']} -> top{k} sim_max={similarites[top_idx[0]]:.3f}")

    matrice = np.vstack(vecteurs)
    meta = pd.DataFrame(meta_rows)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUTPUT, embeddings=matrice)
    meta.to_csv(OUTPUT_META, index=False, encoding="utf-8-sig")

    print(f"\nMatrice d'embeddings ciblés : {matrice.shape}")
    print(f"Similarité moyenne (top-k) sur le corpus : {meta['similarite_moyenne_top_k'].mean():.3f}")
    print(f"Créés : {OUTPUT} et {OUTPUT_META}")


if __name__ == "__main__":
    main()
