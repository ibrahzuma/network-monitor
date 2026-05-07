from django.db import models
from devices.models import Device


class SensorType(models.Model):
    """Editable catalog of sensor types. Built-in types ship with the app and
    cannot be deleted; users can add custom types backed by any registered
    check handler."""

    CATEGORY_CHOICES = (
        ('reachability', 'Reachability'),
        ('dns',          'DNS'),
        ('http',         'HTTP'),
        ('ssl',          'SSL/TLS'),
        ('email',        'Email'),
        ('remote',       'Remote Access'),
        ('file_transfer','File Transfer'),
        ('database',     'Database'),
        ('protocol',     'Protocol'),
        ('system',       'System Metric'),
        ('environment',  'Environment Metric'),
        ('custom',       'Custom'),
    )

    code = models.SlugField(max_length=32, unique=True,
                            help_text='Unique slug. References a check handler in the registry.')
    label = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='custom')
    default_port = models.PositiveIntegerField(null=True, blank=True,
                                                help_text='Used when a sensor of this type has no explicit port set.')
    check_handler = models.CharField(max_length=32, blank=True,
                                      help_text='Backing check function key. Leave blank to reuse the code.')
    is_builtin = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'label']

    def __str__(self):
        return self.label

    @property
    def effective_handler(self):
        return self.check_handler or self.code


class Sensor(models.Model):
    SENSOR_TYPES = (
        # Reachability
        ('ping',                'ICMP Ping'),
        ('tcp_port',            'TCP Port'),
        # DNS
        ('dns_a',               'DNS A Record'),
        ('dns_aaaa',            'DNS AAAA Record'),
        ('mx_record',           'MX Record'),
        # HTTP family
        ('http',                'HTTP Status'),
        ('http_keyword',        'HTTP Keyword'),
        ('http_header',         'HTTP Header'),
        ('http_redirect',       'HTTP Redirect'),
        ('http_post',           'HTTP POST'),
        ('http_size',           'HTTP Body Size'),
        ('http_response_time',  'HTTP Response Time'),
        ('http_status_200',     'HTTP 200 Strict'),
        ('graphql_intro',       'GraphQL Introspection'),
        ('websocket',           'WebSocket Upgrade'),
        # SSL/TLS
        ('https_cert',          'HTTPS Certificate'),
        ('https_cert_expiry',   'HTTPS Cert Expiry'),
        ('ssl_handshake',       'SSL Handshake'),
        ('ssl_protocol',        'SSL Protocol'),
        # Email
        ('smtp_banner',         'SMTP Banner'),
        ('smtp_port',           'SMTP Port'),
        ('imap_port',           'IMAP Port'),
        ('pop3_port',           'POP3 Port'),
        # Remote access
        ('ssh_banner',          'SSH Banner'),
        ('ssh_port',            'SSH Port'),
        ('telnet_port',         'Telnet Port'),
        ('rdp_port',            'RDP Port'),
        ('vnc_port',            'VNC Port'),
        # File transfer
        ('ftp_banner',          'FTP Banner'),
        ('ftp_port',            'FTP Port'),
        # Database
        ('postgres_port',       'PostgreSQL Port'),
        ('mysql_port',          'MySQL Port'),
        ('mongo_port',          'MongoDB Port'),
        ('redis_ping',          'Redis PING'),
        ('memcached_stats',     'Memcached STATS'),
        # Other protocols
        ('ldap_port',           'LDAP Port'),
        ('mqtt_port',           'MQTT Port'),
        ('ntp_query',           'NTP Query'),
        # Simulated system metrics
        ('cpu',                 'CPU Usage (sim)'),
        ('memory',              'Memory Usage (sim)'),
        ('disk',                'Disk Usage (sim)'),
        ('load',                'Load Average (sim)'),
        ('uptime',              'Uptime (sim)'),
        ('processes',           'Process Count (sim)'),
        ('network_io',          'Network I/O (sim)'),
        # Simulated environment metrics
        ('temperature',         'Temperature (sim)'),
        ('humidity',            'Humidity (sim)'),
        ('battery',             'Battery Level (sim)'),
        ('queue_depth',         'Queue Depth (sim)'),
        ('error_rate',          'Error Rate (sim)'),
    )
    STATUS_CHOICES = (
        ('up', 'Up'),
        ('down', 'Down'),
        ('warning', 'Warning'),
        ('unknown', 'Unknown'),
    )
    THRESHOLD_DIRECTION_CHOICES = (('gt', '>'), ('lt', '<'))

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='sensors')
    sensor_type = models.CharField(max_length=32, choices=SENSOR_TYPES)
    name = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='unknown')
    port = models.PositiveIntegerField(null=True, blank=True, help_text="Optional port. Leave blank to use the default for this sensor type (e.g. 22 SSH, 25 SMTP, 443 HTTPS, 5432 Postgres).")
    frequency = models.PositiveIntegerField(default=60, help_text="Check frequency in seconds")
    last_checked = models.DateTimeField(null=True, blank=True)
    last_response_time = models.FloatField(null=True, blank=True, help_text="Response time in ms")
    is_active = models.BooleanField(default=True)
    paused_until = models.DateTimeField(null=True, blank=True, help_text="Skip checks until this time (auto-resumes after).")
    use_custom_thresholds = models.BooleanField(default=False, help_text="Override the check's built-in thresholds with the values below.")
    warning_threshold = models.FloatField(null=True, blank=True)
    down_threshold = models.FloatField(null=True, blank=True)
    threshold_direction = models.CharField(max_length=2, choices=THRESHOLD_DIRECTION_CHOICES, default='gt')
    # SNMP-specific (used when sensor_type=snmp_get)
    snmp_oid = models.CharField(max_length=128, blank=True, help_text='SNMP object identifier, e.g. 1.3.6.1.2.1.1.1.0 (sysDescr).')
    snmp_community = models.CharField(max_length=64, blank=True, default='public', help_text='SNMPv2c community string.')
    # Custom script reference (used when sensor_type=custom_script)
    custom_check = models.ForeignKey('monitoring.CustomCheck', on_delete=models.SET_NULL, null=True, blank=True, related_name='sensors')

    def __str__(self):
        return f"{self.name} on {self.device.name}"

    @property
    def is_paused(self):
        from django.utils import timezone as _tz
        return bool(self.paused_until) and self.paused_until > _tz.now()

    @property
    def type_label(self):
        builtin = dict(self.SENSOR_TYPES).get(self.sensor_type)
        if builtin:
            return builtin
        t = SensorType.objects.filter(code=self.sensor_type).first()
        return t.label if t else self.sensor_type


class SensorResult(models.Model):
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name='results')
    timestamp = models.DateTimeField(auto_now_add=True)
    response_time = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Sensor.STATUS_CHOICES)
    message = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-timestamp']


class DiscoveryEvent(models.Model):
    METHOD_CHOICES = (
        ('icmp',     'PING/ICMP'),
        ('snmp_v1',  'SNMP v1'),
        ('snmp_v2c', 'SNMP v2c'),
        ('snmp_v3',  'SNMP v3'),
        ('ssh_api',  'SSH/API'),
        ('http',     'HTTP'),
    )
    STATUS_CHOICES = (
        ('provisioned',   'PROVISIONED'),
        ('manual_review', 'MANUAL_REVIEW'),
        ('auth_failure',  'AUTH_FAILURE'),
        ('unreachable',   'UNREACHABLE'),
        ('pending',       'PENDING'),
    )

    timestamp = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField()
    identity = models.CharField(max_length=200, blank=True)
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default='icmp')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    notes = models.CharField(max_length=300, blank=True)
    device = models.ForeignKey('devices.Device', on_delete=models.SET_NULL, null=True, blank=True, related_name='discovery_events')

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.identity or self.ip} · {self.get_status_display()}'


class AutoRestartRule(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=300, blank=True)
    enabled = models.BooleanField(default=True)
    is_builtin = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_builtin', 'name']

    def __str__(self):
        return self.name


class AutomationSetting(models.Model):
    """Singleton row holding global automation toggles."""
    auto_restart_master = models.BooleanField(default=True)
    discovery_throttle_pps = models.PositiveIntegerField(default=500)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class MaintenanceWindow(models.Model):
    """Suppress alerts (and optionally checks) for a device or sensor for a scheduled period."""
    title = models.CharField(max_length=100)
    reason = models.CharField(max_length=300, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    device = models.ForeignKey('devices.Device', on_delete=models.CASCADE, null=True, blank=True, related_name='maintenance_windows')
    sensor = models.ForeignKey('monitoring.Sensor', on_delete=models.CASCADE, null=True, blank=True, related_name='maintenance_windows')
    suppress_checks = models.BooleanField(default=True, help_text='If True, skip checks entirely. If False, run but suppress alerts.')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ['-starts_at']

    def __str__(self):
        return self.title

    def is_active(self, now=None):
        from django.utils import timezone as _tz
        now = now or _tz.now()
        return self.starts_at <= now <= self.ends_at

    def covers(self, sensor):
        if self.sensor_id and self.sensor_id == sensor.id:
            return True
        if self.device_id and self.device_id == sensor.device_id:
            return True
        return False


class CustomCheck(models.Model):
    """A user-defined Python check function. Sensors of type 'custom_script' bind to one.

    The code must define a top-level `run(address, port)` callable that returns
    a (status, response_time_ms, message) tuple. It executes in a namespace
    pre-populated with `requests`, `socket`, `time`, and `random`. Admin only.
    """

    DEFAULT_TEMPLATE = '''# A simple custom check.
# Must define run(address, port) -> (status, response_time_ms, message)
# status is one of: "up", "warning", "down", "unknown"

def run(address, port):
    import time, requests
    start = time.time()
    try:
        r = requests.get(f"https://{address}", timeout=5)
        rt = (time.time() - start) * 1000
        if r.status_code == 200:
            return "up", rt, f"HTTP 200 in {rt:.0f}ms"
        return "warning", rt, f"HTTP {r.status_code}"
    except Exception as e:
        return "down", None, f"Failed: {e}"
'''

    name = models.CharField(max_length=64, unique=True)
    description = models.CharField(max_length=300, blank=True)
    code = models.TextField(default=DEFAULT_TEMPLATE, help_text='Python source. Must define a run(address, port) function.')
    enabled = models.BooleanField(default=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class SensorChannel(models.Model):
    """A named secondary metric attached to a sensor (e.g. HTTP sensor's status_code, body_size).
    The primary metric is still on Sensor.last_response_time. Channels are auto-managed by the
    dispatcher when a check function returns a `channels` dict."""
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name='channels')
    name = models.CharField(max_length=64)
    unit = models.CharField(max_length=20, blank=True)
    last_value = models.FloatField(null=True, blank=True)
    last_text = models.CharField(max_length=120, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('sensor', 'name')]
        ordering = ['name']

    def __str__(self):
        return f'{self.sensor.name} · {self.name}'


class ReportSchedule(models.Model):
    FREQ_CHOICES = (
        ('daily',   'Daily'),
        ('weekly',  'Weekly'),
        ('monthly', 'Monthly'),
    )
    FORMAT_CHOICES = (
        ('csv',  'CSV attachment'),
        ('html', 'HTML inline'),
    )

    name = models.CharField(max_length=100)
    recipients = models.CharField(max_length=500, help_text='Comma-separated email addresses.')
    frequency = models.CharField(max_length=10, choices=FREQ_CHOICES, default='weekly')
    fmt = models.CharField(max_length=4, choices=FORMAT_CHOICES, default='csv')
    enabled = models.BooleanField(default=True)
    last_run = models.DateTimeField(null=True, blank=True)
    next_run = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-enabled', 'name']

    def __str__(self):
        return f'{self.name} · {self.get_frequency_display()}'

    def schedule_next(self, base=None):
        from datetime import timedelta as _td
        from django.utils import timezone as _tz
        base = base or _tz.now()
        deltas = {'daily': _td(days=1), 'weekly': _td(days=7), 'monthly': _td(days=30)}
        self.next_run = base + deltas.get(self.frequency, _td(days=7))


class AuditEvent(models.Model):
    ACTION_CHOICES = (
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete'),
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    object_type = models.CharField(max_length=64)
    object_pk = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField(max_length=200, blank=True)
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        who = self.user.username if self.user else 'system'
        return f'{self.timestamp:%Y-%m-%d %H:%M} {who} {self.action} {self.object_type}#{self.object_pk}'
