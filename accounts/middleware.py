"""Activate the configured timezone on every request so all rendered times use it."""
import zoneinfo
from django.utils import timezone


class TimezoneMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Lazy import — model isn't available at module-load time during migrations
        try:
            from .models import SystemSetting
            tz_name = SystemSetting.current().timezone or 'UTC'
            timezone.activate(zoneinfo.ZoneInfo(tz_name))
        except Exception:
            timezone.deactivate()
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()
