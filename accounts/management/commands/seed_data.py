"""
Management command to populate sample data for development/testing.
Usage: python manage.py seed_data
"""
from django.core.management.base import BaseCommand
from accounts.models import User
from devices.models import Device, DeviceGroup
from monitoring.models import Sensor


class Command(BaseCommand):
    help = 'Populate database with sample data for development'

    def handle(self, *args, **kwargs):
        self.stdout.write('Seeding database...')

        # Create users
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser(
                username='admin', password='admin123',
                email='admin@netmonitor.local', role='admin'
            )
            self.stdout.write(self.style.SUCCESS('  Created admin user (admin/admin123)'))

        if not User.objects.filter(username='operator').exists():
            User.objects.create_user(
                username='operator', password='operator123',
                email='operator@netmonitor.local', role='standard'
            )
            self.stdout.write(self.style.SUCCESS('  Created standard user (operator/operator123)'))

        # Create device groups
        prod_group, _ = DeviceGroup.objects.get_or_create(
            name='Production Servers',
            defaults={'description': 'Production infrastructure'}
        )
        network_group, _ = DeviceGroup.objects.get_or_create(
            name='Network Equipment',
            defaults={'description': 'Routers, switches, and firewalls'}
        )
        dev_group, _ = DeviceGroup.objects.get_or_create(
            name='Development',
            defaults={'description': 'Development and staging servers'}
        )
        self.stdout.write(self.style.SUCCESS('  Created device groups'))

        # Create devices
        devices_data = [
            {'name': 'Web Server 01', 'address': '8.8.8.8', 'device_type': 'server', 'group': prod_group},
            {'name': 'Web Server 02', 'address': '1.1.1.1', 'device_type': 'server', 'group': prod_group},
            {'name': 'Database Server', 'address': '127.0.0.1', 'device_type': 'server', 'group': prod_group},
            {'name': 'Core Router', 'address': '192.168.1.1', 'device_type': 'router', 'group': network_group},
            {'name': 'Main Switch', 'address': '192.168.1.2', 'device_type': 'switch', 'group': network_group},
            {'name': 'Dev Server', 'address': 'localhost', 'device_type': 'server', 'group': dev_group},
        ]

        for d in devices_data:
            device, created = Device.objects.get_or_create(
                name=d['name'],
                defaults={'address': d['address'], 'device_type': d['device_type'], 'group': d['group']}
            )
            if created:
                self.stdout.write(f'  Created device: {device.name}')

        # Create sensors
        all_devices = Device.objects.all()
        for device in all_devices:
            # Add a Ping sensor to every device
            Sensor.objects.get_or_create(
                device=device, sensor_type='ping',
                defaults={'name': f'{device.name} - Ping', 'frequency': 60}
            )

        # Add HTTP sensors to web servers
        for device in Device.objects.filter(name__icontains='Web Server'):
            Sensor.objects.get_or_create(
                device=device, sensor_type='http',
                defaults={'name': f'{device.name} - HTTP Check', 'frequency': 120}
            )

        # Add CPU sensors to all servers
        for device in Device.objects.filter(device_type='server'):
            Sensor.objects.get_or_create(
                device=device, sensor_type='cpu',
                defaults={'name': f'{device.name} - CPU Usage', 'frequency': 300}
            )

        total_sensors = Sensor.objects.count()
        self.stdout.write(self.style.SUCCESS(f'  Created {total_sensors} sensors total'))
        self.stdout.write(self.style.SUCCESS('\nSeeding complete! Login with admin/admin123'))
