# -*- coding: utf-8 -*-
from rest_framework import serializers

from .models import Conversation, Message, IncidentSubmission


class MessageSerializer(serializers.ModelSerializer):
    sources = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id", "role", "content", "created_at",
            "sources", "modele_ia", "temps_traitement", "a_declenche_recherche",
        ]

    def get_sources(self, obj):
        return obj.sources


class ConversationSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    nb_messages = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "titre", "created_at", "updated_at", "messages", "nb_messages"]

    def get_nb_messages(self, obj):
        return obj.messages.count()


class ConversationListSerializer(serializers.ModelSerializer):
    """Version allégée pour la liste des conversations (sans tous les messages)."""
    dernier_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "titre", "created_at", "updated_at", "dernier_message"]

    def get_dernier_message(self, obj):
        last = obj.messages.order_by("-created_at").first()
        if not last:
            return None
        return last.content[:120]


class IncidentSubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentSubmission
        fields = "__all__"
        read_only_fields = [
            "incident_id", "status", "submitted_at",
            "validated_at", "validated_by", "rejection_reason",
        ]
