from rest_framework import viewsets, mixins, filters, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated


class IsAdminOrReadOnly(permissions.BasePermission):
    """Read for any authenticated user; write only for admin role / superuser."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, 'is_admin', lambda: False)()


class IsWriteOrReadOnly(permissions.BasePermission):
    """Read for any authenticated user; write for admin or standard role
    (i.e. anyone who is not a viewer)."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, 'can_write', lambda: False)()

from devices.models import Device, DeviceGroup
from monitoring.models import Sensor, SensorResult, SensorType, MaintenanceWindow
from alerts.models import AlertLog

from .serializers import (
    DeviceSerializer, DeviceGroupSerializer,
    SensorSerializer, SensorResultSerializer, SensorTypeSerializer,
    AlertLogSerializer, MaintenanceWindowSerializer,
)


class DeviceGroupViewSet(viewsets.ModelViewSet):
    queryset = DeviceGroup.objects.all()
    serializer_class = DeviceGroupSerializer
    permission_classes = [IsAdminOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']


class DeviceViewSet(viewsets.ModelViewSet):
    queryset = Device.objects.select_related('group').all()
    serializer_class = DeviceSerializer
    permission_classes = [IsWriteOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'address']
    ordering_fields = ['name', 'created_at']

    @action(detail=True, methods=['get'])
    def sensors(self, request, pk=None):
        device = self.get_object()
        return Response(SensorSerializer(device.sensors.all(), many=True).data)


class SensorViewSet(viewsets.ModelViewSet):
    queryset = Sensor.objects.select_related('device').all()
    serializer_class = SensorSerializer
    permission_classes = [IsWriteOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'device__name', 'sensor_type']
    ordering_fields = ['name', 'last_checked', 'status']

    def get_queryset(self):
        qs = super().get_queryset()
        status_q = self.request.query_params.get('status')
        if status_q:
            qs = qs.filter(status=status_q)
        return qs

    @action(detail=True, methods=['get'])
    def results(self, request, pk=None):
        sensor = self.get_object()
        results = sensor.results.all()[:100]
        return Response(SensorResultSerializer(results, many=True).data)

    @action(detail=True, methods=['post'])
    def run_check(self, request, pk=None):
        from monitoring.tasks import run_sensor_check
        run_sensor_check(int(pk))
        sensor = self.get_object()
        return Response(SensorSerializer(sensor).data)


class SensorTypeViewSet(viewsets.ModelViewSet):
    queryset = SensorType.objects.all()
    serializer_class = SensorTypeSerializer
    permission_classes = [IsAdminOrReadOnly]


class SensorResultViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = SensorResult.objects.select_related('sensor', 'sensor__device').all()
    serializer_class = SensorResultSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        sensor_id = self.request.query_params.get('sensor')
        if sensor_id:
            qs = qs.filter(sensor_id=sensor_id)
        return qs[:500]


class AlertLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = AlertLog.objects.select_related('sensor', 'sensor__device').all()
    serializer_class = AlertLogSerializer
    permission_classes = [IsWriteOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get('active') in ('1', 'true'):
            qs = qs.filter(is_resolved=False)
        return qs


class MaintenanceWindowViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceWindow.objects.all()
    serializer_class = MaintenanceWindowSerializer
    permission_classes = [IsAdminOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user if self.request.user.is_authenticated else None)
