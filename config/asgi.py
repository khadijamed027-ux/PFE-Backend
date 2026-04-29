"""
config/asgi.py — ASGI Production
"""
import os
import django
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from apps.recitation.routing import websocket_urlpatterns
from apps.users.ws_middleware import JWTAuthMiddleware

application = ProtocolTypeRouter({
    'http':      django_asgi_app,
    'websocket': JWTAuthMiddleware(
        URLRouter(websocket_urlpatterns)
    ),
})