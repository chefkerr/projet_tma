# -*- coding: utf-8 -*-
"""
Module : Embeddings via l'API Gemini (Google) -- remplace Ollama / nomic-embed-text

Point unique utilisé par 03_embed_index.py, 04_test_search.py,
search_engine.py et reinforcement.py. Aucun modèle à installer en local :
tout passe par l'API (compatible avec un hébergement serverless type Vercel).

Variables d'environnement (côté serveur UNIQUEMENT) :
    GEMINI_API_KEY   : clé gratuite sur https://aistudio.google.com/apikey
    EMBED_MODEL      : défaut gemini-embedding-001
    EMBED_DIM        : dimension des vecteurs (défaut 768)

IMPORTANT : les vecteurs Gemini ne sont pas compatibles avec ceux d'Ollama.
Après ce changement, il faut réindexer (python 03_embed_index.py). La
collection porte un nouveau nom pour ne jamais mélanger les deux.
"""
import math
import os
import time

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import requests

EMBED_MODEL = os.environ.get("EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = int(os.environ.get("EMBED_DIM", "768"))
COLLECTION_NAME = "tma_incidents_gemini"

_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_BATCH_SIZE = 100          # nb max de textes par requête batch
_MAX_RETRIES = 4           # nouvelles tentatives sur 429 / 5xx
_TIMEOUT = 60

# Type de tâche Gemini : les documents indexés et les requêtes utilisateur
# sont encodés différemment, ce qui améliore la recherche.
TASK_DOCUMENT = "RETRIEVAL_DOCUMENT"
TASK_QUERY = "RETRIEVAL_QUERY"


class EmbeddingError(Exception):
    """Erreur levée quand le calcul d'un embedding échoue."""
    pass


def check_embeddings_available() -> bool:
    """Vérifie que la clé API Gemini est configurée (aucun appel réseau)."""
    return bool(os.environ.get("GEMINI_API_KEY"))


def _api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise EmbeddingError(
            "La variable d'environnement GEMINI_API_KEY n'est pas définie. "
            "Créez une clé gratuite sur https://aistudio.google.com/apikey et "
            "ajoutez-la dans le fichier .env de rag_pipeline_updates/."
        )
    return key


def _normalize(vec: list) -> list:
    # Obligatoire pour gemini-embedding-001 quand la dimension n'est pas 3072
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _post(url: str, payload: dict) -> dict:
    """POST avec gestion des erreurs et nouvelles tentatives (limites gratuites)."""
    headers = {"x-goog-api-key": _api_key(), "Content-Type": "application/json"}
    for attempt in range(_MAX_RETRIES + 1):
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=_TIMEOUT)
        except requests.exceptions.Timeout as exc:
            if attempt < _MAX_RETRIES:
                time.sleep(2 ** attempt)
                continue
            raise EmbeddingError("L'API Gemini a mis trop de temps à répondre.") from exc
        except requests.exceptions.RequestException as exc:
            raise EmbeddingError(f"Impossible de joindre l'API Gemini : {exc}") from exc

        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503) and attempt < _MAX_RETRIES:
            time.sleep(min(2 ** attempt * 5, 60))  # limite gratuite : on patiente
            continue
        if r.status_code in (400, 403) and "API key" in r.text:
            raise EmbeddingError("Clé GEMINI_API_KEY invalide ou refusée.")
        if r.status_code == 429:
            raise EmbeddingError(
                "Limite gratuite de l'API Gemini atteinte (429). Réessayez plus tard."
            )
        raise EmbeddingError(f"Erreur API Gemini HTTP {r.status_code} : {r.text[:500]}")


def get_embedding(text: str, task_type: str = TASK_QUERY) -> list:
    """Embedding d'un seul texte (par défaut : une requête utilisateur)."""
    data = _post(
        f"{_BASE_URL}/{EMBED_MODEL}:embedContent",
        {
            "model": f"models/{EMBED_MODEL}",
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": EMBED_DIM,
        },
    )
    try:
        return _normalize(data["embedding"]["values"])
    except (KeyError, TypeError) as exc:
        raise EmbeddingError(f"Réponse Gemini inattendue : {str(data)[:500]}") from exc


def get_embeddings(texts: list, task_type: str = TASK_DOCUMENT) -> list:
    """Embeddings de plusieurs textes (par défaut : des documents à indexer), par lots."""
    vectors = []
    for start in range(0, len(texts), _BATCH_SIZE):
        batch = texts[start:start + _BATCH_SIZE]
        data = _post(
            f"{_BASE_URL}/{EMBED_MODEL}:batchEmbedContents",
            {
                "requests": [
                    {
                        "model": f"models/{EMBED_MODEL}",
                        "content": {"parts": [{"text": t}]},
                        "taskType": task_type,
                        "outputDimensionality": EMBED_DIM,
                    }
                    for t in batch
                ]
            },
        )
        try:
            vectors.extend(_normalize(e["values"]) for e in data["embeddings"])
        except (KeyError, TypeError) as exc:
            raise EmbeddingError(f"Réponse Gemini inattendue : {str(data)[:500]}") from exc
    if len(vectors) != len(texts):
        raise EmbeddingError(f"{len(texts)} textes envoyés mais {len(vectors)} vecteurs reçus.")
    return vectors


if __name__ == "__main__":
    if not check_embeddings_available():
        print("ATTENTION : GEMINI_API_KEY n'est pas définie.")
    else:
        v = get_embedding("le site web est très lent")
        print(f"OK : {EMBED_MODEL} -> vecteur de {len(v)} dimensions")
