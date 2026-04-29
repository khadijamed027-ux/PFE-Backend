"""
JWT Middleware WebSocket — Auth complète
"""
import logging
from urllib.parse import parse_qs
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth import get_user_model

logger = logging.getLogger(__name__)
Utilisateur = get_user_model()


@database_sync_to_async
def get_user_from_token(token_key: str):
    try:
        from rest_framework_simplejwt.tokens import AccessToken
        from rest_framework_simplejwt.exceptions import (
            TokenError, InvalidToken
        )
        token = AccessToken(token_key)
        user  = Utilisateur.objects.get(id=token['user_id'])
        if not user.is_active and not user.actif:
            logger.warning(f"[WS] Compte inactif: {user.telephone}")
            return AnonymousUser()
        logger.info(f"[WS] ✅ Connecté: {user.nom_complet} ({user.role})")
        return user
    except (TokenError, InvalidToken) as e:
        logger.warning(f"[WS] Token invalide: {e}")
        return AnonymousUser()
    except Utilisateur.DoesNotExist:
        logger.warning("[WS] Utilisateur introuvable")
        return AnonymousUser()
    except Exception as e:
        logger.error(f"[WS] Erreur auth: {e}")
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """
    Middleware JWT pour WebSocket
    Flutter envoie: ws://server/ws/.../?token=eyJ...
    """
    async def __call__(self, scope, receive, send):
        # Chercher token dans query string
        query_string = scope.get('query_string', b'').decode('utf-8')
        params       = parse_qs(query_string)
        token_list   = params.get('token', [])

        if token_list:
            scope['user'] = await get_user_from_token(token_list[0])
            logger.debug(f"[WS] User: {scope['user']}")
        else:
            scope['user'] = AnonymousUser()
            logger.warning("[WS] ❌ Pas de token dans la requête")

        return await super().__call__(scope, receive, send)