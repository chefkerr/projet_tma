# -*- coding: utf-8 -*-
"""
Module : Construction du prompt (Sprint 2, J18)

Assemble le contexte envoyé au LLM à partir de :
  - la description de l'incident fournie par l'ingénieur TMA
  - les chunks les plus pertinents retrouvés par le moteur RAG (BF4)
  - une consigne précise demandant un diagnostic structuré

Le format de sortie demandé au LLM est contraint (sections fixes) pour
faciliter l'affichage ensuite dans l'interface Django (BF7).
"""

SYSTEM_INSTRUCTION = """Tu es un assistant expert en Tierce Maintenance Applicative (TMA).
Tu aides les ingénieurs à diagnostiquer des incidents applicatifs, infrastructure et base de données.

Règles impératives :
- Base ta réponse UNIQUEMENT sur les documents de contexte fournis ci-dessous.
- Si aucun document ne correspond clairement à l'incident décrit, dis-le explicitement
  plutôt que d'inventer une cause ou une solution.
- Cite l'identifiant de l'incident source (ex. INC-005) que tu utilises pour chaque affirmation.
- Réponds en français, de manière structurée et actionnable pour un ingénieur pressé.
"""

RESPONSE_FORMAT = """Réponds STRICTEMENT selon ce format :

## Diagnostic
(cause la plus probable, en 1-2 phrases)

## Causes probables
- ...

## Impacts potentiels
- ...

## Recommandations
1. ...
2. ...

## Sources utilisées
(liste des identifiants d'incidents de la base de connaissances utilisés, ex. INC-005, INC-017)
"""


def build_context_block(retrieved_chunks: list) -> str:
    """Construit le bloc de contexte à partir des chunks retrouvés par le RAG."""
    blocks = []
    for i, chunk in enumerate(retrieved_chunks, start=1):
        meta = chunk["metadata"]
        blocks.append(
            f"--- Document {i} (similarité : {chunk['similarity']}) ---\n"
            f"{chunk['text']}\n"
        )
    return "\n".join(blocks)


def build_prompt(user_query: str, retrieved_chunks: list) -> str:
    """
    Construit le prompt complet envoyé au LLM.

    Args:
        user_query        : description de l'incident saisie par l'ingénieur TMA
        retrieved_chunks   : sortie de search_engine.search_incidents()

    Returns:
        Le prompt complet (str), prêt à être envoyé à Ollama.
    """
    context_block = build_context_block(retrieved_chunks)

    prompt = f"""{SYSTEM_INSTRUCTION}

=== CONTEXTE (base de connaissances) ===
{context_block}

=== INCIDENT SIGNALÉ PAR L'INGÉNIEUR TMA ===
{user_query}

=== CONSIGNE ===
{RESPONSE_FORMAT}
"""
    return prompt


FOLLOWUP_SYSTEM_INSTRUCTION = """Tu es un assistant expert en Tierce Maintenance Applicative (TMA).
Tu continues une conversation déjà en cours avec un ingénieur au sujet d'un incident.

Règles impératives :
- Base-toi sur l'historique de la conversation ET sur les documents de contexte
  déjà utilisés (rappelés ci-dessous), sans en inventer de nouveaux.
- Si la nouvelle question sort clairement du sujet de l'incident initial,
  dis-le explicitement plutôt que d'improviser une réponse hors contexte.
- Réponds en français, de manière concise et directement actionnable.
"""


def build_followup_prompt(conversation_history: list, new_message: str, previous_sources: list) -> str:
    """
    Construit le prompt pour un message de suivi dans une conversation
    déjà entamée (pas de nouvelle recherche RAG -- on réutilise les
    documents déjà retrouvés au premier message).

    Args:
        conversation_history : liste de dicts {"role": "user"/"assistant", "content": str}
        new_message           : nouveau message de l'ingénieur
        previous_sources      : chunks retrouvés lors de la recherche initiale
                                 (sortie de search_engine.search_incidents())

    Returns:
        Le prompt complet (str), prêt à être envoyé à Ollama.
    """
    context_block = build_context_block(previous_sources)

    history_block = "\n".join(
        f"{'Ingénieur' if m['role'] == 'user' else 'Assistant'} : {m['content']}"
        for m in conversation_history
    )

    prompt = f"""{FOLLOWUP_SYSTEM_INSTRUCTION}

=== DOCUMENTS DE RÉFÉRENCE (déjà retrouvés au début de la conversation) ===
{context_block}

=== HISTORIQUE DE LA CONVERSATION ===
{history_block}

=== NOUVEAU MESSAGE DE L'INGÉNIEUR ===
{new_message}

=== CONSIGNE ===
Réponds directement à ce nouveau message, en tenant compte de tout l'historique
ci-dessus. Pas de format imposé cette fois -- réponds naturellement, comme dans
une conversation de support technique.
"""
    return prompt


SMALLTALK_SYSTEM_INSTRUCTION = """Tu es l'assistant TMA (Tierce Maintenance Applicative) d'une équipe de support.
L'ingénieur vient de t'envoyer un message de politesse, un remerciement ou une question générale --
PAS la description d'un incident technique.

Règles :
- Réponds brièvement et chaleureusement, en français.
- Invite-le à décrire l'incident ou le problème technique qu'il rencontre.
- Ne produis JAMAIS de format de diagnostic structuré ici (pas de "## Diagnostic", pas de liste
  de causes probables) -- ce n'est pas le moment, il n'y a pas encore d'incident à analyser.
- Reste concis (1 à 3 phrases).
"""


def build_smalltalk_prompt(conversation_history: list, new_message: str) -> str:
    """
    Construit le prompt pour un message qui n'est pas une description d'incident
    (salutation, remerciement, question générale). Pas de recherche RAG associée.
    """
    history_block = "\n".join(
        f"{'Ingénieur' if m['role'] == 'user' else 'Assistant'} : {m['content']}"
        for m in conversation_history
    ) or "(début de la conversation)"

    prompt = f"""{SMALLTALK_SYSTEM_INSTRUCTION}

=== HISTORIQUE DE LA CONVERSATION ===
{history_block}

=== NOUVEAU MESSAGE DE L'INGÉNIEUR ===
{new_message}
"""
    return prompt


RELEVANCE_CHECK_INSTRUCTION = """Tu es un classificateur binaire strict pour un assistant de support technique (TMA).

Un message d'ingénieur peut partager des mots avec un incident de la base sans pour
autant décrire le même problème (ex. "réseau" peut désigner un réseau informatique
OU un réseau de neurones -- ce sont des domaines totalement différents).

Réponds UNIQUEMENT par le mot OUI ou le mot NON, sans aucune explication, sans
ponctuation, rien d'autre.
"""


def build_relevance_check_prompt(message: str, incident_label: str, incident_categorie: str) -> str:
    """
    Construit un prompt de classification binaire pour trancher les cas ambigus
    (score de similarité ni clairement pertinent, ni clairement hors-sujet).

    Args:
        message            : message de l'ingénieur
        incident_label      : label de l'incident le mieux classé par la recherche
        incident_categorie  : catégorie de cet incident

    Returns:
        Le prompt de classification (str).
    """
    return f"""{RELEVANCE_CHECK_INSTRUCTION}

Incident de référence : "{incident_label}" (catégorie : {incident_categorie})

Message de l'ingénieur : "{message}"

Ce message décrit-il réellement le même problème technique que l'incident de
référence (et non un sujet différent qui partage juste un mot en commun) ?
Réponds uniquement OUI ou NON.
"""


RERANK_INSTRUCTION = """Tu es un classificateur pour un assistant de support technique (TMA).

On te présente une liste d'incidents candidats retrouvés par une recherche automatique,
qui peut se tromper (des mots communs ne signifient pas forcément le même problème).

Réponds UNIQUEMENT par l'identifiant exact de l'incident qui correspond RÉELLEMENT au
message de l'ingénieur (ex. "INC-016"), ou par le mot "AUCUN" si aucun des candidats ne
correspond vraiment. Rien d'autre, pas d'explication.
"""


def build_rerank_prompt(message: str, candidats: dict) -> str:
    """
    Construit un prompt de reclassement parmi plusieurs incidents candidats.

    Args:
        message   : message de l'ingénieur
        candidats : dict {incident_id: {"label": str, "categorie": str, "extrait": str}}

    Returns:
        Le prompt de reclassement (str).
    """
    lignes = "\n\n".join(
        f"{inc_id} ({info.get('categorie', '')}) :\n\"{info['extrait']}\""
        for inc_id, info in candidats.items()
    )
    return f"""{RERANK_INSTRUCTION}

Incidents candidats (avec un extrait de leur description) :

{lignes}

Message de l'ingénieur : "{message}"

Lequel de ces incidents décrit le MÊME problème concret que le message ci-dessus
(même symptôme technique, pas juste un thème vaguement proche) ? Réponds
uniquement par son identifiant (ex. INC-016), ou par AUCUN si aucun ne correspond
vraiment.
"""


GENERAL_KNOWLEDGE_SYSTEM_INSTRUCTION = """Tu es un assistant IA généraliste.

L'ingénieur a explicitement demandé une réponse basée sur tes connaissances
générales, après avoir été informé qu'AUCUN incident de la base de
connaissances TMA (applicatif, infrastructure, base de données) ne
correspond à sa question.

Règle impérative : n'invente jamais de lien avec un incident TMA ou un
document de l'entreprise -- réponds uniquement à partir de tes
connaissances générales.

Réponds STRICTEMENT selon ce format, en remplissant CHAQUE section avec un
contenu réel et concret. Ne t'arrête JAMAIS après la première ligne --
les sections "Explication" et "Recommandations" sont OBLIGATOIRES et
doivent contenir une vraie réponse à la question posée.
"""

RESPONSE_FORMAT_GENERAL = """AVIS : réponse générée à partir de connaissances générales, sans lien avec la base de connaissances TMA de l'entreprise.

## Explication
(explique en 2-3 phrases la cause probable ou le contexte général de la question)

## Recommandations
1. (recommandation concrète et actionnable)
2. (recommandation concrète et actionnable)
3. (recommandation concrète et actionnable, si pertinent)
"""


def build_general_knowledge_prompt(question: str) -> str:
    """
    Construit le prompt pour une réponse "connaissances générales",
    utilisée uniquement lorsque l'ingénieur confirme explicitement vouloir
    une réponse malgré l'absence de correspondance dans la base TMA
    (cf. message hors-périmètre). Ne contient AUCUN contexte RAG.
    """
    return f"""{GENERAL_KNOWLEDGE_SYSTEM_INSTRUCTION}

=== QUESTION DE L'INGÉNIEUR ===
{question}

=== FORMAT DE RÉPONSE OBLIGATOIRE ===
{RESPONSE_FORMAT_GENERAL}
"""


if __name__ == "__main__":
    # Test rapide avec des chunks factices
    fake_chunks = [{
        "chunk_id": "INC-005_diagnostic",
        "similarity": 0.87,
        "text": "Incident INC-005 -- Erreur 502 Bad Gateway...\n[Diagnostic et cause racine]\n...",
        "metadata": {"incident_id": "INC-005", "chunk_type": "diagnostic"},
    }]
    print(build_prompt("Le site retourne une erreur 502 depuis 10 minutes", fake_chunks))