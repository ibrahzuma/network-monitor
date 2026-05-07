from rest_framework import serializers

from devices.models import Device, DeviceGroup
from monitoring.models import Sensor, SensorResult, SensorType, MaintenanceWindow
from alerts.models import AlertLog


class DeviceGroupSerializer(serializers.ModelSerializer):
    device_count = serializers.IntegerField(source='devices.count', read_only=True)

    class Meta:
        model = DeviceGroup
        fields = ['id', 'name', 'description', 'device_count']


class DeviceSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source='group.name', read_only=True)
    sensor_count = serializers.IntegerField(source='sensors.count', read_only=True)

    class Meta:
        model = Device
        fields = ['id', 'name', 'address', 'device_type', 'group', 'group_name',
                  'depends_on', 'sensor_count', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']


class SensorTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = SensorType
        fields = ['id', 'code', 'label', 'category', 'default_port', 'check_handler',
                  'is_builtin', 'description']


class SensorSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source='device.name', read_only=True)
    type_label = serializers.CharField(read_only=True)
    is_paused = serializers.BooleanField(read_only=True)

    class Meta:
        model = Sensor
        fields = ['id', 'name', 'device', 'device_name', 'sensor_type', 'type_label',
                  'port', 'frequency', 'status', 'last_checked', 'last_response_time',
                  'is_active', 'is_paused', 'paused_until',
                  'use_custom_thresholds', 'warning_threshold', 'down_threshold', 'threshold_direction']


class SensorResultSerializer(serializers.ModelSerializer):
    sensor_name = serializers.CharField(source='sensor.name', read_only=True)
    device_name = serializers.CharField(source='sensor.device.name', read_only=True)

    class Meta:
        model = SensorResult
        fields = ['id', 'sensor', 'sensor_name', 'device_name', 'timestamp',
                  'response_time', 'status', 'message']


class AlertLogSerializer(serializers.ModelSerializer):
    sensor_name = serializers.CharField(source='sensor.name', read_only=True)
    device_name = serializers.CharField(source='sensor.device.name', read_only=True)

    class Meta:
        model = AlertLog
        fields = ['id', 'sensor', 'sensor_name', 'device_name', 'message',
                  'timestamp', 'is_resolved', 'resolved_at']


class MaintenanceWindowSerializer(serializers.ModelSerializer):
    is_active = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceWindow
        fields = ['id', 'title', 'reason', 'starts_at', 'ends_at', 'device', 'sensor',
                  'suppress_checks', 'is_active', 'created_at']
        read_only_fields = ['created_at']

    def get_is_active(self, obj):
        return obj.is_active()
