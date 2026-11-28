# -*- coding: utf-8 -*-
"""
Module : Stockage vectoriel dans PostgreSQL + pgvector (remplace ChromaDB)

Pourquoi : sur Vercel, le disque est en lecture seule -- un dossier chroma_db/
local serait perdu. Les chunks et leurs vecteurs sont donc stockés dans la
même base PostgreSQL (Neon) que Django, avec l'extension pgvector.

Variable d'environnement :
    DATABASE_URL : chaîne de connexion PostgreSQL (Neon), ex.
                   postgresql://user:mdp@hote.neon.tech/neondb?sslmode=require

La similarité retournée est 1 - distance cosinus, exactement comme avec
ChromaDB (hnsw:space=cosine) : le reste du code n'a pas besoin de changer.
"""
import json
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import psycopg

from embeddings import EMBED_DIM, EMBED_MODEL

TABLE = "tma_chunks"


class VectorStoreError(Exception):
    """Erreur levée quand la base vectorielle est inaccessible ou absente."""
    pass


def _connect():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise VectorStoreError(
            "DATABASE_URL n'est pas définie. Ajoutez la chaîne de connexion Neon "
            "(postgresql://...) dans le fichier .env ou dans les variables Vercel."
        )
    try:
        return psycopg.connect(url, connect_timeout=15)
    except psycopg.Error as exc:
        raise VectorStoreError(f"Connexion PostgreSQL impossible : {exc}") from exc


def _vec(values) -> str:
    """Format texte accepté par pgvector : '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{float(v):.7g}" for v in values) + "]"


def ensure_schema():
    """Crée l'extension pgvector et la table des chunks si besoin (idempotent)."""
    with _connect() as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE} (
                chunk_id     TEXT PRIMARY KEY,
                incident_id  TEXT NOT NULL,
                document     TEXT NOT NULL,
                metadata     JSONB NOT NULL,
                embed_model  TEXT NOT NULL,
                embedding    vector({EMBED_DIM}) NOT NULL
            )
        """)
        conn.execute(
            f"CREATE INDEX IF NOT EXISTS {TABLE}_embedding_idx "
            f"ON {TABLE} USING hnsw (embedding vector_cosine_ops)"
        )


def reset():
    """Vide entièrement la base de connaissances (utilisé par 03_embed_index.py)."""
    ensure_schema()
    with _connect() as conn:
        conn.execute(f"TRUNCATE {TABLE}")


def upsert(ids, documents, embeddings, metadatas):
    """Ajoute ou remplace des chunks (même comportement que collection.upsert)."""
    ensure_schema()
    rows = [
        (cid, meta.get("incident_id", ""), doc, json.dumps(meta, ensure_ascii=False), EMBED_MODEL, _vec(emb))
        for cid, doc, emb, meta in zip(ids, documents, embeddings, metadatas)
    ]
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                f"""INSERT INTO {TABLE} (chunk_id, incident_id, document, metadata, embed_model, embedding)
                    VALUES (%s, %s, %s, %s::jsonb, %s, %s::vector)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        incident_id = EXCLUDED.incident_id,
                        document    = EXCLUDED.document,
                        metadata    = EXCLUDED.metadata,
                        embed_model = EXCLUDED.embed_model,
                        embedding   = EXCLUDED.embedding""",
                rows,
            )


def count() -> int:
    try:
        with _connect() as conn:
            return conn.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
    except psycopg.errors.UndefinedTable:
        return 0


def query(embedding, n_results: int) -> list:
    """
    Retourne les n_results chunks les plus proches :
    [{"chunk_id", "text", "similarity", "metadata"}, ...] triés par similarité décroissante.
    """
    try:
        with _connect() as conn:
            rows = conn.execute(
                f"""SELECT chunk_id, document, metadata, embedding <=> %s::vector AS distance
                    FROM {TABLE}
                    ORDER BY distance
                    LIMIT %s""",
                (_vec(embedding), n_results),
            ).fetchall()
    except psycopg.errors.UndefinedTable as exc:
        raise VectorStoreError(
            f"La table '{TABLE}' n'existe pas encore. Lancez d'abord 03_embed_index.py."
        ) from exc
    except psycopg.errors.DataException as exc:
        raise VectorStoreError(
            f"Dimensions incompatibles ({exc}). Réindexez avec 03_embed_index.py."
        ) from exc
    except psycopg.Error as exc:
        raise VectorStoreError(f"Erreur PostgreSQL pendant la recherche : {exc}") from exc

    return [
        {
            "chunk_id": chunk_id,
            "text": document,
            "similarity": round(1 - float(distance), 4),
            "metadata": metadata if isinstance(metadata, dict) else json.loads(metadata),
        }
        for chunk_id, document, metadata, distance in rows
    ]
