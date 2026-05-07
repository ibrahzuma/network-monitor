from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User
from devices.models import Device, DeviceGroup
from monitoring.models import Sensor, SensorResult
from alerts.models import AlertLog


class UserModelTest(TestCase):
    def test_create_admin_user(self):
        user = User.objects.create_user(username='admin1', password='testpass123', role='admin')
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_admin())

    def test_create_standard_user(self):
        user = User.objects.create_user(username='user1', password='testpass123', role='standard')
        self.assertEqual(user.role, 'standard')
        self.assertFalse(user.is_admin())


class DeviceModelTest(TestCase):
    def setUp(self):
        self.group = DeviceGroup.objects.create(name='Test Group', description='Test')
        self.device = Device.objects.create(
            name='Test Server', address='192.168.1.1',
            device_type='server', group=self.group
        )

    def test_device_creation(self):
        self.assertEqual(str(self.device), 'Test Server (192.168.1.1)')

    def test_group_has_devices(self):
        self.assertEqual(self.group.devices.count(), 1)


class SensorModelTest(TestCase):
    def setUp(self):
        self.group = DeviceGroup.objects.create(name='Test Group')
        self.device = Device.objects.create(
            name='Test Server', address='192.168.1.1',
            device_type='server', group=self.group
        )
        self.sensor = Sensor.objects.create(
            device=self.device, sensor_type='ping',
            name='Ping Test', frequency=60
        )

    def test_sensor_creation(self):
        self.assertEqual(self.sensor.status, 'unknown')
        self.assertIsNone(self.sensor.last_checked)

    def test_sensor_result_creation(self):
        result = SensorResult.objects.create(
            sensor=self.sensor, status='up',
            response_time=15.5, message='Ping successful'
        )
        self.assertEqual(result.status, 'up')
        self.assertEqual(self.sensor.results.count(), 1)


class AlertModelTest(TestCase):
    def setUp(self):
        self.group = DeviceGroup.objects.create(name='Test Group')
        self.device = Device.objects.create(
            name='Test Server', address='192.168.1.1',
            device_type='server', group=self.group
        )
        self.sensor = Sensor.objects.create(
            device=self.device, sensor_type='ping',
            name='Ping Test', frequency=60
        )

    def test_alert_creation(self):
        alert = AlertLog.objects.create(
            sensor=self.sensor,
            message='Sensor is down!'
        )
        self.assertFalse(alert.is_resolved)


class ViewAccessTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass123')

    def test_login_page_loads(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_accessible_when_logged_in(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_device_list_requires_login(self):
        response = self.client.get(reverse('device_list'))
        self.assertEqual(response.status_code, 302)

    def test_device_list_accessible_when_logged_in(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('device_list'))
        self.assertEqual(response.status_code, 200)

    def test_sensor_list_accessible_when_logged_in(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('sensor_list'))
        self.assertEqual(response.status_code, 200)

    def test_alert_list_accessible_when_logged_in(self):
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('alert_list'))
        self.assertEqual(response.status_code, 200)


class SensorCheckTest(TestCase):
    """Test sensor check utilities (mocked)."""
    def test_ping_check_import(self):
        from monitoring.utils import check_ping, check_http, check_cpu_simulated
        # Test CPU simulated always returns a result
        status, usage, msg = check_cpu_simulated()
        self.assertIn(status, ['up', 'warning', 'down'])
        self.assertIsNotNone(usage)
        self.assertIn('CPU Usage', msg)
