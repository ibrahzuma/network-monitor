from django.db import migrations


# code, label, category, default_port, description
BUILTINS = [
    # Reachability
    ('ping',                'ICMP Ping',                   'reachability',  None,   'OS-level ICMP echo via the `ping` command.'),
    ('tcp_port',            'TCP Port',                    'reachability',  80,     'Generic TCP connect to verify a port is accepting connections.'),
    # DNS
    ('dns_a',               'DNS A Record',                'dns',           None,   'Resolves the IPv4 address via the OS resolver.'),
    ('dns_aaaa',            'DNS AAAA Record',             'dns',           None,   'Resolves the IPv6 address over DNS-over-HTTPS (Cloudflare 1.1.1.1).'),
    ('mx_record',           'MX Record',                   'dns',           None,   'Confirms the domain resolves (proxy for MX presence).'),
    # HTTP
    ('http',                'HTTP Status',                 'http',          None,   'Issues HTTPS GET; up if status < 400.'),
    ('http_keyword',        'HTTP Keyword',                'http',          None,   'Verifies HTML content markers in the response body.'),
    ('http_header',         'HTTP Header',                 'http',          None,   'Verifies a Content-Type header is returned.'),
    ('http_redirect',       'HTTP Redirect',               'http',          None,   'Counts redirects in the response chain.'),
    ('http_post',           'HTTP POST',                   'http',          None,   'Issues a small POST and accepts any non-5xx response.'),
    ('http_size',           'HTTP Body Size',              'http',          None,   'Confirms response body has at least 100 bytes.'),
    ('http_response_time',  'HTTP Response Time',          'http',          None,   'Categorises latency: <1.5s up · <5s warning · ≥5s down.'),
    ('http_status_200',     'HTTP 200 Strict',             'http',          None,   'Strict 200 OK check.'),
    ('graphql_intro',       'GraphQL Introspection',       'http',          None,   'POSTs `{__typename}` to a GraphQL endpoint.'),
    ('websocket',           'WebSocket Upgrade',           'http',          None,   'Sends Upgrade: websocket header and accepts 101/426/2xx/3xx/4xx.'),
    # SSL/TLS
    ('https_cert',          'HTTPS Certificate',           'ssl',           443,    'Validates the cert via the system trust store.'),
    ('https_cert_expiry',   'HTTPS Cert Expiry',           'ssl',           443,    'Warns when the certificate has <30d remaining.'),
    ('ssl_handshake',       'SSL Handshake',               'ssl',           443,    'Performs a TLS handshake and reports the negotiated protocol.'),
    ('ssl_protocol',        'SSL Protocol',                'ssl',           443,    'Warns when not TLSv1.2 or TLSv1.3.'),
    # Email
    ('smtp_banner',         'SMTP Banner',                 'email',         25,     'Reads the SMTP greeting and verifies it starts with "220".'),
    ('smtp_port',           'SMTP Port',                   'email',         25,     'TCP connect to the SMTP port.'),
    ('imap_port',           'IMAP Port',                   'email',         993,    'TCP connect to IMAPS.'),
    ('pop3_port',           'POP3 Port',                   'email',         995,    'TCP connect to POP3S.'),
    # Remote access
    ('ssh_banner',          'SSH Banner',                  'remote',        22,     'Reads the SSH banner and verifies the "SSH-" prefix.'),
    ('ssh_port',            'SSH Port',                    'remote',        22,     'TCP connect to the SSH port.'),
    ('telnet_port',         'Telnet Port',                 'remote',        23,     'TCP connect to the Telnet port.'),
    ('rdp_port',            'RDP Port',                    'remote',        3389,   'TCP connect to the RDP port.'),
    ('vnc_port',            'VNC Port',                    'remote',        5900,   'TCP connect to the VNC port.'),
    # File transfer
    ('ftp_banner',          'FTP Banner',                  'file_transfer', 21,     'Reads the FTP greeting and verifies the "220" prefix.'),
    ('ftp_port',            'FTP Port',                    'file_transfer', 21,     'TCP connect to the FTP port.'),
    # Database
    ('postgres_port',       'PostgreSQL Port',             'database',      5432,   'TCP connect to the Postgres port.'),
    ('mysql_port',          'MySQL Port',                  'database',      3306,   'TCP connect to the MySQL port.'),
    ('mongo_port',          'MongoDB Port',                'database',      27017,  'TCP connect to the MongoDB port.'),
    ('redis_ping',          'Redis PING',                  'database',      6379,   'Sends a RESP PING and verifies the +PONG response.'),
    ('memcached_stats',     'Memcached STATS',             'database',      11211,  'Sends a STATS command and verifies the response payload.'),
    # Other protocols
    ('ldap_port',           'LDAP Port',                   'protocol',      389,    'TCP connect to the LDAP port.'),
    ('mqtt_port',           'MQTT Port',                   'protocol',      1883,   'TCP connect to the MQTT broker port.'),
    ('ntp_query',           'NTP Query',                   'protocol',      123,    'Sends an NTPv3 query over UDP and verifies the response.'),
    # Simulated system metrics
    ('cpu',                 'CPU Usage (sim)',             'system',        None,   'Simulated CPU utilisation.'),
    ('memory',              'Memory Usage (sim)',          'system',        None,   'Simulated memory utilisation.'),
    ('disk',                'Disk Usage (sim)',            'system',        None,   'Simulated disk utilisation.'),
    ('load',                'Load Average (sim)',          'system',        None,   'Simulated load average.'),
    ('uptime',              'Uptime (sim)',                'system',        None,   'Simulated uptime in days.'),
    ('processes',           'Process Count (sim)',         'system',        None,   'Simulated active process count.'),
    ('network_io',          'Network I/O (sim)',           'system',        None,   'Simulated network throughput in Mbps.'),
    # Simulated environment
    ('temperature',         'Temperature (sim)',           'environment',   None,   'Simulated ambient temperature in °C.'),
    ('humidity',            'Humidity (sim)',              'environment',   None,   'Simulated relative humidity %.'),
    ('battery',             'Battery Level (sim)',         'environment',   None,   'Simulated battery percentage.'),
    ('queue_depth',         'Queue Depth (sim)',           'environment',   None,   'Simulated job queue length.'),
    ('error_rate',          'Error Rate (sim)',            'environment',   None,   'Simulated request error rate.'),
]


def seed_builtins(apps, schema_editor):
    SensorType = apps.get_model('monitoring', 'SensorType')
    for code, label, category, port, desc in BUILTINS:
        SensorType.objects.update_or_create(
            code=code,
            defaults={
                'label': label,
                'category': category,
                'default_port': port,
                'description': desc,
                'is_builtin': True,
                'check_handler': '',
            },
        )


def unseed_builtins(apps, schema_editor):
    SensorType = apps.get_model('monitoring', 'SensorType')
    SensorType.objects.filter(is_builtin=True).delete()


class Migration(migrations.Migration):

    dependencies = [('monitoring', '0004_sensortype')]
    operations = [migrations.RunPython(seed_builtins, unseed_builtins)]
