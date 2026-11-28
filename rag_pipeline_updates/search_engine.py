# -*- coding: utf-8 -*-
"""
Module BF4 : Recherche documentaire (RAG)

Fonction réutilisable de recherche sémantique, appelable depuis un script
CLI, une vue Django, ou tout autre point d'entrée.

Stockage : PostgreSQL + pgvector (vector_store.py) -- remplace ChromaDB.
Embeddings : API Gemini (embeddings.py) -- remplace Ollama.

Prérequis : avoir exécuté 03_embed_index.py au moins une fois.
"""
import embeddings as _emb
import vector_store
from embeddings import EmbeddingError
from vector_store import VectorStoreError


class SearchEngineError(Exception):
    """Erreur levée quand la recherche sémantique ne peut pas être exécutée."""
    pass


def get_embedding(text: str, task_type: str = _emb.TASK_QUERY) -> list:
    """Embedding d'un texte via l'API Gemini (par défaut : requête utilisateur)."""
    try:
        return _emb.get_embedding(text, task_type=task_type)
    except EmbeddingError as exc:
        raise SearchEngineError(str(exc)) from exc


def search_incidents(query: str, n_results: int = 3, candidate_pool: int = None) -> list:
    """
    Recherche sémantique dans la base de connaissances d'incidents.

    Stratégie : on récupère un pool plus large de candidats, on les regroupe
    par incident_id, on classe les incidents par la SOMME des similarités de
    leurs chunks retrouvés, puis on remplit le résultat incident par incident
    (tous les chunks du meilleur incident d'abord) jusqu'à n_results.

    Returns:
        [{"chunk_id": str, "text": str, "similarity": float, "metadata": {...}}, ...]
    """
    if candidate_pool is None:
        candidate_pool = max(n_results * 4, 12)

    query_embedding = get_embedding(query)

    try:
        candidates = vector_store.query(query_embedding, candidate_pool)
    except VectorStoreError as exc:
        raise SearchEngineError(str(exc)) from exc

    # Regroupement par incident_id
    by_incident = {}
    for c in candidates:
        by_incident.setdefault(c["metadata"]["incident_id"], []).append(c)

    # Score de l'incident = SOMME des similarités de ses chunks retrouvés
    # (récompense la cohérence de plusieurs chunks plutôt qu'un chunk isolé).
    incident_order = sorted(
        by_incident.keys(),
        key=lambda inc_id: sum(c["similarity"] for c in by_incident[inc_id]),
        reverse=True,
    )

    output = []
    for inc_id in incident_order:
        for c in sorted(by_incident[inc_id], key=lambda c: c["similarity"], reverse=True):
            if len(output) >= n_results:
                break
            output.append(c)
        if len(output) >= n_results:
            break

    return output


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "le site est très lent depuis ce matin"
    for r in search_incidents(q, n_results=3):
        print(f"[{r['similarity']}] {r['metadata']['incident_id']} ({r['metadata']['chunk_type']}) "
              f"-- {r['metadata']['label']}")
