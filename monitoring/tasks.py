from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings

from .models import Sensor, SensorResult, SensorType, MaintenanceWindow
from .utils import SENSOR_CHECKS, set_check_context, clear_check_context
from alerts.models import AlertLog, NotificationSetting


def _active_window_for(sensor, now):
    """Return the active MaintenanceWindow covering this sensor, or None."""
    qs = MaintenanceWindow.objects.filter(starts_at__lte=now, ends_at__gte=now)
    for w in qs:
        if w.covers(sensor):
            return w
    return None


def _apply_custom_thresholds(sensor, status, response_time, message):
    """If the sensor has custom numeric thresholds set, override the check's classification."""
    if not sensor.use_custom_thresholds:
        return status, message
    if response_time is None:
        return status, message
    direction = sensor.threshold_direction or 'gt'
    down = sensor.down_threshold
    warn = sensor.warning_threshold
    new = status
    if direction == 'gt':
        if down is not None and response_time >= down:
            new = 'down'
        elif warn is not None and response_time >= warn:
            new = 'warning'
        elif (down is not None or warn is not None):
            new = 'up'
    else:  # lt
        if down is not None and response_time <= down:
            new = 'down'
        elif warn is not None and response_time <= warn:
            new = 'warning'
        elif (down is not None or warn is not None):
            new = 'up'
    if new != status:
        message = (message or '') + f' · custom threshold → {new.upper()}'
    return new, message


def _parent_is_down(sensor):
    """If the sensor's device depends on a parent device, return True iff the parent is down."""
    parent = sensor.device.depends_on
    if not parent:
        return False
    # Worst-of-its-sensors
    worst = {s.status for s in parent.sensors.all()}
    return 'down' in worst


def _fanout_alert(sensor, message):
    """Send the alert to every active notification channel."""
    import requests as _rq

    channels = NotificationSetting.objects.filter(is_active=True)
    payload_json = {
        'event': 'sensor_down',
        'sensor': sensor.name,
        'sensor_id': sensor.id,
        'device': sensor.device.name,
        'device_id': sensor.device_id,
        'address': sensor.device.address,
        'status': 'down',
        'message': message,
        'timestamp': timezone.now().isoformat(),
    }
    slack_text = f'🚨 *ALERT* — `{sensor.device.name}` / `{sensor.name}` is *DOWN*\n> {message}'

    for ch in channels:
        try:
            if ch.channel_type == 'email' and ch.email:
                send_mail(
                    f'ALERT: {sensor.name} is DOWN',
                    f'{sensor.name} on {sensor.device.name} ({sensor.device.address}) is DOWN.\n\n{message}',
                    settings.EMAIL_HOST_USER or 'noreply@netmonitor.local',
                    [ch.email], fail_silently=True,
                )
            elif ch.channel_type == 'slack' and ch.webhook_url:
                _rq.post(ch.webhook_url, json={'text': slack_text}, timeout=5)
            elif ch.channel_type == 'webhook' and ch.webhook_url:
                _rq.post(ch.webhook_url, json=payload_json, timeout=5)
        except Exception:
            pass


def run_sensor_check(sensor_id):
    try:
        sensor = Sensor.objects.get(id=sensor_id)
    except Sensor.DoesNotExist:
        return

    if not sensor.is_active:
        return

    now = timezone.now()
    if sensor.paused_until and sensor.paused_until > now:
        return

    # Maintenance window — may suppress checks entirely
    window = _active_window_for(sensor, now)
    if window and window.suppress_checks:
        if sensor.status != 'unknown':
            sensor.status = 'unknown'
            sensor.last_checked = now
            sensor.save(update_fields=['status', 'last_checked'])
        return

    type_obj = SensorType.objects.filter(code=sensor.sensor_type).first()
    handler_code = (type_obj.check_handler if type_obj and type_obj.check_handler else sensor.sensor_type)
    effective_port = sensor.port or (type_obj.default_port if type_obj else None)

    check_fn = SENSOR_CHECKS.get(handler_code)
    channels = None
    if check_fn is None:
        status, response_time, message = 'unknown', None, f'No check defined for handler: {handler_code}'
    else:
        set_check_context(sensor)
        try:
            result = check_fn(sensor.device.address, port=effective_port)
            if len(result) == 4:
                status, response_time, message, channels = result
            else:
                status, response_time, message = result
        except Exception as e:
            status, response_time, message = 'down', None, f'Check raised: {e}'
        finally:
            clear_check_context()

    # Persist secondary channels
    if channels:
        from .models import SensorChannel
        for cname, cinfo in channels.items():
            try:
                SensorChannel.objects.update_or_create(
                    sensor=sensor, name=cname[:64],
                    defaults={
                        'last_value': cinfo.get('value') if isinstance(cinfo.get('value'), (int, float)) else None,
                        'last_text': str(cinfo.get('text', ''))[:120],
                        'unit': str(cinfo.get('unit', ''))[:20],
                    },
                )
            except Exception:
                pass

    # Apply user-defined thresholds
    status, message = _apply_custom_thresholds(sensor, status, response_time, message)

    SensorResult.objects.create(
        sensor=sensor, status=status, response_time=response_time, message=message,
    )

    old_status = sensor.status
    sensor.status = status
    sensor.last_checked = now
    sensor.last_response_time = response_time
    sensor.save()

    # Alert handling
    if status == 'down' and old_status != 'down':
        # Suppress when in maintenance window (but not suppressing checks)
        if window:
            return
        # Suppress when parent device is down (dependency rule)
        if _parent_is_down(sensor):
            return
        AlertLog.objects.create(
            sensor=sensor,
            message=f'Sensor {sensor.name} on {sensor.device.name} is DOWN. {message}',
        )
        _fanout_alert(sensor, message)
    elif status == 'up' and old_status == 'down':
        AlertLog.objects.filter(sensor=sensor, is_resolved=False).update(
            is_resolved=True, resolved_at=now,
        )


def scheduler_task():
    """Called periodically by django-q2; queues a check for any due sensor."""
    from django_q.tasks import async_task
    now = timezone.now()
    for sensor in Sensor.objects.filter(is_active=True):
        if sensor.paused_until and sensor.paused_until > now:
            continue
        if not sensor.last_checked or (now - sensor.last_checked).total_seconds() >= sensor.frequency:
            async_task('monitoring.tasks.run_sensor_check', sensor.id)


def discovery_scan(ip_range_text, method='icmp', max_targets=256):
    import ipaddress
    import socket
    import time as _time

    from .models import DiscoveryEvent, AutomationSetting
    from .utils import check_ping

    setting = AutomationSetting.current()
    pps = max(setting.discovery_throttle_pps, 1)
    delay = 1.0 / pps

    targets = []
    for line in (ip_range_text or '').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            if '/' in line:
                net = ipaddress.ip_network(line, strict=False)
                for ip in net.hosts():
                    targets.append(str(ip))
                    if len(targets) >= max_targets: break
            elif '-' in line:
                lo, hi = [s.strip() for s in line.split('-', 1)]
                lo_ip, hi_ip = ipaddress.ip_address(lo), ipaddress.ip_address(hi)
                cur = lo_ip
                while cur <= hi_ip and len(targets) < max_targets:
                    targets.append(str(cur))
                    cur = ipaddress.ip_address(int(cur) + 1)
            else:
                targets.append(line)
        except (ValueError, TypeError):
            DiscoveryEvent.objects.create(ip='0.0.0.0', identity=line[:200], method=method,
                                          status='unreachable', notes=f'Invalid input: {line[:100]}')
        if len(targets) >= max_targets: break

    for ip in targets:
        status_code, rt, msg = check_ping(ip)
        if status_code == 'up':
            try: hostname = socket.gethostbyaddr(ip)[0]
            except Exception: hostname = ''
            DiscoveryEvent.objects.create(
                ip=ip, identity=hostname or 'unknown-host', method=method,
                status='manual_review', notes=f'Reachable · RT {rt:.1f}ms' if rt else 'Reachable',
            )
        else:
            DiscoveryEvent.objects.create(ip=ip, identity='', method=method,
                                          status='unreachable', notes=(msg or 'No response')[:200])
        _time.sleep(delay)


def queue_discovery_scan(ip_range_text, method='icmp'):
    from django_q.tasks import async_task
    return async_task('monitoring.tasks.discovery_scan', ip_range_text, method)


def send_scheduled_reports():
    """Run every hour (registered via setup_schedule). Sends due ReportSchedules."""
    import csv as _csv
    import io as _io
    from datetime import timedelta as _td
    from django.core.mail import EmailMessage
    from .models import ReportSchedule

    now = timezone.now()
    for sched in ReportSchedule.objects.filter(enabled=True):
        if sched.next_run and sched.next_run > now:
            continue

        # Build CSV digest of last period's results
        cutoff = now - {'daily': _td(days=1), 'weekly': _td(days=7), 'monthly': _td(days=30)}.get(sched.frequency, _td(days=7))
        buf = _io.StringIO()
        w = _csv.writer(buf)
        w.writerow(['Device', 'Sensor', 'Status', 'Last RT (ms)', 'Last Checked'])
        for s in Sensor.objects.select_related('device').order_by('device__name'):
            w.writerow([
                s.device.name, s.name, s.status,
                f'{s.last_response_time:.1f}' if s.last_response_time else '',
                s.last_checked.strftime('%Y-%m-%d %H:%M:%S') if s.last_checked else '',
            ])
        body = (f'NetMonitor — {sched.get_frequency_display()} report\n'
                f'Window: {cutoff:%Y-%m-%d %H:%M} → {now:%Y-%m-%d %H:%M}\n\n'
                f'See attached CSV for the full sensor-status snapshot.')

        try:
            msg = EmailMessage(
                subject=f'[NetMonitor] {sched.name} — {now:%Y-%m-%d}',
                body=body,
                to=[r.strip() for r in sched.recipients.split(',') if r.strip()],
            )
            msg.attach(f'netmonitor_{sched.frequency}_{now:%Y%m%d}.csv', buf.getvalue(), 'text/csv')
            msg.send(fail_silently=True)
        except Exception:
            pass

        sched.last_run = now
        sched.schedule_next(now)
        sched.save(update_fields=['last_run', 'next_run'])
