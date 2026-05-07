from django.contrib import admin
from .models import Sensor, SensorResult

@admin.register(Sensor)
class SensorAdmin(admin.ModelAdmin):
    list_display = ('name', 'device', 'sensor_type', 'status', 'last_checked', 'is_active')
    list_filter = ('sensor_type', 'status', 'is_active')
    search_fields = ('name', 'device__name')

@admin.register(SensorResult)
class SensorResultAdmin(admin.ModelAdmin):
    list_display = ('sensor', 'status', 'response_time', 'timestamp')
    list_filter = ('status',)
    readonly_fields = ('sensor', 'status', 'response_time', 'message', 'timestamp')
