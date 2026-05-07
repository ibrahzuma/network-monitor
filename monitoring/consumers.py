"""WebSocket consumer + DB-poller bridge for real-time sensor events.

The qcluster worker writes SensorResult rows in a separate process. The
in-memory channel layer can't span processes, so we run a single asyncio
poller inside the ASGI process: every 2s it scans for SensorResult rows
newer than `last_seen` and broadcasts them to the `sensor_updates` group.
All connected WebSocket clients receive each event with no per-client polling.
"""
import asyncio

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from django.utils import timezone


GROUP = 'sensor_updates'

_poller_task = None
_poller_lock = asyncio.Lock()


def _serialise_results(since):
    """Synchronous DB read; called via database_sync_to_async."""
    from .models import SensorResult, Sensor
    rows = list(
        SensorResult.objects.filter(timestamp__gt=since)
        .select_related('sensor', 'sensor__device')
        .order_by('timestamp')[:200]
    )
    events = [
        {
            'sensor_id':   r.sensor.pk,
            'sensor_name': r.sensor.name,
            'sensor_type': r.sensor.sensor_type,
            'device_id':   r.sensor.device.pk,
            'device_name': r.sensor.device.name,
            'status':      r.status,
            'response_time': r.response_time,
            'message':     (r.message or '')[:200],
            'timestamp':   r.timestamp.isoformat(),
        }
        for r in rows
    ]
    max_ts = rows[-1].timestamp if rows else None

    # Compute per-status counts so the dashboard tile counters can update.
    sensors_by_status = {
        'up':      Sensor.objects.filter(status='up').count(),
        'down':    Sensor.objects.filter(status='down').count(),
        'warning': Sensor.objects.filter(status='warning').count(),
        'unknown': Sensor.objects.filter(status='unknown').count(),
    }

    # Worst-status per device for the device-level counters and the dashboard cells.
    from devices.models import Device
    device_status_pairs = []  # (device_id, worst_status)
    devices_up = devices_down = devices_warning = devices_unknown = 0
    for d in Device.objects.prefetch_related('sensors').only('id'):
        statuses = {s.status for s in d.sensors.all()}
        if 'down' in statuses:
            worst = 'down'; devices_down += 1
        elif 'warning' in statuses:
            worst = 'warning'; devices_warning += 1
        elif statuses == {'up'}:
            worst = 'up'; devices_up += 1
        else:
            worst = 'unknown'; devices_unknown += 1
        device_status_pairs.append({'id': d.id, 'status': worst})

    counts = {
        'sensors_up': sensors_by_status['up'],
        'sensors_down': sensors_by_status['down'],
        'sensors_warning': sensors_by_status['warning'],
        'sensors_unknown': sensors_by_status['unknown'],
        'total_sensors': sum(sensors_by_status.values()),
        'devices_up': devices_up,
        'devices_down': devices_down,
        'devices_warning': devices_warning,
        'devices_unknown': devices_unknown,
        'devices': device_status_pairs,
    }
    return events, max_ts, counts


async def _poller_loop():
    layer = get_channel_layer()
    last_seen = timezone.now()
    while True:
        try:
            events, max_ts, counts = await database_sync_to_async(_serialise_results)(last_seen)
            if events:
                # Send each event individually so consumers can react per-row
                for ev in events:
                    await layer.group_send(GROUP, {'type': 'sensor_event', 'event': ev})
                last_seen = max_ts
                # Also broadcast aggregate counts (debounced naturally to once per batch)
                await layer.group_send(GROUP, {'type': 'aggregate_event', 'counts': counts})
        except Exception as e:
            # Don't let the poller die silently
            print(f'[ws-poller] error: {e}')
        await asyncio.sleep(2)


async def _ensure_poller():
    global _poller_task
    async with _poller_lock:
        if _poller_task is None or _poller_task.done():
            _poller_task = asyncio.create_task(_poller_loop())


@database_sync_to_async
def _get_timezone():
    from accounts.models import SystemSetting
    return SystemSetting.current().timezone


class SensorEventsConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get('user')
        if user is None or user.is_anonymous:
            await self.close(code=4401)  # auth required
            return
        await self.channel_layer.group_add(GROUP, self.channel_name)
        await self.accept()
        await _ensure_poller()
        # Greet with the configured TZ so the client clock can render in sync
        tz = await _get_timezone()
        await self.send_json({
            'type': 'hello',
            'tz': tz,
            'server_time': timezone.now().isoformat(),
        })

    async def disconnect(self, code):
        await self.channel_layer.group_discard(GROUP, self.channel_name)

    # group_send handlers -- the `type` in the message maps to a method by name
    async def sensor_event(self, message):
        await self.send_json({'type': 'sensor', **message['event']})

    async def aggregate_event(self, message):
        await self.send_json({'type': 'aggregate', **message['counts']})
