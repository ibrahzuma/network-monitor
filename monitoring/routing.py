from django.urls import re_path
from .consumers import SensorEventsConsumer

websocket_urlpatterns = [
    re_path(r'^ws/sensors/$', SensorEventsConsumer.as_asgi()),
]
