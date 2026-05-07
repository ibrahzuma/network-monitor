"""
Seed one sensor of each of the 50 sensor types, pointed at appropriate real-world targets,
with explicit port values so the UI shows what's being checked.
Idempotent.
Usage: python manage.py seed_types
"""
from django.core.management.base import BaseCommand
from devices.models import Device, DeviceGroup
from monitoring.models import Sensor


# (device_name, address, sensor_type, label_suffix, port_or_None, frequency_seconds)
DEMO_PROBES = [
    # Reachability
    ('Demo · ICMP Target',    '8.8.8.8',                       'ping',                'Ping',                  None, 60),
    ('Demo · TCP 443',        'google.com',                    'tcp_port',            'TCP 443',               443,  120),
    # DNS
    ('Demo · DNS A',          'github.com',                    'dns_a',               'A',                     None, 120),
    ('Demo · DNS AAAA',       'cloudflare.com',                'dns_aaaa',            'AAAA',                  None, 120),
    ('Demo · MX Domain',      'gmail.com',                     'mx_record',           'MX',                    None, 300),
    # HTTP family
    ('Demo · HTTP Status',    'example.com',                   'http',                'HTTP',                  None, 120),
    ('Demo · HTTP Keyword',   'wikipedia.org',                 'http_keyword',        'Keyword',               None, 180),
    ('Demo · HTTP Header',    'github.com',                    'http_header',         'Header',                None, 180),
    ('Demo · HTTP Redirect',  'google.com',                    'http_redirect',       'Redirect',              None, 180),
    ('Demo · HTTP POST',      'postman-echo.com/post',         'http_post',           'POST',                  None, 180),
    ('Demo · HTTP Body Size', 'example.com',                   'http_size',           'Body Size',             None, 180),
    ('Demo · HTTP RTT',       'google.com',                    'http_response_time',  'RTT',                   None, 120),
    ('Demo · HTTP 200',       'example.com',                   'http_status_200',     '200 Strict',            None, 120),
    ('Demo · GraphQL',        'countries.trevorblades.com',    'graphql_intro',       'GraphQL',               None, 300),
    ('Demo · WebSocket',      'cloudflare.com',                'websocket',           'WebSocket',             None, 300),
    # SSL/TLS
    ('Demo · HTTPS Cert',     'google.com',                    'https_cert',          'Cert',                  443,  300),
    ('Demo · Cert Expiry',    'github.com',                    'https_cert_expiry',   'Expiry',                443,  600),
    ('Demo · TLS Handshake',  'cloudflare.com',                'ssl_handshake',       'Handshake',             443,  300),
    ('Demo · TLS Protocol',   'mozilla.org',                   'ssl_protocol',        'Protocol',              443,  300),
    # Email
    ('Demo · SMTP Banner',    'gmail-smtp-in.l.google.com',    'smtp_banner',         'Banner',                25,   300),
    ('Demo · SMTP Port',      'gmail-smtp-in.l.google.com',    'smtp_port',           'Port',                  25,   300),
    ('Demo · IMAP Port',      'imap.gmail.com',                'imap_port',           'Port',                  993,  300),
    ('Demo · POP3 Port',      'pop.gmail.com',                 'pop3_port',           'Port',                  995,  300),
    # Remote access
    ('Demo · SSH Banner',     'github.com',                    'ssh_banner',          'Banner',                22,   300),
    ('Demo · SSH Port',       'github.com',                    'ssh_port',            'Port',                  22,   300),
    ('Demo · Telnet Port',    'telehack.com',                  'telnet_port',         'Port',                  23,   300),
    ('Demo · RDP Port',       '127.0.0.1',                     'rdp_port',            'Port',                  3389, 600),  # mock
    ('Demo · VNC Port',       '127.0.0.1',                     'vnc_port',            'Port',                  5900, 600),  # mock
    # File transfer
    ('Demo · FTP Banner',     'ftp.gnu.org',                   'ftp_banner',          'Banner',                21,   300),
    ('Demo · FTP Port',       'ftp.gnu.org',                   'ftp_port',            'Port',                  21,   300),
    # Database
    ('Demo · Postgres Local', '127.0.0.1',                     'postgres_port',       'Port',                  5432, 180),  # actual PG
    ('Demo · MySQL Mock',     '127.0.0.1',                     'mysql_port',          'Port',                  3306, 300),  # mock
    ('Demo · Mongo Mock',     '127.0.0.1',                     'mongo_port',          'Port',                  27017,300),  # mock
    ('Demo · Redis Mock',     '127.0.0.1',                     'redis_ping',          'PING',                  6379, 180),  # mock
    ('Demo · Memcached Mock', '127.0.0.1',                     'memcached_stats',     'STATS',                 11211,300),  # mock
    # Other protocols
    ('Demo · LDAP Test',      'ldap.forumsys.com',             'ldap_port',           'Port',                  389,  600),
    ('Demo · MQTT Mock',      '127.0.0.1',                     'mqtt_port',           'Port',                  1883, 600),  # mock
    ('Demo · NTP Pool',       'pool.ntp.org',                  'ntp_query',           'Query',                 123,  300),
    # Simulated system metrics
    ('Demo · CPU',            '127.0.0.1',                     'cpu',                 'Sim',                   None, 60),
    ('Demo · Memory',         '127.0.0.1',                     'memory',              'Sim',                   None, 60),
    ('Demo · Disk',           '127.0.0.1',                     'disk',                'Sim',                   None, 120),
    ('Demo · Load Avg',       '127.0.0.1',                     'load',                'Sim',                   None, 60),
    ('Demo · Uptime',         '127.0.0.1',                     'uptime',              'Sim',                   None, 300),
    ('Demo · Processes',      '127.0.0.1',                     'processes',           'Sim',                   None, 120),
    ('Demo · Network I/O',    '127.0.0.1',                     'network_io',          'Sim',                   None, 60),
    # Simulated environment
    ('Demo · Temperature',    'sensor-01.local',               'temperature',         'Sim',                   None, 120),
    ('Demo · Humidity',       'sensor-01.local',               'humidity',            'Sim',                   None, 120),
    ('Demo · Battery',        'sensor-02.local',               'battery',             'Sim',                   None, 120),
    ('Demo · Queue Depth',    'queue-broker.local',            'queue_depth',         'Sim',                   None, 60),
    ('Demo · Error Rate',     'app-prod.local',                'error_rate',          'Sim',                   None, 60),
]


class Command(BaseCommand):
    help = 'Seed one sensor of each of the 50 sensor types with explicit ports.'

    def handle(self, *args, **kwargs):
        group, gcreated = DeviceGroup.objects.update_or_create(
            name='Type Showcase',
            defaults={'description': 'One sensor of each of the 50 sensor types.'},
        )
        if gcreated:
            self.stdout.write(self.style.SUCCESS(f'  + Group: {group.name}'))

        # Remove orphan demo devices from previous seeds (different names than current plan)
        wanted_names = {p[0] for p in DEMO_PROBES}
        orphans = Device.objects.filter(group=group).exclude(name__in=wanted_names)
        orphan_count = orphans.count()
        if orphan_count:
            orphans.delete()
            self.stdout.write(self.style.WARNING(f'  - Removed {orphan_count} orphan demo device(s) from prior seed runs.'))

        devices_created = sensors_created = sensors_updated = 0
        for dev_name, address, stype, suffix, port, freq in DEMO_PROBES:
            device, dcreated = Device.objects.update_or_create(
                name=dev_name,
                defaults={'address': address, 'device_type': 'server', 'group': group},
            )
            if dcreated:
                devices_created += 1

            sensor_name = f'{dev_name} · {suffix}'
            _, screated = Sensor.objects.update_or_create(
                device=device, sensor_type=stype,
                defaults={'name': sensor_name, 'frequency': freq, 'port': port, 'is_active': True},
            )
            if screated:
                sensors_created += 1
            else:
                sensors_updated += 1

        total_in_db = Sensor.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f'\nSeeded {len(DEMO_PROBES)} sensor type(s). Devices: +{devices_created}. Sensors: +{sensors_created} (updated {sensors_updated}).'
        ))
        self.stdout.write(self.style.SUCCESS(f'Total sensors in DB: {total_in_db}.'))
