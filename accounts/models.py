from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = (
        ('admin',    'Administrator'),
        ('standard', 'Standard User (read + write)'),
        ('viewer',   'Viewer (read-only)'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='standard')

    def is_admin(self):
        return self.role == 'admin' or self.is_superuser

    def can_write(self):
        """True for admin or standard users; viewers are read-only."""
        return self.is_admin() or self.role == 'standard'

    @property
    def role_label(self):
        return dict(self.ROLE_CHOICES).get(self.role, self.role)


# Country code → NTP host (NTP Pool regional zones)
COUNTRY_NTP_HOSTS = {
    'global': 'pool.ntp.org',
    'us': 'us.pool.ntp.org',
    'gb': 'uk.pool.ntp.org',
    'de': 'de.pool.ntp.org',
    'fr': 'fr.pool.ntp.org',
    'jp': 'jp.pool.ntp.org',
    'au': 'au.pool.ntp.org',
    'br': 'br.pool.ntp.org',
    'in': 'in.pool.ntp.org',
    'za': 'za.pool.ntp.org',
    'cn': 'cn.pool.ntp.org',
    'ru': 'ru.pool.ntp.org',
    'kr': 'kr.pool.ntp.org',
    'mx': 'mx.pool.ntp.org',
    'ca': 'ca.pool.ntp.org',
    'it': 'it.pool.ntp.org',
    'es': 'es.pool.ntp.org',
    'nl': 'nl.pool.ntp.org',
    'se': 'se.pool.ntp.org',
    'no': 'no.pool.ntp.org',
}

COUNTRY_CHOICES = [
    ('global', 'Global · pool.ntp.org'),
    ('us', 'United States · us.pool.ntp.org'),
    ('gb', 'United Kingdom · uk.pool.ntp.org'),
    ('de', 'Germany · de.pool.ntp.org'),
    ('fr', 'France · fr.pool.ntp.org'),
    ('it', 'Italy · it.pool.ntp.org'),
    ('es', 'Spain · es.pool.ntp.org'),
    ('nl', 'Netherlands · nl.pool.ntp.org'),
    ('se', 'Sweden · se.pool.ntp.org'),
    ('no', 'Norway · no.pool.ntp.org'),
    ('ru', 'Russia · ru.pool.ntp.org'),
    ('cn', 'China · cn.pool.ntp.org'),
    ('jp', 'Japan · jp.pool.ntp.org'),
    ('kr', 'South Korea · kr.pool.ntp.org'),
    ('in', 'India · in.pool.ntp.org'),
    ('au', 'Australia · au.pool.ntp.org'),
    ('br', 'Brazil · br.pool.ntp.org'),
    ('mx', 'Mexico · mx.pool.ntp.org'),
    ('ca', 'Canada · ca.pool.ntp.org'),
    ('za', 'South Africa · za.pool.ntp.org'),
]


TIMEZONE_CHOICES = [
    ('UTC',                 'UTC'),
    ('America/New_York',    'America/New_York (UTC-5/-4)'),
    ('America/Chicago',     'America/Chicago (UTC-6/-5)'),
    ('America/Denver',      'America/Denver (UTC-7/-6)'),
    ('America/Los_Angeles', 'America/Los_Angeles (UTC-8/-7)'),
    ('America/Sao_Paulo',   'America/Sao_Paulo (UTC-3)'),
    ('Europe/London',       'Europe/London (UTC+0/+1)'),
    ('Europe/Berlin',       'Europe/Berlin (UTC+1/+2)'),
    ('Europe/Paris',        'Europe/Paris (UTC+1/+2)'),
    ('Europe/Moscow',       'Europe/Moscow (UTC+3)'),
    ('Africa/Johannesburg', 'Africa/Johannesburg (UTC+2)'),
    ('Africa/Cairo',        'Africa/Cairo (UTC+2/+3)'),
    ('Asia/Dubai',          'Asia/Dubai (UTC+4)'),
    ('Asia/Kolkata',        'Asia/Kolkata (UTC+5:30)'),
    ('Asia/Shanghai',       'Asia/Shanghai (UTC+8)'),
    ('Asia/Singapore',      'Asia/Singapore (UTC+8)'),
    ('Asia/Tokyo',          'Asia/Tokyo (UTC+9)'),
    ('Asia/Seoul',          'Asia/Seoul (UTC+9)'),
    ('Australia/Sydney',    'Australia/Sydney (UTC+10/+11)'),
    ('Pacific/Auckland',    'Pacific/Auckland (UTC+12/+13)'),
]


class SystemSetting(models.Model):
    """Singleton row holding system-wide settings (NTP, timezone)."""

    NTP_SOURCE_CHOICES = (
        ('default', 'Use country/global default'),
        ('custom', 'Custom NTP server'),
    )

    ntp_source        = models.CharField(max_length=10, choices=NTP_SOURCE_CHOICES, default='default')
    country           = models.CharField(max_length=10, choices=COUNTRY_CHOICES, default='global')
    custom_ntp_server = models.CharField(max_length=200, blank=True, help_text='Hostname or IP. Used when "Custom NTP server" is selected.')
    timezone          = models.CharField(max_length=64, choices=TIMEZONE_CHOICES, default='UTC')
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'System Settings'
        verbose_name_plural = 'System Settings'

    def __str__(self):
        return 'System Settings'

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def effective_ntp_server(self):
        if self.ntp_source == 'custom' and self.custom_ntp_server.strip():
            return self.custom_ntp_server.strip()
        return COUNTRY_NTP_HOSTS.get(self.country, 'pool.ntp.org')
