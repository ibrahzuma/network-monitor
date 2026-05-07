from django.contrib import admin
from .models import Device, DeviceGroup

@admin.register(DeviceGroup)
class DeviceGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)

@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ('name', 'address', 'device_type', 'group', 'created_at')
    list_filter = ('device_type', 'group')
    search_fields = ('name', 'address')
