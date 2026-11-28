from django.contrib import admin
from .models import Conversation, Message, IncidentSubmission


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["id", "titre", "created_at", "updated_at"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["id", "conversation", "role", "created_at", "a_declenche_recherche"]
    list_filter = ["role", "a_declenche_recherche"]


@admin.register(IncidentSubmission)
class IncidentSubmissionAdmin(admin.ModelAdmin):
    list_display = ["incident_id", "label", "categorie", "criticite", "status", "submitted_at"]
    list_filter = ["status", "categorie", "criticite"]
