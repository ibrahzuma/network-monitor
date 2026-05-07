from datetime import timedelta
from django.views import View
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.shortcuts import render, redirect
from django.contrib import messages
from django.utils import timezone
from .models import Device, DeviceGroup
from .forms import DeviceForm, DeviceGroupForm
from accounts.mixins import WriteRequiredMixin


# Units used by the explorer's "Last Value" column
_PCT_TYPES   = {'cpu', 'memory', 'disk', 'humidity', 'battery', 'error_rate'}
_DEG_TYPES   = {'temperature'}
_COUNT_TYPES = {'processes', 'queue_depth'}
_MBPS_TYPES  = {'network_io'}
_DAYS_TYPES  = {'uptime'}
_LOAD_TYPES  = {'load'}


def _format_value(sensor_type, val):
    if val is None:
        return '—'
    if sensor_type in _PCT_TYPES:   return f'{val:.1f}%'
    if sensor_type in _DEG_TYPES:   return f'{val:.1f}°C'
    if sensor_type in _COUNT_TYPES: return f'{int(val)}'
    if sensor_type in _MBPS_TYPES:  return f'{val:.0f} Mbps'
    if sensor_type in _DAYS_TYPES:  return f'{val:.1f}d'
    if sensor_type in _LOAD_TYPES:  return f'{val/100:.2f}'
    return f'{val:.0f} ms'


def _sparkline(values, width=100, height=20):
    """Return SVG polyline points string from a list of numeric values."""
    if not values:
        return ''
    if len(values) == 1:
        return f'0,{height/2:.1f} {width},{height/2:.1f}'
    mn, mx = min(values), max(values)
    rng = (mx - mn) or 1
    step = width / (len(values) - 1)
    pts = [f'{i*step:.1f},{height - ((v-mn)/rng)*height:.1f}' for i, v in enumerate(values)]
    return ' '.join(pts)


class DeviceListView(LoginRequiredMixin, View):
    """Tree-explorer view: groups + devices on the left, selected device's sensors on the right."""

    def get(self, request):
        groups = list(DeviceGroup.objects.prefetch_related('devices__sensors').all())

        # Compute worst-case status per device for tree dot colours
        for g in groups:
            for d in g.devices.all():
                statuses = {s.status for s in d.sensors.all()}
                if 'down' in statuses:        d.tree_status = 'down'
                elif 'warning' in statuses:   d.tree_status = 'warning'
                elif statuses == {'up'}:      d.tree_status = 'up'
                else:                         d.tree_status = 'unknown'

        # Pick selected device — explicit ?device=N, else first device with sensors
        selected_id = request.GET.get('device')
        selected = None
        if selected_id:
            try:
                selected = Device.objects.prefetch_related('sensors__results').get(pk=selected_id)
            except (Device.DoesNotExist, ValueError):
                pass
        if not selected:
            for g in groups:
                for d in g.devices.all():
                    selected = d
                    break
                if selected:
                    break

        # Sensor rows + sparkline + uptime% for the selected device
        sensor_rows = []
        if selected:
            cutoff = timezone.now() - timedelta(hours=24)
            for s in selected.sensors.all():
                results = list(s.results.all()[:24])
                trend = [r.response_time for r in reversed(results) if r.response_time is not None]
                day_qs = s.results.filter(timestamp__gte=cutoff)
                total = day_qs.count()
                ups = day_qs.filter(status='up').count()
                uptime_pct = round(ups / total * 100, 1) if total else 0.0
                sensor_rows.append({
                    'sensor': s,
                    'value_label': _format_value(s.sensor_type, s.last_response_time),
                    'sparkline': _sparkline(trend),
                    'uptime_pct': uptime_pct,
                })

        # Header status pills (whole network)
        from monitoring.models import Sensor
        totals = {
            'up':      Sensor.objects.filter(status='up').count(),
            'down':    Sensor.objects.filter(status='down').count(),
            'warning': Sensor.objects.filter(status='warning').count(),
        }

        return render(request, 'devices/device_list.html', {
            'groups': groups,
            'selected_device': selected,
            'sensor_rows': sensor_rows,
            'totals': totals,
        })


class DeviceDetailView(LoginRequiredMixin, DetailView):
    model = Device
    template_name = 'devices/device_detail.html'
    context_object_name = 'device'


_DEVICE_TYPE_ICON = {
    'router': 'router',
    'switch': 'lan',
    'workstation': 'desktop_windows',
    'server': 'dns',
    'other': 'device_hub',
}


def _worst_status(sensors):
    statuses = {s.status for s in sensors}
    if 'down' in statuses: return 'down'
    if 'warning' in statuses: return 'warning'
    if statuses == {'up'}: return 'up'
    return 'unknown'


class TopologyView(LoginRequiredMixin, View):
    """Live topology map: Core -> Groups -> Devices."""

    DEVICES_PER_GROUP = 6  # cap visible devices per group for readability

    def get(self, request):
        groups = list(DeviceGroup.objects.prefetch_related('devices__sensors').all())
        selected_pk = request.GET.get('device')
        try:
            selected_pk = int(selected_pk) if selected_pk else None
        except (TypeError, ValueError):
            selected_pk = None

        # Layout
        VB_W, VB_H = 1400, 820
        CORE = {'id': 'core', 'label': 'NM-CORE', 'x': VB_W // 2 - 30, 'y': 30, 'icon': 'hub'}
        GROUP_Y = 280
        DEV_Y0 = 500
        node_w = node_h = 60
        nodes, edges = [], []

        # Compute group status + worst-of-all → core status
        core_status = 'up'
        spacing = (VB_W - 100) / max(len(groups), 1)
        edge_status_to_color = {'up': '#4edea3', 'warning': '#ffb95f', 'down': '#ffb4ab', 'unknown': '#8c909f'}

        for i, g in enumerate(groups):
            gx = int(50 + (i + 0.5) * spacing - node_w / 2)
            gy = GROUP_Y

            # Group status = worst of its devices' worst statuses
            dev_statuses = []
            for d in g.devices.all():
                dev_statuses.append(_worst_status(list(d.sensors.all())))
            if 'down' in dev_statuses: gstatus = 'down'
            elif 'warning' in dev_statuses: gstatus = 'warning'
            elif dev_statuses and all(s == 'up' for s in dev_statuses): gstatus = 'up'
            else: gstatus = 'unknown'

            nodes.append({
                'id': f'g-{g.pk}', 'pk': None,
                'label': g.name[:14], 'x': gx, 'y': gy,
                'icon': 'router', 'status': gstatus,
                'is_group': True, 'tooltip': f'{g.name} · {g.devices.count()} device(s) · {gstatus.upper()}',
            })
            edges.append({
                'id': f'e-core-g{g.pk}',
                'x1': CORE['x'] + node_w // 2, 'y1': CORE['y'] + node_h,
                'x2': gx + node_w // 2,        'y2': gy,
                'status': gstatus, 'color': edge_status_to_color[gstatus],
            })

            if gstatus == 'down': core_status = 'down'
            elif gstatus == 'warning' and core_status != 'down': core_status = 'warning'

            # Devices under this group (cluster below the group)
            devices_to_show = list(g.devices.all()[:self.DEVICES_PER_GROUP])
            for j, d in enumerate(devices_to_show):
                col = j % 2
                row = j // 2
                dx = gx + (col * 80) - 40   # 2 cols ±40 of group center
                dy = DEV_Y0 + row * 90
                dstatus = _worst_status(list(d.sensors.all()))
                is_sel = (selected_pk == d.pk)

                nodes.append({
                    'id': f'd-{d.pk}', 'pk': d.pk,
                    'label': d.name[:12], 'x': dx, 'y': dy,
                    'icon': _DEVICE_TYPE_ICON.get(d.device_type, 'dns'),
                    'status': dstatus, 'is_selected': is_sel,
                    'is_group': False,
                    'tooltip': f'{d.name} · {d.address} · {dstatus.upper()}',
                })
                edges.append({
                    'id': f'e-g{g.pk}-d{d.pk}',
                    'x1': gx + node_w // 2, 'y1': gy + node_h,
                    'x2': dx + node_w // 2, 'y2': dy,
                    'status': dstatus,
                    'color': '#3b82f6' if is_sel else edge_status_to_color[dstatus],
                    'dashed': dstatus == 'down',
                    'is_selected': is_sel,
                    'width': 4 if is_sel else 2,
                })

        nodes.insert(0, dict(CORE, status=core_status, is_group=False, is_selected=False, tooltip=f'Core · {core_status.upper()}'))

        # Selected device details
        selected_device = None
        latency_bars = []
        sparkline_current_ms = None
        dependency_rows = []
        bw_tx = bw_rx = None
        if selected_pk:
            try:
                selected_device = Device.objects.prefetch_related('sensors__results').get(pk=selected_pk)
            except Device.DoesNotExist:
                selected_device = None
        if selected_device:
            # Critical Dependencies = the device's sensors
            for s in selected_device.sensors.all():
                state_label = {'up': 'OK', 'down': 'ERROR', 'warning': 'WARN', 'unknown': '—'}.get(s.status, '—')
                state_color = {'up': 'secondary', 'down': 'error', 'warning': 'tertiary', 'unknown': 'outline'}.get(s.status, 'outline')
                dependency_rows.append({
                    'name': s.name,
                    'state_label': state_label,
                    'state_color': state_color,
                    'rt': s.last_response_time,
                })

            # 12-bucket 24h latency sparkline
            cutoff = timezone.now() - timedelta(hours=24)
            now = timezone.now()
            buckets = []
            from monitoring.models import SensorResult
            results_qs = SensorResult.objects.filter(sensor__device=selected_device, timestamp__gte=cutoff).exclude(response_time__isnull=True)
            for k in range(11, -1, -1):
                bucket_start = now - timedelta(hours=2 * (k + 1))
                bucket_end   = now - timedelta(hours=2 * k)
                vals = list(results_qs.filter(timestamp__gte=bucket_start, timestamp__lt=bucket_end).values_list('response_time', flat=True))
                buckets.append(sum(vals) / len(vals) if vals else 0)
            mx = max(buckets) or 1
            latency_bars = [{'pct': max(5, round(v / mx * 100)), 'is_peak': v == mx and v > 0} for v in buckets]
            # Current latency = most recent result on any of this device's sensors
            last = results_qs.order_by('-timestamp').first()
            sparkline_current_ms = last.response_time if last else None

            # Simulated TX/RX bandwidth from avg response times (just illustrative)
            avg = sum(b for b in buckets if b) / max(1, sum(1 for b in buckets if b))
            bw_tx = max(50, 1000 - avg) if avg else None
            bw_rx = max(80, 1500 - avg) if avg else None

        # Aggregate badge counts (for legend / header)
        from monitoring.models import Sensor
        active_alerts_count = 0
        try:
            from alerts.models import AlertLog
            active_alerts_count = AlertLog.objects.filter(is_resolved=False).count()
        except Exception:
            pass

        return render(request, 'devices/topology.html', {
            'nodes': nodes,
            'edges': edges,
            'vb_w': VB_W, 'vb_h': VB_H,
            'selected_device': selected_device,
            'dependency_rows': dependency_rows,
            'latency_bars': latency_bars,
            'sparkline_current_ms': sparkline_current_ms,
            'bw_tx': round(bw_tx, 0) if bw_tx else None,
            'bw_rx': round(bw_rx, 0) if bw_rx else None,
            'core_status': core_status,
            'active_alerts_count': active_alerts_count,
            'total_groups': len(groups),
            'total_devices_in_view': sum(min(g.devices.count(), self.DEVICES_PER_GROUP) for g in groups),
        })


class GeoMapView(LoginRequiredMixin, View):
    """World map of devices with status-colored markers."""
    def get(self, request):
        markers = []
        all_with_geo = Device.objects.exclude(latitude__isnull=True).exclude(longitude__isnull=True).prefetch_related('sensors')
        for d in all_with_geo:
            statuses = {s.status for s in d.sensors.all()}
            if 'down' in statuses: status = 'down'
            elif 'warning' in statuses: status = 'warning'
            elif statuses == {'up'}: status = 'up'
            else: status = 'unknown'
            markers.append({
                'id': d.pk, 'name': d.name, 'address': d.address,
                'group': d.group.name, 'lat': d.latitude, 'lng': d.longitude,
                'status': status, 'sensor_count': len(statuses) if statuses else 0,
                'detail_url': f'/devices/{d.pk}/',
            })
        from monitoring.models import Sensor
        totals = {
            'placed': len(markers),
            'unplaced': Device.objects.filter(latitude__isnull=True).count(),
            'up':      Sensor.objects.filter(status='up').count(),
            'down':    Sensor.objects.filter(status='down').count(),
            'warning': Sensor.objects.filter(status='warning').count(),
        }
        # markers is rendered via {% json_script %} in the template, which
        # safely encodes user-controlled device names as JSON without XSS risk.
        return render(request, 'devices/geo_map.html', {
            'markers': markers,
            'totals': totals,
        })


class DeviceCloneView(WriteRequiredMixin, View):
    """One-click duplicate of a device + all its sensors."""
    def post(self, request, pk):
        original = Device.objects.prefetch_related('sensors').get(pk=pk)
        sensors = list(original.sensors.all())
        original.pk = None
        original.name = f'{original.name[:90]} (clone)'
        original.save()
        for s in sensors:
            s.pk = None
            s.device = original
            s.last_checked = None
            s.last_response_time = None
            s.status = 'unknown'
            s.save()
        messages.success(request, f'Cloned to "{original.name}" with {len(sensors)} sensor(s).')
        return redirect('device_detail', pk=original.pk)


class DeviceBulkDeleteView(LoginRequiredMixin, View):
    """Admin-only multi-delete for devices. Cascades to sensors, results, alerts."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for bulk delete.')
            return redirect('device_list')
        return super().dispatch(request, *args, **kwargs)

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'No devices selected.')
            return redirect('device_list')

        from monitoring.models import Sensor
        qs = Device.objects.filter(pk__in=ids)
        names = list(qs.values_list('name', flat=True))
        sensor_count = Sensor.objects.filter(device__in=qs).count()
        count = len(names)
        qs.delete()
        preview = ', '.join(names[:5]) + (' …' if count > 5 else '')
        messages.success(
            request,
            f'Deleted {count} device(s) (cascaded {sensor_count} sensor{"" if sensor_count == 1 else "s"}){": " + preview if count else ""}.'
        )
        return redirect('device_list')


class DeviceCreateView(WriteRequiredMixin, CreateView):
    model = Device
    form_class = DeviceForm
    template_name = 'devices/device_form.html'
    success_url = reverse_lazy('device_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = 'Add Device'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'Device created successfully.')
        return super().form_valid(form)


class DeviceUpdateView(WriteRequiredMixin, UpdateView):
    model = Device
    form_class = DeviceForm
    template_name = 'devices/device_form.html'
    success_url = reverse_lazy('device_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = f'Edit {self.object.name}'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'Device updated successfully.')
        return super().form_valid(form)


class DeviceDeleteView(WriteRequiredMixin, DeleteView):
    model = Device
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('device_list')

    def form_valid(self, form):
        messages.success(self.request, 'Device deleted.')
        return super().form_valid(form)


# --- Device Group Views ---

class DeviceGroupCreateView(WriteRequiredMixin, CreateView):
    model = DeviceGroup
    form_class = DeviceGroupForm
    template_name = 'devices/device_form.html'
    success_url = reverse_lazy('device_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = 'Create Device Group'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'Group created successfully.')
        return super().form_valid(form)


class DeviceGroupUpdateView(WriteRequiredMixin, UpdateView):
    model = DeviceGroup
    form_class = DeviceGroupForm
    template_name = 'devices/device_form.html'
    success_url = reverse_lazy('device_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form_title'] = f'Edit Group: {self.object.name}'
        return ctx


class DeviceGroupDeleteView(WriteRequiredMixin, DeleteView):
    model = DeviceGroup
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('device_list')
