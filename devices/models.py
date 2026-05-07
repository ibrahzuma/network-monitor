from django.db import models

class DeviceGroup(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name

class Device(models.Model):
    DEVICE_TYPES = (
        ('server', 'Server'),
        ('router', 'Router'),
        ('switch', 'Switch'),
        ('workstation', 'Workstation'),
        ('other', 'Other'),
    )
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=255, help_text="IP address or Hostname")
    device_type = models.CharField(max_length=20, choices=DEVICE_TYPES, default='server')
    group = models.ForeignKey(DeviceGroup, on_delete=models.CASCADE, related_name='devices')
    depends_on = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='dependents', help_text='If the parent device is down, alerts on this device are suppressed.')
    latitude = models.FloatField(null=True, blank=True, help_text='Optional. Place the device on the geo map.')
    longitude = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.address})"
