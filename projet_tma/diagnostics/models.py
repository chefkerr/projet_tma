# -*- coding: utf-8 -*-
"""
Modèles Django : mémoire du chatbot + formulaire de renforcement du RAG.

Note : la base de connaissances (chunks, ChromaDB) et la traçabilité CLI
(historique.sqlite3) restent gérées par rag_pipeline/ tel quel. Ces modèles
Django couvrent uniquement ce qui est propre à l'interface web (BF7) :
la mémoire de conversation et le circuit de validation des nouveaux incidents.
"""
import json

from django.conf import settings
from django.db import models


class Conversation(models.Model):
    """Un fil de discussion entre un ingénieur et l'assistant."""
    titre = models.CharField(max_length=255, blank=True, default="Nouvelle conversation")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="conversations",
        on_delete=models.CASCADE, null=True, blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.titre or f"Conversation #{self.pk}"


class Message(models.Model):
    """Un message dans une conversation (ingénieur ou assistant)."""
    ROLE_CHOICES = [("user", "Ingénieur"), ("assistant", "Assistant")]

    conversation = models.ForeignKey(Conversation, related_name="messages", on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    # Métadonnées propres aux messages de l'assistant (diagnostic généré)
    sources_json = models.TextField(blank=True, default="[]")  # liste de chunks utilisés
    modele_ia = models.CharField(max_length=100, blank=True, default="")
    temps_traitement = models.FloatField(null=True, blank=True)
    # True si ce message a déclenché une nouvelle recherche RAG (vs. suivi conversationnel)
    a_declenche_recherche = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]

    @property
    def sources(self):
        try:
            return json.loads(self.sources_json)
        except (json.JSONDecodeError, TypeError):
            return []

    @sources.setter
    def sources(self, value):
        self.sources_json = json.dumps(value, ensure_ascii=False)

    def __str__(self):
        return f"[{self.role}] {self.content[:50]}"


class IncidentSubmission(models.Model):
    """
    Formulaire de renforcement du RAG (BF6) : un nouveau cas soumis par un
    ingénieur, en attente de validation par un administrateur avant
    indexation définitive dans ChromaDB.
    """
    STATUS_CHOICES = [
        ("en_attente", "En attente de validation"),
        ("valide", "Validé et indexé"),
        ("rejete", "Rejeté"),
    ]

    incident_id = models.CharField(max_length=20, unique=True, blank=True)
    label = models.CharField(max_length=255)
    categorie = models.CharField(max_length=100)
    sous_categorie = models.CharField(max_length=100, blank=True, default="")
    type_incident = models.CharField(max_length=50, default="Incident")
    criticite = models.CharField(max_length=20, default="Moyenne")
    impact = models.CharField(max_length=20, blank=True, default="")
    urgence = models.CharField(max_length=20, blank=True, default="")
    environnement = models.CharField(max_length=100, blank=True, default="Production")

    symptomes = models.TextField(help_text="Un symptôme par ligne")
    description = models.TextField()
    diagnostic = models.TextField(help_text="Étapes de diagnostic technique, une par ligne")
    cause_racine = models.TextField()
    etapes_resolution = models.TextField(help_text="Une étape par ligne")
    verification = models.TextField(help_text="Une vérification par ligne", blank=True, default="")
    actions_preventives = models.TextField(help_text="Une action par ligne", blank=True, default="")
    mots_cles = models.CharField(max_length=500, blank=True, default="", help_text="Séparés par des virgules")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="en_attente")
    submitted_by = models.CharField(max_length=100, blank=True, default="")
    submitted_at = models.DateTimeField(auto_now_add=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    validated_by = models.CharField(max_length=100, blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.incident_id or '(brouillon)'} -- {self.label}"

    def save(self, *args, **kwargs):
        if not self.incident_id:
            # Génère un id du type INC-041, INC-042... en continuant la numérotation
            last = IncidentSubmission.objects.exclude(incident_id="").order_by("-id").first()
            next_num = 41
            if last and last.incident_id.startswith("INC-"):
                try:
                    next_num = int(last.incident_id.split("-")[1]) + 1
                except (ValueError, IndexError):
                    pass
            self.incident_id = f"INC-{next_num:03d}"
        super().save(*args, **kwargs)

    def to_incident_dict(self):
        """Convertit vers le même format que incidents_data_v2.py, pour réutiliser
        la logique de chunking existante (02_chunk.py)."""
        def split_lines(text):
            return [l.strip() for l in text.split("\n") if l.strip()]

        return {
            "incident_id": self.incident_id,
            "label": self.label,
            "categorie": self.categorie,
            "sous_categorie": self.sous_categorie,
            "type": self.type_incident,
            "priorite": {"Critique": "P1", "Élevée": "P2", "Moyenne": "P3", "Faible": "P4"}.get(self.criticite, "P3"),
            "criticite": self.criticite,
            "impact": self.impact,
            "urgence": self.urgence,
            "environnement": self.environnement,
            "source_file": f"formulaire_web_{self.incident_id}",
            "mots_cles": [k.strip() for k in self.mots_cles.split(",") if k.strip()],
            "sections": {
                "Symptômes observés": "\n".join(split_lines(self.symptomes)),
                "Description détaillée": self.description,
                "Diagnostic technique": "\n".join(split_lines(self.diagnostic)),
                "Cause racine": self.cause_racine,
                "Étapes de résolution": "\n".join(split_lines(self.etapes_resolution)),
                "Vérification post-résolution": "\n".join(split_lines(self.verification)),
                "Actions préventives": "\n".join(split_lines(self.actions_preventives)),
            },
        }
