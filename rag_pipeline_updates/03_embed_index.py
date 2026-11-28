# -*- coding: utf-8 -*-
"""
Étape 3 : Génération des embeddings (API Gemini) + Indexation PostgreSQL/pgvector
(Sprint 1, J11-J14)

Prérequis (fichier .env) :
    GEMINI_API_KEY : clé gratuite sur https://aistudio.google.com/apikey
    DATABASE_URL   : chaîne de connexion PostgreSQL Neon (postgresql://...)

Entrée  : data/chunks.json
Sortie  : table tma_chunks dans PostgreSQL (vidée puis reconstruite)
"""
import json
import sys
from pathlib import Path

import vector_store
from embeddings import (
    EMBED_MODEL, EmbeddingError, TASK_DOCUMENT,
    check_embeddings_available, get_embeddings,
)
from vector_store import VectorStoreError

BASE_DIR = Path(__file__).parent
CHUNKS_FILE = BASE_DIR / "data" / "chunks.json"


def main():
    if not check_embeddings_available():
        print("ERREUR : GEMINI_API_KEY n'est pas définie (fichier .env).")
        sys.exit(1)

    with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    print(f"Calcul des embeddings de {len(chunks)} chunks avec {EMBED_MODEL}...")
    try:
        embeddings = get_embeddings([c["text"] for c in chunks], task_type=TASK_DOCUMENT)
    except EmbeddingError as exc:
        print(f"ERREUR (embeddings) : {exc}")
        sys.exit(1)

    try:
        # On repart d'une base propre à chaque exécution complète du pipeline
        vector_store.reset()
        vector_store.upsert(
            ids=[c["chunk_id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            embeddings=embeddings,
            metadatas=[c["metadata"] for c in chunks],
        )
        total = vector_store.count()
    except VectorStoreError as exc:
        print(f"ERREUR (PostgreSQL) : {exc}")
        sys.exit(1)

    print(f"\n{len(chunks)} chunks indexés ({len(embeddings[0])} dimensions) dans PostgreSQL")
    print(f"Table '{vector_store.TABLE}' -- {total} documents")


if __name__ == "__main__":
    main()
