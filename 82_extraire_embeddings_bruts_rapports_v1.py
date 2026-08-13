"""Extrait le vecteur d'embedding brut (moyenné) de chaque rapport, sans le réduire à un score.

Remplace l'approche de 79 (similarité à des phrases-prototypes positives/
négatives), jugée trop grossière : réduire tout un rapport à un seul scalaire
"ton positif/négatif" écrase la quasi-totalité de l'information contenue
dans l'embedding. Ici, le vecteur complet (384 dimensions, mean pooling sur
les mêmes segments qu'en 79) est conservé -- la réduction de dimension
(PCA) et la sélection de ce qui compte seront faites par un modèle supervisé
en walk-forward (83), pas décidées à la main ici.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd

CORPUS = Path("data/output/corpus_rapports_annuels_v1.xlsx")
OUTPUT = Path("data/output/embeddings_bruts_rapports_v1.npz")
OUTPUT_META = Path("data/output/embeddings_bruts_rapports_v1_meta.csv")

CHUNK_SIZE = 800
MAX_DIGIT_RATIO = 0.30
MAX_CHUNKS_PAR_RAPPORT = 200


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
        doc_embedding = embeddings.mean(axis=0)
        doc_embedding = doc_embedding / (np.linalg.norm(doc_embedding) + 1e-9)

        vecteurs.append(doc_embedding)
        meta_rows.append({"societe": row["societe"], "annee": int(row["annee"]), "annee_cible": int(row["annee_cible"]), "n_segments": len(segments)})
        print(f"[{i+1}/{len(corpus)}] {row['societe']} {row['annee']} -> vecteur {doc_embedding.shape} ({len(segments)} segments)")

    matrice = np.vstack(vecteurs)
    meta = pd.DataFrame(meta_rows)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUTPUT, embeddings=matrice)
    meta.to_csv(OUTPUT_META, index=False, encoding="utf-8-sig")

    print(f"\nMatrice d'embeddings : {matrice.shape}")
    print(f"Créés : {OUTPUT} et {OUTPUT_META}")


if __name__ == "__main__":
    main()
