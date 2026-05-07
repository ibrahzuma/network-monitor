from monitoring.models import Sensor


def system_health(request):
    """Compute the % of sensors not in 'down' status for the navbar badge,
    and expose the SystemSetting for the footer / settings UI."""
    ctx = {}
    if request.user.is_authenticated:
        total = Sensor.objects.count()
        if total == 0:
            ctx['system_health_pct'] = 100.0
        else:
            down = Sensor.objects.filter(status='down').count()
            ctx['system_health_pct'] = round((1 - down / total) * 100, 1)

    try:
        from .models import SystemSetting
        s = SystemSetting.current()
        ctx['system_setting'] = s
        ctx['ntp_host'] = s.effective_ntp_server
    except Exception:
        pass

    return ctx
