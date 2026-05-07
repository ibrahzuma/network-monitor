from django.contrib import admin
from .models import AlertLog, NotificationSetting

@admin.register(AlertLog)
class AlertLogAdmin(admin.ModelAdmin):
    list_display = ('sensor', 'message', 'timestamp', 'is_resolved', 'resolved_at')
    list_filter = ('is_resolved',)
    search_fields = ('sensor__name', 'message')

@admin.register(NotificationSetting)
class NotificationSettingAdmin(admin.ModelAdmin):
    list_display = ('email', 'is_active')
    list_filter = ('is_active',)
