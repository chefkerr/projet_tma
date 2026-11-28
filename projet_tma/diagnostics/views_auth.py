# -*- coding: utf-8 -*-
"""
Authentification API par token.

Deux rôles distingués via le champ standard Django `is_staff` :
  - is_staff = True  -> Administrateur (peut valider/rejeter les incidents soumis)
  - is_staff = False -> Ingénieur TMA (chat, soumission d'incidents)

Pas de nouveau modèle : on réutilise le système d'utilisateurs Django natif,
créé via `python manage.py createsuperuser` (admin) ou `python manage.py
shell` / l'admin Django (ingénieurs).
"""
from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status as http_status


def _user_payload(user, token_key=None):
    payload = {
        "username": user.username,
        "is_staff": user.is_staff,
        "role": "admin" if user.is_staff else "ingenieur",
    }
    if token_key:
        payload["token"] = token_key
    return payload


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    """Body attendu : {"username": str, "password": str}"""
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""

    if not username or not password:
        return Response(
            {"erreur": "Identifiant et mot de passe requis."},
            status=http_status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {"erreur": "Identifiant ou mot de passe incorrect."},
            status=http_status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response(_user_payload(user, token.key))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    """Invalide le token courant (déconnexion effective côté serveur)."""
    try:
        request.user.auth_token.delete()
    except (AttributeError, Token.DoesNotExist):
        pass
    return Response({"message": "Déconnecté."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    """Retourne les informations de l'utilisateur actuellement connecté."""
    return Response(_user_payload(request.user))
