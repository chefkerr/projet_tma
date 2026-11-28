# -*- coding: utf-8 -*-
"""
Module BF5 : Génération du diagnostic via LLM distant (Groq, offre gratuite)

Envoie le prompt construit par prompt_builder.py à l'API Groq
(compatible OpenAI) et retourne le diagnostic en langage naturel.

L'interface publique est identique à l'ancienne version Ollama :
    - generate_diagnostic(prompt, temperature, num_predict, model) -> dict
    - check_llm_available() -> bool
    - GenerationError
    - LLM_MODEL
Django (diagnostics/views_api.py), le contrôle de pertinence, le reclassement
et 05_generate_diagnostic.py continuent donc de fonctionner sans modification.

Variables d'environnement (côté serveur UNIQUEMENT, jamais dans VITE_*) :
    GROQ_API_KEY     : clé API Groq, gratuite sur https://console.groq.com/keys
    LLM_MODEL        : modèle (défaut : openai/gpt-oss-120b)
    LLM_MIN_TOKENS   : plancher de tokens de sortie (défaut : 1500)
    LLM_TIMEOUT      : timeout en secondes par requête (défaut : 120)
    LLM_MAX_RETRIES  : nouvelles tentatives automatiques (défaut : 2)

Remarque : les embeddings (search_engine.py, 03_embed_index.py,
reinforcement.py) ne passent PAS par ce module et restent sur Ollama.
"""
import os
import time

# Chargement optionnel d'un fichier .env local (pip install python-dotenv).
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import openai

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
LLM_MODEL = os.environ.get("LLM_MODEL") or "openai/gpt-oss-120b"
LLM_MIN_TOKENS = int(os.environ.get("LLM_MIN_TOKENS", "1500"))
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "120"))
LLM_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES", "2"))

_client = None


class GenerationError(Exception):
    """Erreur levée quand la génération du diagnostic échoue."""
    pass


def _get_client() -> openai.OpenAI:
    """Crée (une seule fois) le client Groq à partir de GROQ_API_KEY."""
    global _client
    if _client is not None:
        return _client

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise GenerationError(
            "La variable d'environnement GROQ_API_KEY n'est pas définie. "
            "Créez une clé gratuite sur https://console.groq.com/keys et ajoutez-la "
            "dans le fichier .env de rag_pipeline_updates/."
        )

    _client = openai.OpenAI(
        api_key=api_key,
        base_url=GROQ_BASE_URL,
        timeout=LLM_TIMEOUT,
        max_retries=LLM_MAX_RETRIES,  # réessaie seul sur 429 / 5xx / coupures réseau
    )
    return _client


def check_llm_available() -> bool:
    """Vérifie que la clé API Groq est configurée (aucun appel réseau)."""
    return bool(os.environ.get("GROQ_API_KEY"))


def generate_diagnostic(prompt: str, temperature: float = 0.2, num_predict: int = 400, model: str = None) -> dict:
    """
    Envoie le prompt au LLM et retourne le diagnostic généré.

    Args:
        prompt      : prompt complet construit par prompt_builder
        temperature : température du modèle (basse = réponses plus factuelles)
        num_predict : nombre max de tokens générés (relevé à LLM_MIN_TOKENS au
                      minimum, car gpt-oss "réfléchit" avant d'écrire sa réponse)
        model       : force un modèle spécifique pour cet appel (sinon LLM_MODEL)

    Returns:
        {"diagnostic": str, "modele": str, "temps_traitement": float}
    """
    start = time.time()
    modele_utilise = model or LLM_MODEL
    client = _get_client()
    max_tokens = max(num_predict, LLM_MIN_TOKENS)

    try:
        completion = client.chat.completions.create(
            model=modele_utilise,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_completion_tokens=max_tokens,
        )
    except openai.AuthenticationError as exc:
        raise GenerationError(
            "Clé API Groq refusée (401). Vérifiez GROQ_API_KEY dans le fichier .env."
        ) from exc
    except openai.NotFoundError as exc:
        raise GenerationError(
            f"Modèle '{modele_utilise}' introuvable chez Groq (404). "
            "Vérifiez LLM_MODEL (liste : https://console.groq.com/docs/models)."
        ) from exc
    except openai.RateLimitError as exc:
        raise GenerationError(
            "Limite gratuite de Groq atteinte (429 : trop de requêtes par minute ou par jour). "
            f"Patientez un peu puis réessayez. Détail : {exc.message}"
        ) from exc
    except openai.APITimeoutError as exc:
        raise GenerationError(
            f"Groq a mis trop de temps à répondre (timeout {LLM_TIMEOUT:.0f}s). Réessayez."
        ) from exc
    except openai.APIConnectionError as exc:
        raise GenerationError(
            "Impossible de joindre Groq. Vérifiez la connexion Internet / le proxy."
        ) from exc
    except openai.APIStatusError as exc:
        raise GenerationError(
            f"Groq a renvoyé une erreur HTTP {exc.status_code} : {exc.message}"
        ) from exc

    elapsed = round(time.time() - start, 2)

    if not completion.choices:
        raise GenerationError(f"Réponse inattendue de Groq (aucun choix) : {completion}")
    choice = completion.choices[0]
    diagnostic_text = (choice.message.content or "").strip()
    if not diagnostic_text:
        if choice.finish_reason == "length":
            raise GenerationError(
                f"Réponse vide : la limite de {max_tokens} tokens a été atteinte avant la "
                "réponse finale. Augmentez LLM_MIN_TOKENS dans le .env."
            )
        raise GenerationError(f"Réponse vide de Groq (finish_reason={choice.finish_reason}).")

    return {
        "diagnostic": diagnostic_text,
        "modele": modele_utilise,
        "temps_traitement": elapsed,
    }


if __name__ == "__main__":
    print(f"Fournisseur : Groq -- modèle : {LLM_MODEL}")
    if not check_llm_available():
        print("ATTENTION : GROQ_API_KEY n'est pas définie.")
        print("Créez une clé gratuite sur https://console.groq.com/keys")
    else:
        try:
            result = generate_diagnostic("Réponds uniquement 'OK' si tu reçois bien ce message.")
            print(f"Réponse ({result['temps_traitement']}s) : {result['diagnostic']}")
        except GenerationError as exc:
            print(f"ERREUR : {exc}")
