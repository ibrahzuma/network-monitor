"""ASGI config: HTTP via Django + WebSocket via Channels."""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'netmonitor_pro.settings')
django.setup()

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

from monitoring.routing import websocket_urlpatterns

application = ProtocolTypeRouter({
    'http':      get_asgi_application(),
    'websocket': AuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
})
