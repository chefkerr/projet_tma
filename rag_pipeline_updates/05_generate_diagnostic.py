# -*- coding: utf-8 -*-
"""
Étape 5 : Pipeline complet de diagnostic (Sprint 2, J16-J23)

Enchaîne : recherche sémantique (BF4) -> construction du prompt ->
génération du diagnostic (BF5) -> traçabilité (BF8).

C'est ce script (ou sa logique, une fois extraite en fonctions) qui sera
appelé depuis la vue Django lorsque l'ingénieur TMA soumet un incident.

Usage :
    python3 05_generate_diagnostic.py "le site retourne une erreur 502 depuis 10 minutes"
"""
import sys

from search_engine import search_incidents, SearchEngineError
from prompt_builder import build_prompt
from generate_diagnostic import generate_diagnostic, check_llm_available, GenerationError, LLM_MODEL
from traceability import log_analysis


def diagnose(user_query: str, n_results: int = 3) -> dict:
    """
    Fonction principale, appelable depuis Django ou un script CLI.

    Returns:
        {
            "diagnostic": str,
            "sources": [...],           # chunks utilisés pour le contexte
            "modele": str,
            "temps_traitement": float,
        }
    """
    # 1. BF4 : recherche sémantique
    retrieved_chunks = search_incidents(user_query, n_results=n_results)

    if not retrieved_chunks:
        raise SearchEngineError("Aucun document trouvé dans la base de connaissances.")

    # 2. Construction du prompt
    prompt = build_prompt(user_query, retrieved_chunks)

    # 3. BF5 : génération du diagnostic
    result = generate_diagnostic(prompt)

    # 4. BF8 : traçabilité
    log_analysis(user_query, retrieved_chunks, result)

    return {
        "diagnostic": result["diagnostic"],
        "sources": retrieved_chunks,
        "modele": result["modele"],
        "temps_traitement": result["temps_traitement"],
    }


def main():
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = "Le site retourne une erreur 502 Bad Gateway depuis 10 minutes en pleine journée"

    print(f"Vérification de la configuration de l'API (modèle '{LLM_MODEL}')...")
    if not check_llm_available():
        print("\nATTENTION : GROQ_API_KEY n'est pas définie.")
        print("Créez une clé gratuite sur https://console.groq.com/keys et ajoutez-la dans le .env.")
        sys.exit(1)

    print(f"\nIncident signalé : \"{query}\"")
    print("Recherche des documents pertinents...")

    try:
        result = diagnose(query)
    except SearchEngineError as exc:
        print(f"\nERREUR (recherche) : {exc}")
        sys.exit(1)
    except GenerationError as exc:
        print(f"\nERREUR (génération) : {exc}")
        sys.exit(1)

    print(f"\n{len(result['sources'])} document(s) source(s) utilisé(s) :")
    for s in result["sources"]:
        print(f"  - {s['metadata']['incident_id']} ({s['metadata']['chunk_type']}) "
              f"-- similarité {s['similarity']}")

    print(f"\n{'=' * 70}")
    print(f"DIAGNOSTIC (généré en {result['temps_traitement']}s par {result['modele']})")
    print(f"{'=' * 70}\n")
    print(result["diagnostic"])
    print(f"\n{'=' * 70}")
    print("Analyse enregistrée dans PostgreSQL (traçabilité BF8).")


if __name__ == "__main__":
    main()
