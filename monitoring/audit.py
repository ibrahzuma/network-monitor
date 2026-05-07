"""Audit log: thread-local current user + post-save/delete signal hooks."""
import threading

_thread_local = threading.local()


class AuditUserMiddleware:
    """Stash the request user on a thread-local so signal handlers can record it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_local.user = getattr(request, 'user', None)
        try:
            return self.get_response(request)
        finally:
            _thread_local.user = None


def current_user():
    u = getattr(_thread_local, 'user', None)
    if u is not None and getattr(u, 'is_authenticated', False):
        return u
    return None


def install_signal_hooks():
    """Wire post_save / post_delete handlers for the models we want audited."""
    from django.db.models.signals import post_save, post_delete

    def _record(action, instance, type_label):
        from .models import AuditEvent
        user = current_user()
        # Only record changes made by a real signed-in user. Background-process
        # writes (qcluster sensor checks, etc.) have no request user and would
        # flood the log otherwise.
        if user is None:
            return
        try:
            AuditEvent.objects.create(
                user=user,
                action=action,
                object_type=type_label,
                object_pk=str(instance.pk) if instance.pk is not None else '',
                object_repr=str(instance)[:200],
            )
        except Exception:
            pass

    def _on_save(type_label):
        def _h(sender, instance, created, **kw):
            _record('create' if created else 'update', instance, type_label)
        return _h

    def _on_delete(type_label):
        def _h(sender, instance, **kw):
            _record('delete', instance, type_label)
        return _h

    # Avoid circular import — resolve models lazily
    from .models import Sensor, SensorType, MaintenanceWindow, AutoRestartRule
    from devices.models import Device, DeviceGroup
    from alerts.models import AlertLog, NotificationSetting

    targets = [
        (Sensor,              'Sensor'),
        (SensorType,          'SensorType'),
        (MaintenanceWindow,   'MaintenanceWindow'),
        (AutoRestartRule,     'AutoRestartRule'),
        (Device,              'Device'),
        (DeviceGroup,         'DeviceGroup'),
        (NotificationSetting, 'NotificationSetting'),
        # Skip AlertLog / SensorResult — they fire constantly and would flood the log.
    ]
    for model, label in targets:
        post_save.connect(_on_save(label), sender=model, weak=False, dispatch_uid=f'audit_save_{label}')
        post_delete.connect(_on_delete(label), sender=model, weak=False, dispatch_uid=f'audit_delete_{label}')
