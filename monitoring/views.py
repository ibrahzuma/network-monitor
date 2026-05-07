import json
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.http import HttpResponse
from django.utils import timezone
from .models import Sensor, SensorResult, SensorType, DiscoveryEvent, AutoRestartRule, AutomationSetting, MaintenanceWindow, AuditEvent, ReportSchedule, SensorChannel, CustomCheck
from .forms import SensorForm, SensorTypeForm, MaintenanceWindowForm, CustomCheckForm
from .tasks import run_sensor_check, queue_discovery_scan
from accounts.mixins import AdminRequiredMixin, WriteRequiredMixin


class SensorListView(LoginRequiredMixin, ListView):
    """Lists all sensors with optional filtering."""
    model = Sensor
    template_name = 'monitoring/sensor_list.html'
    context_object_name = 'sensors'

    def get_queryset(self):
        qs = Sensor.objects.select_related('device').all()
        status = self.request.GET.get('status')
        sensor_type = self.request.GET.get('type')
        if status:
            qs = qs.filter(status=status)
        if sensor_type:
            qs = qs.filter(sensor_type=sensor_type)
        return qs


class SensorDetailView(LoginRequiredMixin, DetailView):
    model = Sensor
    template_name = 'monitoring/sensor_detail.html'
    context_object_name = 'sensor'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        results = self.object.results.all()[:50]
        ctx['results'] = results

        # Chart data for response time history
        chart_results = list(reversed(list(results[:20])))
        ctx['chart_labels'] = json.dumps([r.timestamp.strftime('%H:%M') for r in chart_results])
        ctx['chart_data'] = json.dumps([r.response_time if r.response_time else 0 for r in chart_results])
        return ctx


class SensorCreateView(WriteRequiredMixin, CreateView):
    model = Sensor
    form_class = SensorForm
    template_name = 'monitoring/sensor_form.html'
    success_url = reverse_lazy('sensor_list')

    def get_initial(self):
        initial = super().get_initial()
        device_id = self.request.GET.get('device')
        if device_id:
            initial['device'] = device_id
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = 'Add Sensor'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'Sensor created successfully.')
        return super().form_valid(form)


class SensorUpdateView(WriteRequiredMixin, UpdateView):
    model = Sensor
    form_class = SensorForm
    template_name = 'monitoring/sensor_form.html'
    success_url = reverse_lazy('sensor_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = f'Edit {self.object.name}'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'Sensor updated successfully.')
        return super().form_valid(form)


class SensorDeleteView(WriteRequiredMixin, DeleteView):
    model = Sensor
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('sensor_list')

    def form_valid(self, form):
        messages.success(self.request, 'Sensor deleted.')
        return super().form_valid(form)


class SensorBulkDeleteView(LoginRequiredMixin, View):
    """Admin-only multi-delete for sensors. Cascades to SensorResult + AlertLog."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for bulk delete.')
            return redirect('sensor_list')
        return super().dispatch(request, *args, **kwargs)

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'No sensors selected.')
            return redirect('sensor_list')
        qs = Sensor.objects.filter(pk__in=ids)
        names = list(qs.values_list('name', flat=True))
        count = len(names)
        qs.delete()
        preview = ', '.join(names[:5]) + (' …' if count > 5 else '')
        messages.success(request, f'Deleted {count} sensor(s){": " + preview if count else ""}.')
        return redirect('sensor_list')


class RunCheckView(WriteRequiredMixin, View):
    """Manually trigger a sensor check."""
    def get(self, request, pk):
        sensor = get_object_or_404(Sensor, pk=pk)
        run_sensor_check(sensor.id)
        messages.success(request, f'Check completed for {sensor.name}.')
        return redirect('sensor_detail', pk=pk)


class SensorPauseView(WriteRequiredMixin, View):
    """Pause a sensor for N minutes (or resume)."""
    def post(self, request, pk):
        sensor = get_object_or_404(Sensor, pk=pk)
        action = request.POST.get('action', 'pause')
        if action == 'resume':
            sensor.paused_until = None
            sensor.save(update_fields=['paused_until'])
            messages.success(request, f'{sensor.name} resumed.')
        else:
            try:
                minutes = int(request.POST.get('minutes', '15'))
            except ValueError:
                minutes = 15
            from datetime import timedelta as _td
            sensor.paused_until = timezone.now() + _td(minutes=minutes)
            sensor.save(update_fields=['paused_until'])
            messages.success(request, f'{sensor.name} paused for {minutes} minute(s) — auto-resumes at {sensor.paused_until:%H:%M %Z}.')
        return redirect('sensor_detail', pk=pk)


class SensorCloneView(WriteRequiredMixin, View):
    """One-click duplicate of a sensor."""
    def post(self, request, pk):
        original = get_object_or_404(Sensor, pk=pk)
        original.pk = None
        original.name = f'{original.name[:90]} (clone)'
        original.last_checked = None
        original.last_response_time = None
        original.status = 'unknown'
        original.save()
        messages.success(request, f'Cloned to "{original.name}".')
        return redirect('sensor_edit', pk=original.pk)


# ---------- Maintenance Windows ----------

class MaintenanceWindowListView(LoginRequiredMixin, ListView):
    model = MaintenanceWindow
    template_name = 'monitoring/maintenance_list.html'
    context_object_name = 'windows'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        now = timezone.now()
        active, upcoming, past = [], [], []
        for w in ctx['windows']:
            if w.is_active(now):
                active.append(w)
            elif w.starts_at > now:
                upcoming.append(w)
            else:
                past.append(w)
        ctx.update({'active': active, 'upcoming': upcoming, 'past': past[:20]})
        return ctx


class MaintenanceWindowCreateView(AdminRequiredMixin, CreateView):
    model = MaintenanceWindow
    form_class = MaintenanceWindowForm
    template_name = 'monitoring/maintenance_form.html'
    success_url = reverse_lazy('maintenance_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, f'Maintenance window "{form.instance.title}" created.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = 'Schedule Maintenance Window'
        return ctx


class MaintenanceWindowUpdateView(AdminRequiredMixin, UpdateView):
    model = MaintenanceWindow
    form_class = MaintenanceWindowForm
    template_name = 'monitoring/maintenance_form.html'
    success_url = reverse_lazy('maintenance_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = f'Edit · {self.object.title}'
        return ctx


class MaintenanceWindowDeleteView(AdminRequiredMixin, DeleteView):
    model = MaintenanceWindow
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('maintenance_list')


# ---------- Audit Log ----------

class CustomCheckListView(AdminRequiredMixin, ListView):
    model = CustomCheck
    template_name = 'monitoring/customcheck_list.html'
    context_object_name = 'checks'


class CustomCheckCreateView(AdminRequiredMixin, CreateView):
    model = CustomCheck
    form_class = CustomCheckForm
    template_name = 'monitoring/customcheck_form.html'
    success_url = reverse_lazy('custom_check_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user if self.request.user.is_authenticated else None
        messages.success(self.request, f'Custom check "{form.instance.name}" saved.')
        return super().form_valid(form)

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx['form_title'] = 'New Custom Check'
        return ctx


class CustomCheckUpdateView(AdminRequiredMixin, UpdateView):
    model = CustomCheck
    form_class = CustomCheckForm
    template_name = 'monitoring/customcheck_form.html'
    success_url = reverse_lazy('custom_check_list')

    def form_valid(self, form):
        messages.success(self.request, f'Custom check "{form.instance.name}" updated.')
        return super().form_valid(form)

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx['form_title'] = f'Edit · {self.object.name}'
        return ctx


class CustomCheckDeleteView(AdminRequiredMixin, DeleteView):
    model = CustomCheck
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('custom_check_list')


class ReportScheduleListView(LoginRequiredMixin, View):
    template_name = 'monitoring/report_schedule_list.html'

    def get(self, request):
        schedules = ReportSchedule.objects.all()
        return render(request, self.template_name, {'schedules': schedules})

    def post(self, request):
        # Report schedules can email arbitrary recipients — admin only to mutate.
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for that action.')
            return redirect('report_schedule_list')
        action = request.POST.get('action')
        if action == 'create':
            sched = ReportSchedule.objects.create(
                name=(request.POST.get('name') or 'Status Digest').strip(),
                recipients=(request.POST.get('recipients') or '').strip(),
                frequency=request.POST.get('frequency', 'weekly'),
                fmt=request.POST.get('fmt', 'csv'),
                enabled=True,
            )
            sched.schedule_next()
            sched.save(update_fields=['next_run'])
            messages.success(request, f'Report "{sched.name}" scheduled.')
        elif action == 'toggle':
            try:
                s = ReportSchedule.objects.get(pk=request.POST.get('pk'))
                s.enabled = not s.enabled
                s.save(update_fields=['enabled'])
            except ReportSchedule.DoesNotExist:
                pass
        elif action == 'delete':
            ReportSchedule.objects.filter(pk=request.POST.get('pk')).delete()
            messages.success(request, 'Schedule deleted.')
        elif action == 'run_now':
            from .tasks import send_scheduled_reports
            try:
                s = ReportSchedule.objects.get(pk=request.POST.get('pk'))
                s.next_run = timezone.now()
                s.save(update_fields=['next_run'])
                send_scheduled_reports()
                messages.success(request, f'Report "{s.name}" delivered.')
            except ReportSchedule.DoesNotExist:
                pass
        return redirect('report_schedule_list')


class AuditLogView(LoginRequiredMixin, ListView):
    model = AuditEvent
    template_name = 'monitoring/audit_log.html'
    context_object_name = 'events'
    paginate_by = 100

    def get_queryset(self):
        qs = AuditEvent.objects.select_related('user').all()
        action = self.request.GET.get('action')
        otype  = self.request.GET.get('type')
        if action: qs = qs.filter(action=action)
        if otype:  qs = qs.filter(object_type=otype)
        return qs


class ExportSensorCSV(LoginRequiredMixin, View):
    """Export sensor results to CSV."""
    def get(self, request, pk):
        sensor = get_object_or_404(Sensor, pk=pk)
        results = sensor.results.all()

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{sensor.name}_results.csv"'

        import csv
        writer = csv.writer(response)
        writer.writerow(['Timestamp', 'Status', 'Response Time (ms)', 'Message'])
        for r in results:
            writer.writerow([r.timestamp.strftime('%Y-%m-%d %H:%M:%S'), r.status, r.response_time or '', r.message])
        return response


# ---------- Sensor Type editor ----------

class SensorTypeListView(LoginRequiredMixin, ListView):
    model = SensorType
    template_name = 'monitoring/sensortype_list.html'
    context_object_name = 'sensor_types'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from .utils import SENSOR_CHECKS
        from collections import Counter
        ctx['handler_count'] = len(SENSOR_CHECKS)
        # Annotate each type with the count of sensors using it
        usage = Counter(Sensor.objects.values_list('sensor_type', flat=True))
        for t in ctx['sensor_types']:
            t.usage_count = usage.get(t.code, 0)
        return ctx


class SensorTypeCreateView(LoginRequiredMixin, CreateView):
    model = SensorType
    form_class = SensorTypeForm
    template_name = 'monitoring/sensortype_form.html'
    success_url = reverse_lazy('sensor_type_list')

    def form_valid(self, form):
        # Custom-created types are never marked builtin
        form.instance.is_builtin = False
        messages.success(self.request, f'Sensor type "{form.instance.label}" created.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = 'Add Sensor Type'
        return ctx


class SensorTypeUpdateView(LoginRequiredMixin, UpdateView):
    model = SensorType
    form_class = SensorTypeForm
    template_name = 'monitoring/sensortype_form.html'
    success_url = reverse_lazy('sensor_type_list')

    def form_valid(self, form):
        messages.success(self.request, f'Sensor type "{form.instance.label}" updated.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = f'Edit · {self.object.label}'
        return ctx


class SensorTypeDeleteView(LoginRequiredMixin, DeleteView):
    model = SensorType
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('sensor_type_list')

    def form_valid(self, form):
        if self.object.is_builtin:
            messages.error(self.request, f'"{self.object.label}" is built-in and cannot be deleted.')
            return redirect('sensor_type_list')
        # Block deletion if any sensor is using it
        from .models import Sensor
        in_use = Sensor.objects.filter(sensor_type=self.object.code).count()
        if in_use:
            messages.error(self.request, f'"{self.object.label}" is in use by {in_use} sensor(s). Reassign them first.')
            return redirect('sensor_type_list')
        messages.success(self.request, f'Sensor type "{self.object.label}" deleted.')
        return super().form_valid(form)


class AutomationView(LoginRequiredMixin, View):
    """Discovery & Automation center."""
    template_name = 'monitoring/automation.html'

    def get(self, request):
        return render(request, self.template_name, self._context())

    def post(self, request):
        # All mutating actions on Automation are admin-only — they enqueue scans,
        # toggle global policies, or auto-create devices.
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for that action.')
            return redirect('automation')
        action = request.POST.get('action')
        if action == 'scan':
            ip_range = (request.POST.get('ip_range') or '').strip()
            method   = request.POST.get('method') or 'icmp'
            if not ip_range:
                messages.warning(request, 'Provide an IP range, CIDR or list to scan.')
            else:
                tid = queue_discovery_scan(ip_range, method)
                messages.success(request, f'Discovery scan queued (task {tid[:8]}…). Results will appear in the log.')
            return redirect('automation')

        if action == 'toggle_master':
            s = AutomationSetting.current()
            s.auto_restart_master = not s.auto_restart_master
            s.save()
            return redirect('automation')

        if action == 'toggle_rule':
            try:
                rule = AutoRestartRule.objects.get(pk=request.POST.get('rule_id'))
                rule.enabled = not rule.enabled
                rule.save()
            except (AutoRestartRule.DoesNotExist, ValueError, TypeError):
                pass
            return redirect('automation')

        if action == 'add_rule':
            name = (request.POST.get('rule_name') or '').strip()
            desc = (request.POST.get('rule_desc') or '').strip()
            if name:
                AutoRestartRule.objects.create(name=name, description=desc, enabled=True, is_builtin=False)
                messages.success(request, f'Rule "{name}" added.')
            return redirect('automation')

        if action == 'delete_rule':
            try:
                AutoRestartRule.objects.filter(pk=request.POST.get('rule_id'), is_builtin=False).delete()
            except (ValueError, TypeError):
                pass
            return redirect('automation')

        if action == 'provision':
            try:
                ev = DiscoveryEvent.objects.get(pk=request.POST.get('event_id'))
                from devices.models import Device, DeviceGroup
                grp, _ = DeviceGroup.objects.get_or_create(
                    name='Discovered',
                    defaults={'description': 'Devices auto-imported from Discovery'},
                )
                device, created = Device.objects.update_or_create(
                    name=ev.identity or f'host-{ev.ip}',
                    defaults={'address': ev.ip, 'device_type': 'server', 'group': grp},
                )
                ev.status = 'provisioned'
                ev.device = device
                ev.save()
                messages.success(request, f'{device.name} provisioned into "Discovered".')
            except DiscoveryEvent.DoesNotExist:
                messages.error(request, 'Event not found.')
            return redirect('automation')

        return redirect('automation')

    def _context(self):
        # Recent discovery events
        events = DiscoveryEvent.objects.select_related('device').all()[:25]
        # Auto-restart rules
        rules = list(AutoRestartRule.objects.all())
        master = AutomationSetting.current()
        # Core health metrics — derive from real data
        health = self._compute_health()
        # Automation efficiency = sensors with a result in last hour / total active sensors
        active_total = Sensor.objects.filter(is_active=True).count()
        from datetime import timedelta as _td
        cutoff = timezone.now() - _td(hours=1)
        recent_active = Sensor.objects.filter(is_active=True, last_checked__gte=cutoff).count()
        eff_pct = round((recent_active / active_total) * 100, 1) if active_total else 0.0

        return {
            'events': events,
            'rules': rules,
            'auto_master': master.auto_restart_master,
            'throttle_pps': master.discovery_throttle_pps,
            'health': health,
            'efficiency_pct': eff_pct,
        }

    @staticmethod
    def _compute_health():
        """Live-ish core health tiles: API engine RT, DB cluster, queue depth, disk I/O."""
        import time as _time
        from django.db import connection
        from monitoring.models import SensorResult

        # API Engine — measure time to fetch one row from DB (proxies app responsiveness)
        t0 = _time.time()
        try:
            SensorResult.objects.values('id').first()
            api_rt = (_time.time() - t0) * 1000
            api_status, api_value = ('up', f'{api_rt:.2f} ms')
        except Exception:
            api_status, api_value = ('down', 'Unreachable')

        # DB Cluster — execute SELECT 1
        try:
            with connection.cursor() as c:
                c.execute('SELECT 1')
                c.fetchone()
            db_status, db_value = ('up', 'Healthy')
        except Exception:
            db_status, db_value = ('down', 'Down')

        # Queue Load — pending django-q tasks in OrmQ
        try:
            from django_q.models import OrmQ
            qsize = OrmQ.objects.count()
            qpct  = min(100, qsize * 10)  # arbitrary mapping for the bar
            q_status = 'down' if qsize > 200 else 'warning' if qsize > 50 else 'up'
            q_value  = f'{qsize} jobs'
        except Exception:
            qsize, qpct, q_status, q_value = 0, 0, 'up', '0 jobs'

        # Disk I/O — psutil if installed, else simulated
        try:
            import psutil  # type: ignore
            io = psutil.disk_io_counters()
            mb = (io.read_bytes + io.write_bytes) / (1024 * 1024)
            disk_status = 'up'
            disk_value  = 'Low' if mb < 1024 * 100 else 'High'
        except Exception:
            import random as _r
            v = _r.uniform(5, 30)
            disk_status, disk_value = 'up', 'Low' if v < 25 else 'High'

        return [
            {'label': 'API Engine', 'value': api_value, 'status': api_status, 'pct': 80},
            {'label': 'DB Cluster', 'value': db_value,  'status': db_status,  'pct': 100},
            {'label': 'Queue Load', 'value': q_value,   'status': q_status,   'pct': qpct},
            {'label': 'Disk I/O',   'value': disk_value,'status': disk_status,'pct': 25},
        ]


class SensorTypeBulkDeleteView(LoginRequiredMixin, View):
    """Admin-only multi-delete for sensor types."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for bulk delete.')
            return redirect('sensor_type_list')
        return super().dispatch(request, *args, **kwargs)

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'No sensor types selected.')
            return redirect('sensor_type_list')

        types = list(SensorType.objects.filter(pk__in=ids))
        deleted, skipped_builtin, skipped_in_use = [], [], []
        for t in types:
            if t.is_builtin:
                skipped_builtin.append(t.label)
                continue
            in_use = Sensor.objects.filter(sensor_type=t.code).count()
            if in_use:
                skipped_in_use.append(f'{t.label} ({in_use} in use)')
                continue
            t.delete()
            deleted.append(t.label)

        if deleted:
            preview = ', '.join(deleted[:5]) + (' …' if len(deleted) > 5 else '')
            messages.success(request, f'Deleted {len(deleted)} sensor type(s): {preview}')
        if skipped_builtin:
            messages.warning(request, f'Skipped {len(skipped_builtin)} built-in type(s) — built-ins cannot be deleted.')
        if skipped_in_use:
            preview = ', '.join(skipped_in_use[:5]) + (' …' if len(skipped_in_use) > 5 else '')
            messages.warning(request, f'Skipped {len(skipped_in_use)} type(s) in use: {preview}')
        if not (deleted or skipped_builtin or skipped_in_use):
            messages.warning(request, 'Nothing to delete.')
        return redirect('sensor_type_list')
