# -*- coding: utf-8 -*-
"""
Module de renforcement du RAG (BF6, boucle de renforcement).

Prend un incident validé par l'administrateur (soumis via le formulaire web)
et l'ajoute à la base de connaissances existante, SANS reconstruire tout l'index :
  1. Construit les 3 chunks (problème / diagnostic / résolution), en
     réutilisant exactement la même logique que 02_chunk.py.
  2. Génère les embeddings via l'API Gemini (embeddings.py).
  3. Insère/remplace les chunks dans PostgreSQL + pgvector (vector_store.py).
"""
import importlib

import vector_store
from embeddings import TASK_DOCUMENT, EmbeddingError, get_embeddings
from vector_store import VectorStoreError

# Réutilisation de la logique de chunking de 02_chunk.py (nom de fichier
# commençant par un chiffre : import via importlib)
_chunk_module = importlib.import_module("02_chunk")
build_chunks_for_incident = _chunk_module.build_chunks_for_incident


class ReinforcementError(Exception):
    """Erreur levée quand l'ajout d'un nouvel incident à la base échoue."""
    pass


def index_new_incident(incident_dict: dict) -> dict:
    """
    Ajoute un incident validé à la base de connaissances.

    Returns:
        {"incident_id": str, "nb_chunks_ajoutes": int}
    """
    chunks = build_chunks_for_incident(incident_dict)
    if not chunks:
        raise ReinforcementError(
            f"Aucun chunk généré pour l'incident {incident_dict.get('incident_id')} "
            "-- vérifiez que les sections obligatoires sont renseignées."
        )

    ids = [c["chunk_id"] for c in chunks]
    docs = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    try:
        embeddings = get_embeddings(docs, task_type=TASK_DOCUMENT)
    except EmbeddingError as exc:
        raise ReinforcementError(f"Échec de la génération d'embedding : {exc}") from exc

    # upsert : si l'incident est modifié puis re-validé, ses chunks sont
    # remplacés au lieu d'être dupliqués.
    try:
        vector_store.upsert(ids=ids, documents=docs, embeddings=embeddings, metadatas=metadatas)
    except VectorStoreError as exc:
        raise ReinforcementError(f"Échec de l'enregistrement dans la base : {exc}") from exc

    return {
        "incident_id": incident_dict["incident_id"],
        "nb_chunks_ajoutes": len(chunks),
    }
