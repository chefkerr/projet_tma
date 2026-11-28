# -*- coding: utf-8 -*-
"""
Tableau de bord admin (BF8 étendu) : statistiques d'usage du système.

Indicateurs fournis :
  - Nombre de chunks indexés dans ChromaDB
  - Temps de réponse (moyenne globale + historique par jour)
  - Taux de "succès" des diagnostics -- défini ici comme le pourcentage de
    messages assistant pour lesquels un incident pertinent a été trouvé
    (par opposition à une réponse "hors périmètre"). C'est un indicateur
    de COUVERTURE, pas de qualité perçue par l'ingénieur -- en l'absence
    d'un bouton "utile / pas utile" (non encore implémenté), c'est le
    meilleur proxy disponible, et il est présenté comme tel dans l'API.
  - Nombre d'ingénieurs distincts ayant utilisé le chatbot
  - Comparaison des modèles LLM utilisés (volume, temps moyen, taux de succès)
"""
from django.db.models import Avg, Count
from django.db.models.functions import TruncDate
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from .models import Message, Conversation

MARQUEUR_HORS_PERIMETRE = "hors périmètre"


def _nom_modele_normalise(modele_ia: str) -> str:
    """Normalise le nom du modèle affiché (enlève les suffixes type '(TEST)')."""
    if not modele_ia:
        return "inconnu"
    return modele_ia.split(" (")[0].strip()


def _get_nb_chunks():
    """Interroge ChromaDB pour compter les chunks indexés (via rag_pipeline)."""
    try:
        import chromadb
        from search_engine import CHROMA_DIR, COLLECTION_NAME

        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        collection = client.get_collection(COLLECTION_NAME)
        return collection.count()
    except Exception:
        return None


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_stats(request):
    messages_assistant = Message.objects.filter(role="assistant")
    total = messages_assistant.count()
    hors_perimetre_count = messages_assistant.filter(
        modele_ia__icontains=MARQUEUR_HORS_PERIMETRE
    ).count()
    repondu_count = total - hors_perimetre_count
    taux_succes_global = round((repondu_count / total) * 100, 1) if total else None

    temps_agg = messages_assistant.exclude(temps_traitement__isnull=True).aggregate(
        moyenne=Avg("temps_traitement")
    )
    temps_reponse_moyen = round(temps_agg["moyenne"], 2) if temps_agg["moyenne"] is not None else None

    # --- Comparaison par modèle ---
    par_modele = {}
    for m in messages_assistant.only("modele_ia", "temps_traitement"):
        nom = _nom_modele_normalise(m.modele_ia)
        entry = par_modele.setdefault(nom, {
            "nb_messages": 0, "temps_total": 0.0, "nb_temps": 0, "nb_hors_perimetre": 0,
        })
        entry["nb_messages"] += 1
        if m.temps_traitement is not None:
            entry["temps_total"] += m.temps_traitement
            entry["nb_temps"] += 1
        if MARQUEUR_HORS_PERIMETRE in (m.modele_ia or "").lower():
            entry["nb_hors_perimetre"] += 1

    comparaison_modeles = []
    for nom, e in par_modele.items():
        if e["nb_messages"] == e["nb_hors_perimetre"]:
            # Toutes les occurrences de cette "entrée" sont des réponses
            # hors périmètre (aucun LLM appelé) -- pas un vrai modèle à comparer.
            continue
        temps_moyen = round(e["temps_total"] / e["nb_temps"], 2) if e["nb_temps"] else None
        taux = (
            round((e["nb_messages"] - e["nb_hors_perimetre"]) / e["nb_messages"] * 100, 1)
            if e["nb_messages"] else None
        )
        comparaison_modeles.append({
            "modele": nom,
            "nb_messages": e["nb_messages"],
            "temps_moyen_secondes": temps_moyen,
            "taux_succes": taux,
        })
    comparaison_modeles.sort(key=lambda x: -x["nb_messages"])

    # --- Historique des temps de réponse (par jour) ---
    serie = (
        messages_assistant.exclude(temps_traitement__isnull=True)
        .annotate(jour=TruncDate("created_at"))
        .values("jour")
        .annotate(temps_moyen=Avg("temps_traitement"), nb_messages=Count("id"))
        .order_by("jour")
    )
    serie_temporelle = [
        {
            "date": s["jour"].isoformat(),
            "temps_moyen_secondes": round(s["temps_moyen"], 2),
            "nb_messages": s["nb_messages"],
        }
        for s in serie
    ]

    # --- Ingénieurs actifs (au moins une conversation démarrée) ---
    ingenieurs = (
        Conversation.objects.exclude(owner__isnull=True)
        .values("owner__username")
        .annotate(nb_conversations=Count("id"))
        .order_by("-nb_conversations")
    )
    ingenieurs_liste = [
        {"username": i["owner__username"], "nb_conversations": i["nb_conversations"]}
        for i in ingenieurs
    ]

    return Response({
        "nb_chunks_indexes": _get_nb_chunks(),
        "monitoring": {
            "nb_messages_total": total,
            "nb_repondu": repondu_count,
            "nb_hors_perimetre": hors_perimetre_count,
            "taux_succes_global": taux_succes_global,
            "taux_succes_note": (
                "Pourcentage de messages pour lesquels un incident pertinent a été "
                "trouvé (par opposition à une réponse hors périmètre). Mesure la "
                "couverture de la base, pas la qualité perçue par l'ingénieur -- "
                "un retour utilisateur explicite serait nécessaire pour cela."
            ),
            "temps_reponse_moyen_secondes": temps_reponse_moyen,
            "serie_temporelle": serie_temporelle,
        },
        "ingenieurs_actifs": {
            "nombre": len(ingenieurs_liste),
            "details": ingenieurs_liste,
        },
        "comparaison_modeles": comparaison_modeles,
    })
