# -*- coding: utf-8 -*-
"""
Étape 4 : Tests & revue Sprint 1 (J15)

Vérifie que la recherche sémantique retrouve bien les bons incidents
à partir d'une description en langage naturel.

Usage :
    python 04_test_search.py "le site est très lent depuis ce matin"
    python 04_test_search.py   # lance une batterie de requêtes de test prédéfinies
"""
import sys

import vector_store
from search_engine import SearchEngineError, get_embedding

TEST_QUERIES = [
    "le site web est très lent depuis ce matin",
    "impossible de se connecter à la base de données, trop de connexions",
    "le certificat du site a expiré",
    "les emails de confirmation de commande ne partent plus",
    "le serveur n'a plus d'espace disque",
]


def search(query: str, n_results: int = 3):
    results = vector_store.query(get_embedding(query), n_results)
    print(f"\nRequête : \"{query}\"")
    print("-" * 70)
    for i, r in enumerate(results, start=1):
        meta = r["metadata"]
        print(f"  #{i} [{r['similarity']:.3f}] {meta['incident_id']} ({meta['chunk_type']}) "
              f"-- {meta['label'][:60]}")
    print()


def main():
    n = vector_store.count()
    if n == 0:
        print("ERREUR : base vide. Lancez d'abord 03_embed_index.py.")
        sys.exit(1)
    print(f"Base chargée : {n} chunks indexés.\n")

    try:
        if len(sys.argv) > 1:
            search(" ".join(sys.argv[1:]))
        else:
            print("Aucune requête fournie -- lancement de la batterie de tests prédéfinis :")
            for q in TEST_QUERIES:
                search(q)
    except (SearchEngineError, vector_store.VectorStoreError) as exc:
        print(f"ERREUR : {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
