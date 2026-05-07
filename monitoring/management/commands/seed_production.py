"""
Seed ~50 production-grade sensors targeting publicly reachable hosts.
Idempotent: re-running adds anything missing without duplicating.
Usage: python manage.py seed_production
"""
from django.core.management.base import BaseCommand
from devices.models import Device, DeviceGroup
from monitoring.models import Sensor


SENSOR_LABEL = {
    'ping': 'ICMP Ping',
    'http': 'HTTP Status',
    'cpu':  'CPU Usage (Simulated)',
}

# (group_name, group_desc, [(device_name, address, device_type, [(sensor_type, frequency_seconds), ...]), ...])
PROBE_PLAN = [
    (
        'Public DNS',
        'Public DNS resolvers · ICMP probes',
        [
            ('Google DNS Primary',      '8.8.8.8',           'server', [('ping', 60)]),
            ('Google DNS Secondary',    '8.8.4.4',           'server', [('ping', 60)]),
            ('Cloudflare DNS Primary',  '1.1.1.1',           'server', [('ping', 60)]),
            ('Cloudflare DNS Secondary','1.0.0.1',           'server', [('ping', 60)]),
            ('Quad9 DNS',               '9.9.9.9',           'server', [('ping', 60)]),
        ],
    ),
    (
        'Web Properties',
        'Public websites · ICMP + HTTP probes',
        [
            ('Google',         'google.com',        'server', [('ping', 60), ('http', 180)]),
            ('GitHub',         'github.com',        'server', [('ping', 60), ('http', 180)]),
            ('Cloudflare',     'cloudflare.com',    'server', [('ping', 60), ('http', 180)]),
            ('Wikipedia',      'wikipedia.org',     'server', [('ping', 60), ('http', 180)]),
            ('Mozilla',        'mozilla.org',       'server', [('ping', 60), ('http', 180)]),
            ('Django Project', 'djangoproject.com', 'server', [('ping', 60), ('http', 180)]),
            ('Python.org',     'python.org',        'server', [('ping', 60), ('http', 180)]),
            ('Example.com',    'example.com',       'server', [('ping', 60), ('http', 180)]),
            ('DuckDuckGo',     'duckduckgo.com',    'server', [('ping', 60), ('http', 180)]),
            ('Fastly',         'fastly.com',        'server', [('ping', 60), ('http', 180)]),
        ],
    ),
    (
        'API Endpoints',
        'Public REST endpoints · ICMP + HTTP probes',
        [
            ('HTTPBin',         'postman-echo.com',             'server', [('ping', 60), ('http', 180)]),
            ('JSONPlaceholder', 'jsonplaceholder.typicode.com', 'server', [('ping', 60), ('http', 180)]),
            ('HTTPStat',        'reqres.in',                    'server', [('ping', 60), ('http', 180)]),
            ('GitHub API',      'api.github.com',               'server', [('ping', 60), ('http', 180)]),
            ('IP Info',         'ipinfo.io',                    'server', [('ping', 60), ('http', 180)]),
            ('ICanHazIP',       'icanhazip.com',                'server', [('ping', 60), ('http', 180)]),
        ],
    ),
    (
        'CDN Endpoints',
        'Edge CDN endpoints · ICMP + HTTP probes',
        [
            ('jsDelivr',   'cdn.jsdelivr.net',     'server', [('ping', 60), ('http', 180)]),
            ('unpkg',      'unpkg.com',            'server', [('ping', 60), ('http', 180)]),
            ('cdnjs',      'cdnjs.cloudflare.com', 'server', [('ping', 60), ('http', 180)]),
            ('jQuery CDN', 'code.jquery.com',      'server', [('ping', 60), ('http', 180)]),
            ('esm.sh',     'esm.sh',               'server', [('ping', 60), ('http', 180)]),
        ],
    ),
    (
        'Local Probes',
        'Simulated CPU usage on local worker nodes',
        [
            ('Local Loopback', '127.0.0.1', 'server', [('cpu', 300)]),
            ('Worker Node 01', 'localhost', 'server', [('cpu', 300)]),
            ('Worker Node 02', 'localhost', 'server', [('cpu', 300)]),
        ],
    ),
]


class Command(BaseCommand):
    help = 'Seed ~50 production-grade sensors targeting reachable public hosts.'

    def handle(self, *args, **kwargs):
        groups_created = 0
        devices_created = 0
        sensors_created = 0
        sensors_planned = 0

        for group_name, group_desc, devices in PROBE_PLAN:
            group, gcreated = DeviceGroup.objects.get_or_create(
                name=group_name,
                defaults={'description': group_desc},
            )
            if gcreated:
                groups_created += 1
                self.stdout.write(self.style.SUCCESS(f'  + Group: {group_name}'))

            for dev_name, address, dev_type, sensor_specs in devices:
                device, dcreated = Device.objects.update_or_create(
                    name=dev_name,
                    defaults={'address': address, 'device_type': dev_type, 'group': group},
                )
                if dcreated:
                    devices_created += 1
                    self.stdout.write(f'    · Device: {dev_name} ({address})')

                for stype, freq in sensor_specs:
                    sensors_planned += 1
                    sname = f'{dev_name} · {SENSOR_LABEL[stype]}'
                    _, screated = Sensor.objects.get_or_create(
                        device=device,
                        sensor_type=stype,
                        defaults={'name': sname, 'frequency': freq, 'is_active': True},
                    )
                    if screated:
                        sensors_created += 1

        total = Sensor.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f'\nAdded {groups_created} group(s), {devices_created} device(s), {sensors_created} sensor(s).'
        ))
        self.stdout.write(self.style.SUCCESS(
            f'Production seed: {sensors_planned} sensors planned. Total in DB: {total}.'
        ))
