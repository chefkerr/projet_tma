from django.contrib import admin
from django.urls import path
from diagnostics import views_api, views_auth, views_admin_stats

urlpatterns = [
    path("admin/", admin.site.urls),

    # Authentification
    path("api/auth/login/", views_auth.login, name="api_login"),
    path("api/auth/logout/", views_auth.logout, name="api_logout"),
    path("api/auth/me/", views_auth.me, name="api_me"),

    # Chatbot
    path("api/chat/", views_api.chat, name="api_chat"),
    path("api/conversations/", views_api.conversations_list, name="api_conversations_list"),
    path("api/conversations/<int:pk>/", views_api.conversation_detail, name="api_conversation_detail"),

    # Formulaire de renforcement du RAG
    path("api/incidents/", views_api.incidents_list_create, name="api_incidents"),
    path("api/incidents/mes-soumissions/", views_api.mes_incidents, name="api_mes_incidents"),
    path("api/incidents/<int:pk>/valider/", views_api.incident_valider, name="api_incident_valider"),
    path("api/incidents/<int:pk>/rejeter/", views_api.incident_rejeter, name="api_incident_rejeter"),

    # Tableau de bord admin
    path("api/admin/stats/", views_admin_stats.admin_stats, name="api_admin_stats"),
]
