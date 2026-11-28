# -*- coding: utf-8 -*-
"""
API REST (BF7) : chatbot avec mémoire + gestion du formulaire de renforcement.

Le chatbot applique une mémoire "hybride" :
  - 1er message d'une conversation -> recherche RAG complète.
  - Messages suivants -> on vérifie d'abord si le sujet a changé (nouvelle
    recherche rapide comparée aux incidents déjà utilisés) ; si c'est bien
    une suite du même sujet, on réutilise les documents déjà retrouvés
    (pas de nouvelle recherche RAG), ce qui accélère nettement les échanges
    de suivi.
"""
import importlib
import os
import re

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status as http_status

from .models import Conversation, Message, IncidentSubmission
from .serializers import (
    ConversationSerializer, ConversationListSerializer,
    MessageSerializer, IncidentSubmissionSerializer,
)

from search_engine import search_incidents, SearchEngineError
from prompt_builder import (
    build_prompt, build_followup_prompt, build_smalltalk_prompt,
    build_relevance_check_prompt, build_rerank_prompt, build_general_knowledge_prompt,
)
from generate_diagnostic import generate_diagnostic, check_llm_available, GenerationError, LLM_MODEL
from reinforcement import index_new_incident, ReinforcementError

# Seuil de similarité au-delà duquel on considère qu'un nouveau message
# introduit un sujet différent du fil de discussion en cours.
#
# IMPORTANT : les seuils ci-dessous avaient été calibrés avec les embeddings
# Ollama (nomic-embed-text). Avec Gemini, les scores de similarité n'ont pas
# la même échelle : ils sont maintenant réglables par variables
# d'environnement (SEUIL_*) pour pouvoir les recalibrer sans toucher au code.
# Regardez les lignes [DEBUG] (logs Vercel ou terminal) pour voir les scores réels.
SEUIL_NOUVEAU_SUJET = float(os.environ.get("SEUIL_NOUVEAU_SUJET", "0.60"))

# En dessous de ce seuil, on considère qu'AUCUN incident de la base ne
# correspond réellement à la question -- on répond directement sans appeler
# le LLM, plutôt que de risquer une hallucination en forçant un diagnostic
# à partir de documents non pertinents.
SEUIL_HORS_PERIMETRE = float(os.environ.get("SEUIL_HORS_PERIMETRE", "0.45"))

# Seuil plancher encore plus bas : en dessous, même élargir la recherche ne
# changerait rien (le sujet est manifestement sans rapport, ex. une question
# de cuisine ou de RH) -- on rejette immédiatement, sans appel LLM.
SEUIL_HORS_PERIMETRE_ABSOLU = SEUIL_HORS_PERIMETRE

# Zone ambiguë : ni assez bas pour rejeter d'office, ni assez haut pour faire
# entièrement confiance au score numérique (cas des coïncidences lexicales,
# ex. "réseau" informatique vs "réseau de neurones"). Dans cette zone, on
# demande une confirmation sémantique explicite au LLM avant de continuer.
#
# Valeur calibrée sur les tests observés : les VRAIS positifs se situent
# systématiquement entre 0.70 et 0.76 (ex. INC-005 à 0.7192, INC-042 à
# 0.7172), tandis que les FAUX positifs se situent entre 0.60 et 0.65
# (ex. INC-019 à 0.60, INC-024/032/025 à 0.60-0.64). Un seuil à 0.72 coupait
# à tort en plein milieu de la zone des vrais positifs, les envoyant vers une
# vérification LLM qui peut se tromper même quand le recoupement lexical est
# bon. 0.70 fait confiance directement aux scores élevés (rapide, fiable),
# tout en gardant la vérification pour la zone réellement à risque.
SEUIL_CONFIANCE_ELEVEE = float(os.environ.get("SEUIL_CONFIANCE_ELEVEE", "0.70"))

# Nombre de candidats élargis examinés quand le score seul ne permet pas de
# conclure -- plus large que les 3 résultats "rapides" habituels, pour donner
# une chance au bon incident de figurer dans la liste même s'il n'est pas
# dans le tout premier trio (cas des reformulations qui s'éloignent du texte
# source d'un incident réellement pertinent).
TAILLE_POOL_ELARGI = 9


# Modèle utilisé spécifiquement pour la vérification de pertinence sémantique.
# Idéalement un modèle qui suit fidèlement une consigne stricte (OUI/NON), mais
# configurable indépendamment : par défaut, on réutilise simplement LLM_MODEL
# (le modèle déjà utilisé pour la génération principale, donc pas de dépendance
# à un second modèle qui pourrait ne pas être installé ou incompatible avec le
# matériel disponible). Surchargez avec la variable d'environnement
# MODELE_CLASSIFICATION si vous voulez forcer un modèle différent.
MODELE_CLASSIFICATION = os.environ.get("MODELE_CLASSIFICATION", LLM_MODEL)

# Mots trop génériques pour servir de preuve de pertinence -- ils apparaissent
# dans presque tous les incidents, donc leur seule présence ne prouve rien
# (c'est justement ce qui piège le classificateur sur "réseau" informatique
# vs "réseau de neurones").
MOTS_GENERIQUES = {
    "le", "la", "les", "de", "du", "des", "un", "une", "et", "ou", "sur", "dans",
    "pour", "par", "avec", "depuis", "apres", "après", "cette", "cet", "ces",
    "serveur", "systeme", "système", "application", "applicatif", "base",
    "donnees", "données", "reseau", "réseau", "production", "technique",
    "incident", "probleme", "problème", "erreur",
}


def _mots_significatifs(texte: str) -> set:
    """Extrait les mots significatifs d'un texte (hors mots génériques/courts).

    Inclut les nombres (ex. '502', '404') : un code d'erreur numérique est
    souvent le signal de correspondance le plus fiable entre une question et
    un incident, il ne doit surtout pas être ignoré comme un mot générique.
    """
    mots = re.findall(r"[a-zàâäéèêëïîôöùûüç0-9]+", texte.lower())
    return {
        m for m in mots
        if (len(m) > 3 or (m.isdigit() and len(m) >= 3)) and m not in MOTS_GENERIQUES
    }


def _chevauchement_lexical(message: str, label_incident: str) -> bool:
    """
    Vérification déterministe de sécurité : exige qu'au moins un mot
    significatif soit commun entre le message et le label de l'incident,
    en plus de l'avis du LLM. Filtre les faux positifs du type "réseau"
    informatique confondu avec "réseau de neurones" -- un mot générique
    partagé ne suffit jamais à lui seul à valider une correspondance.
    """
    mots_message = _mots_significatifs(message)
    mots_label = _mots_significatifs(label_incident)
    return bool(mots_message & mots_label)


def _regrouper_par_incident(sources):
    """Regroupe une liste de chunks par incident_id -> {incident_id: [chunks]}."""
    groupes = {}
    for s in sources:
        groupes.setdefault(s["metadata"]["incident_id"], []).append(s)
    return groupes


def _reclasser_parmi_plusieurs_candidats(message: str, sources_elargies: list):
    """
    Élargit la décision à plusieurs incidents candidats (pas seulement le
    premier). Au lieu de demander au LLM "lequel de ces N candidats
    correspond ?" en une seule fois (tâche complexe où il peut choisir un
    candidat qui n'est PAS le mieux classé, ignorant ainsi le bon candidat
    resté sans réponse), on vérifie CHAQUE candidat individuellement, du
    meilleur score au moins bon, avec une question binaire simple (OUI/NON),
    et on s'arrête au premier qui passe à la fois le LLM et le filtre
    lexical. Plus robuste : le meilleur candidat est toujours examiné en
    premier, jamais court-circuité par un mauvais choix du LLM parmi
    plusieurs options.

    Returns:
        (incident_id_choisi_ou_None, chunks_de_cet_incident_ou_liste_vide)
    """
    groupes = _regrouper_par_incident(sources_elargies)

    # Classer les incidents par leur meilleur score (déjà à peu près dans cet
    # ordre du fait du regroupement de search_incidents, mais on le refait
    # explicitement pour être sûr).
    ordre = sorted(
        groupes.keys(),
        key=lambda inc_id: max(c["similarity"] for c in groupes[inc_id]),
        reverse=True,
    )

    for inc_id in ordre:
        chunks = groupes[inc_id]
        meilleur_chunk = max(chunks, key=lambda c: c["similarity"])
        label = meilleur_chunk["metadata"]["label"]
        categorie = meilleur_chunk["metadata"].get("categorie", "")

        # Garde-fou lexical D'ABORD (gratuit, déterministe) -- inutile de
        # solliciter le LLM si aucun mot significatif n'est même partagé.
        if not _chevauchement_lexical(message, label):
            print(f"[DEBUG] {inc_id} écarté (score {meilleur_chunk['similarity']}) : "
                  f"aucun recoupement lexical avec le label {label!r}")
            continue

        pertinent = _verifier_pertinence_semantique(message, meilleur_chunk)
        print(f"[DEBUG] {inc_id} (score {meilleur_chunk['similarity']}) -- "
              f"recoupement lexical OK, avis LLM : {'OUI' if pertinent else 'NON'}")

        if pertinent:
            return inc_id, chunks

    return None, []


def _verifier_pertinence_semantique(message: str, top_source: dict) -> bool:
    """
    Demande au LLM de confirmer si le message correspond réellement à
    l'incident le mieux classé, pour les cas où le score de similarité seul
    ne permet pas de trancher (zone ambiguë entre SEUIL_HORS_PERIMETRE et
    SEUIL_CONFIANCE_ELEVEE).

    En cas d'échec de cet appel (modèle de classification indisponible, erreur
    API, etc.), on considère PAR PRUDENCE que ce n'est PAS pertinent --
    mieux vaut répondre "hors périmètre" à tort que risquer une hallucination
    si la vérification elle-même est en panne.
    """
    meta = top_source["metadata"]
    prompt = build_relevance_check_prompt(message, meta["label"], meta.get("categorie", ""))
    try:
        result = generate_diagnostic(prompt, temperature=0.0, num_predict=5, model=MODELE_CLASSIFICATION)
    except Exception:
        return False
    reponse = result["diagnostic"].strip().upper()
    return reponse.startswith("OUI")

MESSAGE_HORS_PERIMETRE = (
    "Aucun incident similaire n'a été trouvé dans la base de connaissances TMA "
    "(applicatif, infrastructure, base de données). Cette question semble hors du "
    "périmètre de cet assistant, dédié au diagnostic d'incidents techniques.\n\n"
    "Si vous rencontrez un incident dans l'un de ces domaines, décrivez-le et je "
    "ferai une recherche. S'il s'agit d'un nouveau cas non couvert par la base, "
    "vous pouvez aussi le soumettre via le formulaire de renforcement.\n\n"
    "Sinon, je peux tout de même essayer de répondre à partir de mes connaissances "
    "générales (donc SANS lien avec la base de connaissances TMA de l'entreprise) -- "
    "répondez \"oui\" si vous le souhaitez."
)

# Détecte une confirmation explicite de l'ingénieur (ex. "oui") faisant suite
# au message hors-périmètre, pour déclencher -- uniquement dans ce cas précis,
# et seulement sur demande explicite -- une réponse issue des connaissances
# générales du LLM (sans aucun contexte RAG, clairement annoncée comme telle).
CONFIRMATION_PATTERN = re.compile(
    r"^(oui|ouais|ouai|ok|okay|d'accord|daccord|vas-?y|vas y|why not|allez)\s*[!.?]*$",
    re.IGNORECASE,
)

# Messages de politesse / conversation générale : pas d'incident à diagnostiquer,
# donc pas de recherche RAG ni de format de diagnostic imposé.
SMALLTALK_PATTERN = re.compile(
    r"^(bonjour|salut|bonsoir|coucou|hello|hi|merci|au revoir|à bientôt|bonne journée|"
    r"comment (ça va|allez[ -]vous)|ça va\s*\??|ok|d'accord|super|parfait)\s*[!.?]*$",
    re.IGNORECASE,
)


def _incident_ids_in(sources):
    return {s["metadata"]["incident_id"] for s in sources}


def _est_smalltalk(message: str) -> bool:
    """Détecte les messages de politesse/conversation générale (pas un incident à diagnostiquer)."""
    text = message.strip()
    if SMALLTALK_PATTERN.match(text):
        return True
    # Message très court sans structure de phrase (probablement pas une description d'incident)
    return len(text.split()) <= 2


# Indices qu'un message fait référence à la réponse précédente plutôt qu'il
# ne décrit un nouvel incident (ex. "explique-moi ça", "pourquoi ?", "détaille").
FOLLOWUP_HINT_PATTERN = re.compile(
    r"\b(explique|expliquer|explique-moi|explique moi|détaille|detaille|précise|precise|"
    r"développe|developpe|pourquoi|comment ça|comment ca|peux-tu|peux tu|"
    r"et si|resume|résume|reformule|traduis|clarifie)\b",
    re.IGNORECASE,
)

# Longueur maximale (en mots) pour qu'un message soit considéré comme un
# suivi court par défaut, même sans mot-indice explicite.
SEUIL_MOTS_SUIVI_COURT = 8


def _est_suivi_court(message: str, history_qs: list) -> bool:
    """
    Détecte un message de suivi qui fait référence à la réponse précédente
    (ex. "explique-moi les recommandations") plutôt qu'une description d'un
    nouvel incident -- dans ce cas, AUCUNE recherche RAG n'est nécessaire,
    on réutilise directement le contexte déjà établi.

    Condition : il doit déjà exister, dans cette conversation, un vrai
    diagnostic (recherche RAG ayant abouti, pas un message hors-périmètre
    ni un simple échange de politesse) -- sinon il n'y a rien à "expliquer".
    """
    dernier_diagnostic = next(
        (m for m in reversed(history_qs) if m.role == "assistant" and m.a_declenche_recherche), None
    )
    if dernier_diagnostic is None:
        return False
    # Un message hors-périmètre a aussi a_declenche_recherche=True -- il ne
    # faut pas le considérer comme un "vrai" diagnostic à approfondir.
    if dernier_diagnostic.content.strip() == MESSAGE_HORS_PERIMETRE.strip():
        return False

    text = message.strip()
    if FOLLOWUP_HINT_PATTERN.search(text):
        return True
    return len(text.split()) <= SEUIL_MOTS_SUIVI_COURT


@api_view(["POST"])
def chat(request):
    """
    Body attendu : {"conversation_id": int|null, "message": str}
    Retourne : {"conversation_id": int, "message": {...}} (le message assistant généré)

    Logique de décision :
      1. Message de politesse/général -> réponse conversationnelle, pas de RAG.
      2. 1er message "réel" de la conversation -> recherche RAG complète.
      3. Message suivant -> réutilise le contexte déjà établi, sauf si le sujet
         a clairement changé (nouvelle recherche déclenchée dans ce cas).
    """
    message_text = (request.data.get("message") or "").strip()
    conversation_id = request.data.get("conversation_id")

    if not message_text:
        return Response({"erreur": "Le message ne peut pas être vide."}, status=http_status.HTTP_400_BAD_REQUEST)

    if not check_llm_available():
        return Response(
            {"erreur": "Le service IA n'est pas configuré (clé GROQ_API_KEY manquante côté serveur)."},
            status=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if conversation_id:
        conversation = get_object_or_404(Conversation, pk=conversation_id, owner=request.user)
    else:
        conversation = Conversation.objects.create(titre=message_text[:80], owner=request.user)

    history_qs = list(conversation.messages.order_by("created_at"))
    is_first_message = len(history_qs) == 0

    # --- Cas particulier : l'ingénieur confirme vouloir une réponse issue des
    # connaissances générales du LLM, suite à un message hors-périmètre. ---
    # Détection déterministe (pas de LLM sollicité pour cette détection) :
    # le dernier message assistant doit être EXACTEMENT le message hors-périmètre,
    # et le nouveau message doit être une confirmation explicite (ex. "oui").
    dernier_msg_assistant = next((m for m in reversed(history_qs) if m.role == "assistant"), None)
    if (
        dernier_msg_assistant is not None
        and dernier_msg_assistant.content.strip() == MESSAGE_HORS_PERIMETRE.strip()
        and CONFIRMATION_PATTERN.match(message_text.strip())
    ):
        # La "vraie" question est celle posée juste avant le message hors-périmètre.
        question_originale = next(
            (m.content for m in reversed(history_qs) if m.role == "user"), message_text
        )
        prompt_general = build_general_knowledge_prompt(question_originale)
        try:
            result = generate_diagnostic(prompt_general)
        except GenerationError as exc:
            return Response({"erreur": f"Erreur de génération : {exc}"}, status=http_status.HTTP_502_BAD_GATEWAY)

        Message.objects.create(conversation=conversation, role="user", content=message_text)
        assistant_msg = Message(
            conversation=conversation,
            role="assistant",
            content=result["diagnostic"],
            modele_ia=result["modele"],
            temps_traitement=result["temps_traitement"],
            a_declenche_recherche=False,
        )
        assistant_msg.sources = []
        assistant_msg.save()
        conversation.save()

        return Response({
            "conversation_id": conversation.id,
            "message": MessageSerializer(assistant_msg).data,
        })

    try:
        if _est_smalltalk(message_text):
            conv_history = [{"role": m.role, "content": m.content} for m in history_qs]
            prompt = build_smalltalk_prompt(conv_history, message_text)
            sources = []
            a_declenche_recherche = False
            hors_perimetre = False

        elif _est_suivi_court(message_text, history_qs):
            # Message court de type "explique-moi ça", "et pourquoi ?", "détaille"
            # -- il ne décrit pas un nouvel incident, donc AUCUNE recherche RAG
            # n'est nécessaire : on réutilise directement le contexte déjà établi
            # par le dernier vrai diagnostic de la conversation.
            dernier_diagnostic = next(
                (m for m in reversed(history_qs) if m.role == "assistant" and m.a_declenche_recherche), None
            )
            sources = dernier_diagnostic.sources if dernier_diagnostic else []
            conv_history = [{"role": m.role, "content": m.content} for m in history_qs]
            prompt = build_followup_prompt(conv_history, message_text, sources)
            a_declenche_recherche = False
            hors_perimetre = False

        else:
            # Une SEULE recherche, directement à taille élargie -- on en tire à la
            # fois le score rapide (3 premiers résultats) et le pool complet pour
            # le reclassement si besoin, sans refaire un aller-retour embedding +
            # ChromaDB une deuxième fois (optimisation : avant, 2 recherches
            # séparées étaient faites pour les cas en zone ambiguë).
            sources_elargies = search_incidents(message_text, n_results=TAILLE_POOL_ELARGI)
            quick_sources = sources_elargies[:3]
            best_similarity = quick_sources[0]["similarity"] if quick_sources else 0.0
            a_declenche_recherche = True

            if best_similarity < SEUIL_HORS_PERIMETRE_ABSOLU:
                # Score si bas qu'aucun élargissement de recherche ne changera
                # la conclusion -- on rejette immédiatement, sans appel LLM
                # supplémentaire (rapide et gratuit pour les cas évidents,
                # ex. une question de cuisine ou de RH).
                hors_perimetre = True
                sources = quick_sources

            elif best_similarity < SEUIL_CONFIANCE_ELEVEE:
                # Score intermédiaire : ni assez bas pour rejeter d'office, ni
                # assez haut pour faire confiance d'emblée. Avant de conclure
                # "hors périmètre", on laisse le LLM choisir parmi les candidats
                # déjà récupérés dans le pool élargi ci-dessus.
                print(f"[DEBUG] Zone ambiguë -- best_similarity={best_similarity}")
                print(f"[DEBUG] Pool élargi ({len(sources_elargies)} chunks) : "
                      f"{[(s['metadata']['incident_id'], s['similarity']) for s in sources_elargies]}")
                incident_choisi, chunks_choisis = _reclasser_parmi_plusieurs_candidats(
                    message_text, sources_elargies
                )
                print(f"[DEBUG] Incident choisi par le LLM : {incident_choisi}")

                if incident_choisi is None:
                    hors_perimetre = True
                    sources = quick_sources
                else:
                    hors_perimetre = False
                    sources = chunks_choisis
                    prompt = build_prompt(message_text, sources)

            elif is_first_message:
                hors_perimetre = False
                sources = quick_sources
                prompt = build_prompt(message_text, sources)

            else:
                last_assistant_msg = next((m for m in reversed(history_qs) if m.role == "assistant"), None)
                previous_incident_ids = _incident_ids_in(last_assistant_msg.sources) if last_assistant_msg else set()
                new_incident_ids = _incident_ids_in(quick_sources)

                sujet_a_change = (
                    not (new_incident_ids & previous_incident_ids)
                    and best_similarity >= SEUIL_NOUVEAU_SUJET
                )

                hors_perimetre = False
                if sujet_a_change:
                    sources = quick_sources
                    prompt = build_prompt(message_text, sources)
                else:
                    sources = last_assistant_msg.sources if last_assistant_msg else quick_sources
                    a_declenche_recherche = False
                    conv_history = [{"role": m.role, "content": m.content} for m in history_qs]
                    prompt = build_followup_prompt(conv_history, message_text, sources)

        if hors_perimetre:
            # Réponse déterministe, sans appel LLM : garantie sans hallucination
            # possible puisqu'aucun contexte non pertinent n'est injecté au modèle.
            result = {"diagnostic": MESSAGE_HORS_PERIMETRE, "modele": "N/A (hors périmètre)", "temps_traitement": 0.0}
        else:
            result = generate_diagnostic(prompt)

    except SearchEngineError as exc:
        return Response({"erreur": f"Erreur de recherche : {exc}"}, status=http_status.HTTP_502_BAD_GATEWAY)
    except GenerationError as exc:
        return Response({"erreur": f"Erreur de génération : {exc}"}, status=http_status.HTTP_502_BAD_GATEWAY)

    Message.objects.create(conversation=conversation, role="user", content=message_text)

    assistant_msg = Message(
        conversation=conversation,
        role="assistant",
        content=result["diagnostic"],
        modele_ia=result["modele"],
        temps_traitement=result["temps_traitement"],
        a_declenche_recherche=a_declenche_recherche,
    )
    assistant_msg.sources = sources
    assistant_msg.save()

    conversation.save()  # met à jour updated_at

    return Response({
        "conversation_id": conversation.id,
        "message": MessageSerializer(assistant_msg).data,
    })


@api_view(["GET"])
def conversations_list(request):
    # Chaque utilisateur ne voit que ses propres conversations, admin inclus.
    conversations = Conversation.objects.filter(owner=request.user)
    return Response(ConversationListSerializer(conversations, many=True).data)


@api_view(["GET"])
def conversation_detail(request, pk):
    conversation = get_object_or_404(Conversation, pk=pk, owner=request.user)
    return Response(ConversationSerializer(conversation).data)


@api_view(["GET", "POST"])
def incidents_list_create(request):
    if request.method == "GET":
        # La liste des incidents à examiner/valider est réservée aux admins.
        if not request.user.is_staff:
            return Response(
                {"erreur": "Réservé aux administrateurs."},
                status=http_status.HTTP_403_FORBIDDEN,
            )
        status_filter = request.query_params.get("status", "en_attente")
        qs = IncidentSubmission.objects.all()
        if status_filter != "all":
            qs = qs.filter(status=status_filter)
        return Response(IncidentSubmissionSerializer(qs, many=True).data)

    # La soumission d'un incident reste ouverte à tout ingénieur authentifié.
    serializer = IncidentSubmissionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(status="en_attente", submitted_by=request.user.username)
    return Response(serializer.data, status=http_status.HTTP_201_CREATED)


@api_view(["GET"])
def mes_incidents(request):
    """
    Liste des incidents soumis par l'utilisateur actuellement connecté
    (quel que soit son rôle), avec leur statut (en attente / validé / rejeté).
    Contrairement à incidents_list_create (GET), pas réservé aux admins --
    chaque ingénieur ne voit que SES PROPRES soumissions.
    """
    qs = IncidentSubmission.objects.filter(submitted_by=request.user.username)
    status_filter = request.query_params.get("status", "all")
    if status_filter != "all":
        qs = qs.filter(status=status_filter)
    return Response(IncidentSubmissionSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsAdminUser])
def incident_valider(request, pk):
    incident = get_object_or_404(IncidentSubmission, pk=pk)
    if incident.status == "valide":
        return Response({"erreur": "Cet incident est déjà validé."}, status=http_status.HTTP_400_BAD_REQUEST)

    try:
        result = index_new_incident(incident.to_incident_dict())
    except ReinforcementError as exc:
        return Response({"erreur": str(exc)}, status=http_status.HTTP_502_BAD_GATEWAY)

    from django.utils import timezone
    incident.status = "valide"
    incident.validated_at = timezone.now()
    incident.validated_by = request.user.username
    incident.save()

    return Response({
        "incident_id": incident.incident_id,
        "nb_chunks_ajoutes": result["nb_chunks_ajoutes"],
        "message": f"Incident {incident.incident_id} indexé avec succès dans la base de connaissances.",
    })


@api_view(["POST"])
@permission_classes([IsAdminUser])
def incident_rejeter(request, pk):
    incident = get_object_or_404(IncidentSubmission, pk=pk)
    incident.status = "rejete"
    incident.rejection_reason = request.data.get("reason", "")
    incident.save()
    return Response({"incident_id": incident.incident_id, "status": "rejete"})