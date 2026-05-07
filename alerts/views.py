from django.views import View
from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.utils import timezone
from .models import AlertLog, NotificationSetting
from .forms import NotificationSettingForm


class AlertListView(LoginRequiredMixin, View):
    """Lists active and resolved alerts."""
    def get(self, request):
        active_alerts = AlertLog.objects.filter(is_resolved=False).select_related('sensor', 'sensor__device').order_by('-timestamp')
        resolved_alerts = AlertLog.objects.filter(is_resolved=True).select_related('sensor', 'sensor__device').order_by('-resolved_at')[:50]
        return render(request, 'alerts/alert_list.html', {
            'active_alerts': active_alerts,
            'resolved_alerts': resolved_alerts,
        })


class AlertResolveView(LoginRequiredMixin, View):
    """Manually resolve an alert."""
    def post(self, request, pk):
        if not request.user.can_write():
            messages.error(request, 'Read-only viewer — write access required to resolve alarms.')
            return redirect('alert_list')
        alert = get_object_or_404(AlertLog, pk=pk)
        alert.is_resolved = True
        alert.resolved_at = timezone.now()
        alert.save()
        messages.success(request, f'Alert for {alert.sensor.name} resolved.')
        return redirect('alert_list')


class AlertSettingsView(LoginRequiredMixin, View):
    """Manage notification channels."""
    def get(self, request):
        form = NotificationSettingForm()
        notification_settings = NotificationSetting.objects.all()
        return render(request, 'alerts/alert_settings.html', {
            'form': form,
            'notification_settings': notification_settings,
        })

    def post(self, request):
        # Webhook URLs route alerts to arbitrary external HTTP endpoints (SSRF surface).
        # Restrict mutation to admins.
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required to add notification channels.')
            return redirect('alert_settings')
        form = NotificationSettingForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Notification channel added.')
            return redirect('alert_settings')
        notification_settings = NotificationSetting.objects.all()
        return render(request, 'alerts/alert_settings.html', {
            'form': form,
            'notification_settings': notification_settings,
        })


class NotificationSettingDeleteView(LoginRequiredMixin, View):
    """Remove a notification channel."""
    def post(self, request, pk):
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required to remove notification channels.')
            return redirect('alert_settings')
        ns = get_object_or_404(NotificationSetting, pk=pk)
        label = ns.email or ns.webhook_url or ns.name or f'channel #{ns.pk}'
        ns.delete()
        messages.success(request, f'Removed notification: {label}')
        return redirect('alert_settings')
