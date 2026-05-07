from django.db import models
from monitoring.models import Sensor

class AlertLog(models.Model):
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name='alerts')
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Alert for {self.sensor.name} at {self.timestamp}"

class NotificationSetting(models.Model):
    CHANNEL_CHOICES = (
        ('email',   'Email'),
        ('slack',   'Slack Webhook'),
        ('webhook', 'Generic Webhook (JSON POST)'),
    )
    name = models.CharField(max_length=100, blank=True)
    channel_type = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default='email')
    email = models.EmailField(blank=True)
    webhook_url = models.URLField(blank=True, max_length=500, help_text='Slack incoming-webhook URL or any HTTPS endpoint that accepts JSON.')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        if self.channel_type == 'email':
            return self.email or self.name or 'Email channel'
        return self.name or self.webhook_url[:60] or self.get_channel_type_display()
