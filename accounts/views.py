import json
import csv
from datetime import timedelta
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.db.models import Avg
from devices.models import Device, DeviceGroup
from monitoring.models import Sensor, SensorResult
from alerts.models import AlertLog
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView

from .models import SystemSetting, User
from .forms import SystemSettingForm, UserCreateForm, UserUpdateForm
from .mixins import AdminRequiredMixin


class DashboardView(LoginRequiredMixin, View):
    """NOC-style dashboard showing live network operations data."""
    def get(self, request):
        total_devices = Device.objects.count()
        total_sensors = Sensor.objects.count()
        sensors_up = Sensor.objects.filter(status='up').count()
        sensors_down = Sensor.objects.filter(status='down').count()
        sensors_warning = Sensor.objects.filter(status='warning').count()
        sensors_unknown = Sensor.objects.filter(status='unknown').count()
        active_sensors = Sensor.objects.filter(is_active=True).count()
        active_alerts_count = AlertLog.objects.filter(is_resolved=False).count()

        device_statuses = []
        devices_up = devices_down = devices_warning = devices_unknown = 0
        for d in Device.objects.prefetch_related('sensors').all():
            statuses = {s.status for s in d.sensors.all()}
            if 'down' in statuses:
                worst = 'down'; devices_down += 1
            elif 'warning' in statuses:
                worst = 'warning'; devices_warning += 1
            elif statuses == {'up'}:
                worst = 'up'; devices_up += 1
            else:
                worst = 'unknown'; devices_unknown += 1
            device_statuses.append({
                'pk': d.pk,
                'name': d.name,
                'address': d.address,
                'group': d.group.name,
                'status': worst,
            })

        avg_rt = SensorResult.objects.exclude(response_time__isnull=True).order_by('-timestamp')[:200].aggregate(
            avg=Avg('response_time')
        )['avg'] or 0.0

        now = timezone.now()
        total_checks_24h = SensorResult.objects.filter(timestamp__gte=now - timedelta(hours=24)).count()

        SENSOR_TYPE_LABELS = dict(Sensor.SENSOR_TYPES)
        # Top 6 most-recently-active sensor types
        seen_types, type_latency = set(), []
        for stype in SensorResult.objects.order_by('-timestamp').values_list('sensor__sensor_type', flat=True)[:300]:
            if stype in seen_types:
                continue
            seen_types.add(stype)
            avg = SensorResult.objects.filter(
                sensor__sensor_type=stype
            ).exclude(response_time__isnull=True).order_by('-timestamp')[:100].aggregate(avg=Avg('response_time'))['avg']
            type_latency.append({
                'type': stype,
                'label': SENSOR_TYPE_LABELS.get(stype, stype),
                'avg': round(avg, 1) if avg is not None else None,
            })
            if len(type_latency) >= 6:
                break

        device_rows = []
        for d in Device.objects.select_related('group').prefetch_related('sensors').all()[:12]:
            sensors = list(d.sensors.all())
            statuses = {s.status for s in sensors}
            if 'down' in statuses:
                worst = 'down'
            elif 'warning' in statuses:
                worst = 'warning'
            elif statuses == {'up'}:
                worst = 'up'
            else:
                worst = 'unknown'
            last_checked = max((s.last_checked for s in sensors if s.last_checked), default=None)
            device_rows.append({
                'pk': d.pk,
                'name': d.name,
                'address': d.address,
                'type': d.get_device_type_display(),
                'group': d.group.name,
                'worst': worst,
                'last_checked': last_checked,
            })

        recent_alerts = AlertLog.objects.filter(
            is_resolved=False
        ).select_related('sensor', 'sensor__device').order_by('-timestamp')[:5]

        labels, up_data, down_data = [], [], []
        for i in range(23, -1, -1):
            hour_start = now - timedelta(hours=i + 1)
            hour_end = now - timedelta(hours=i)
            labels.append(hour_end.strftime('%H:%M'))
            up_data.append(SensorResult.objects.filter(
                timestamp__gte=hour_start, timestamp__lt=hour_end, status='up'
            ).count())
            down_data.append(SensorResult.objects.filter(
                timestamp__gte=hour_start, timestamp__lt=hour_end, status='down'
            ).count())

        return render(request, 'dashboard/dashboard.html', {
            'total_devices': total_devices,
            'total_sensors': total_sensors,
            'sensors_up': sensors_up,
            'sensors_down': sensors_down,
            'sensors_warning': sensors_warning,
            'sensors_unknown': sensors_unknown,
            'active_sensors': active_sensors,
            'active_alerts_count': active_alerts_count,
            'device_statuses': device_statuses,
            'devices_up': devices_up,
            'devices_down': devices_down,
            'devices_warning': devices_warning,
            'devices_unknown': devices_unknown,
            'avg_rt': round(avg_rt, 1),
            'total_checks_24h': total_checks_24h,
            'type_latency': type_latency,
            'device_rows': device_rows,
            'recent_alerts': recent_alerts,
            'chart_labels': json.dumps(labels),
            'chart_up_data': json.dumps(up_data),
            'chart_down_data': json.dumps(down_data),
        })


class ReportListView(LoginRequiredMixin, View):
    """Uptime reports page."""
    def get(self, request):
        devices = Device.objects.all()
        uptime_reports = []
        for device in devices:
            sensors = device.sensors.all()
            total = SensorResult.objects.filter(sensor__in=sensors).count()
            up = SensorResult.objects.filter(sensor__in=sensors, status='up').count()
            down = SensorResult.objects.filter(sensor__in=sensors, status='down').count()
            uptime_pct = round((up / total * 100), 1) if total > 0 else 0
            uptime_reports.append({
                'device': device.name,
                'total': total,
                'up': up,
                'down': down,
                'uptime_pct': uptime_pct,
            })

        return render(request, 'dashboard/reports.html', {
            'devices': devices,
            'uptime_reports': uptime_reports,
        })


class UserListView(AdminRequiredMixin, ListView):
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'

    def get_queryset(self):
        return User.objects.order_by('-is_active', '-is_superuser', 'role', 'username')


class UserCreateView(AdminRequiredMixin, CreateView):
    model = User
    form_class = UserCreateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('user_list')

    def form_valid(self, form):
        messages.success(self.request, f'User "{form.instance.username}" created.')
        return super().form_valid(form)

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx['form_title'] = 'Add User'
        return ctx


class UserUpdateView(AdminRequiredMixin, UpdateView):
    model = User
    form_class = UserUpdateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('user_list')

    def form_valid(self, form):
        messages.success(self.request, f'User "{form.instance.username}" updated.')
        return super().form_valid(form)

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx['form_title'] = f'Edit · {self.object.username}'
        return ctx


class UserDeleteView(AdminRequiredMixin, DeleteView):
    model = User
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('user_list')

    def form_valid(self, form):
        # Don't allow admins to delete their own account or the last superuser
        target = self.object
        if target.pk == self.request.user.pk:
            messages.error(self.request, 'You cannot delete your own account.')
            return redirect('user_list')
        if target.is_superuser and not User.objects.filter(is_superuser=True).exclude(pk=target.pk).exists():
            messages.error(self.request, 'Cannot delete the last superuser.')
            return redirect('user_list')
        messages.success(self.request, f'User "{target.username}" deleted.')
        return super().form_valid(form)


class ApiTokenView(LoginRequiredMixin, View):
    template_name = 'accounts/api_token.html'

    def get(self, request):
        from rest_framework.authtoken.models import Token
        token, _ = Token.objects.get_or_create(user=request.user)
        return render(request, self.template_name, {'token': token})

    def post(self, request):
        from rest_framework.authtoken.models import Token
        Token.objects.filter(user=request.user).delete()
        token = Token.objects.create(user=request.user)
        messages.success(request, 'New API token generated. The previous one is now invalid.')
        return render(request, self.template_name, {'token': token})


class WallboardView(LoginRequiredMixin, View):
    """Full-screen kiosk view for NOC TVs — no chrome, live via WebSocket."""
    def get(self, request):
        # Reuse the same context-shape as the dashboard so the panels stay consistent
        total_devices = Device.objects.count()
        total_sensors = Sensor.objects.count()
        sensors_up = Sensor.objects.filter(status='up').count()
        sensors_down = Sensor.objects.filter(status='down').count()
        sensors_warning = Sensor.objects.filter(status='warning').count()
        sensors_unknown = Sensor.objects.filter(status='unknown').count()

        device_statuses = []
        devices_up = devices_down = devices_warning = devices_unknown = 0
        for d in Device.objects.prefetch_related('sensors').only('id', 'name', 'address'):
            statuses = {s.status for s in d.sensors.all()}
            if 'down' in statuses:        worst = 'down';    devices_down += 1
            elif 'warning' in statuses:   worst = 'warning'; devices_warning += 1
            elif statuses == {'up'}:      worst = 'up';      devices_up += 1
            else:                         worst = 'unknown'; devices_unknown += 1
            device_statuses.append({'pk': d.pk, 'name': d.name, 'status': worst})

        active_alerts = AlertLog.objects.filter(is_resolved=False).select_related('sensor', 'sensor__device').order_by('-timestamp')[:8]
        active_alerts_count = AlertLog.objects.filter(is_resolved=False).count()

        return render(request, 'accounts/wallboard.html', {
            'total_devices': total_devices, 'total_sensors': total_sensors,
            'sensors_up': sensors_up, 'sensors_down': sensors_down,
            'sensors_warning': sensors_warning, 'sensors_unknown': sensors_unknown,
            'device_statuses': device_statuses,
            'devices_up': devices_up, 'devices_down': devices_down,
            'devices_warning': devices_warning, 'devices_unknown': devices_unknown,
            'active_alerts': active_alerts,
            'active_alerts_count': active_alerts_count,
        })


class SystemSettingsView(LoginRequiredMixin, View):
    """System settings: NTP server, timezone."""
    template_name = 'accounts/settings.html'

    def get(self, request):
        setting = SystemSetting.current()
        form = SystemSettingForm(instance=setting)
        return render(request, self.template_name, {
            'form': form, 'setting': setting,
            'ntp_status': self._probe(setting.effective_ntp_server),
        })

    def post(self, request):
        setting = SystemSetting.current()
        form = SystemSettingForm(request.POST, instance=setting)
        if form.is_valid():
            form.save()
            messages.success(request, 'System settings updated. Timezone now active across the app.')
            return redirect('settings')
        return render(request, self.template_name, {
            'form': form, 'setting': setting,
            'ntp_status': self._probe(setting.effective_ntp_server),
        })

    @staticmethod
    def _probe(host):
        from monitoring.utils import check_ntp_query
        from datetime import datetime, timezone as dttz
        import struct, socket
        # Run NTP probe + compute local-vs-NTP drift
        status, rt, msg = check_ntp_query(host)
        offset_ms = None
        if status == 'up':
            try:
                NTP_PACKET = b'\x1b' + 47 * b'\0'
                local_before = datetime.now(tz=dttz.utc)
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.settimeout(5)
                    s.sendto(NTP_PACKET, (host, 123))
                    data, _ = s.recvfrom(48)
                local_after = datetime.now(tz=dttz.utc)
                # NTP timestamp at offset 40-47: seconds since 1900-01-01
                secs = struct.unpack('!I', data[40:44])[0]
                frac = struct.unpack('!I', data[44:48])[0] / 2**32
                ntp_time = datetime(1900, 1, 1, tzinfo=dttz.utc).timestamp() + secs + frac
                local_mid = (local_before.timestamp() + local_after.timestamp()) / 2
                offset_ms = (ntp_time - local_mid) * 1000
            except Exception:
                pass
        return {'status': status, 'rt': rt, 'message': msg, 'offset_ms': offset_ms, 'host': host}


class NtpProbeAPIView(LoginRequiredMixin, View):
    """Live NTP probe used by the footer status bar (returns JSON)."""
    def get(self, request):
        setting = SystemSetting.current()
        result = SystemSettingsView._probe(setting.effective_ntp_server)
        return JsonResponse({
            'host': result['host'],
            'status': result['status'],
            'offset_ms': result['offset_ms'],
            'now_iso': timezone.localtime().isoformat(),
            'tz': setting.timezone,
        })


class ExportReportCSV(LoginRequiredMixin, View):
    """Export filtered sensor data as CSV."""
    def get(self, request):
        device_id = request.GET.get('device')
        date_from = request.GET.get('date_from')
        date_to = request.GET.get('date_to')

        results = SensorResult.objects.select_related('sensor', 'sensor__device').all()
        if device_id:
            results = results.filter(sensor__device_id=device_id)
        if date_from:
            results = results.filter(timestamp__date__gte=date_from)
        if date_to:
            results = results.filter(timestamp__date__lte=date_to)

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="netmonitor_report.csv"'

        writer = csv.writer(response)
        writer.writerow(['Device', 'Sensor', 'Type', 'Timestamp', 'Status', 'Response Time (ms)', 'Message'])
        for r in results:
            writer.writerow([
                r.sensor.device.name,
                r.sensor.name,
                r.sensor.get_sensor_type_display(),
                r.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                r.status,
                r.response_time or '',
                r.message,
            ])
        return response
