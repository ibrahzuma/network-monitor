import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('devices', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Sensor',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('sensor_type', models.CharField(choices=[('ping', 'Ping (ICMP)'), ('http', 'HTTP Status'), ('cpu', 'CPU Usage (Simulated)')], max_length=10)),
                ('name', models.CharField(max_length=100)),
                ('status', models.CharField(choices=[('up', 'Up'), ('down', 'Down'), ('warning', 'Warning'), ('unknown', 'Unknown')], default='unknown', max_length=10)),
                ('frequency', models.PositiveIntegerField(default=60, help_text='Check frequency in seconds')),
                ('last_checked', models.DateTimeField(blank=True, null=True)),
                ('last_response_time', models.FloatField(blank=True, help_text='Response time in ms', null=True)),
                ('is_active', models.BooleanField(default=True)),
                ('device', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sensors', to='devices.device')),
            ],
        ),
        migrations.CreateModel(
            name='SensorResult',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('response_time', models.FloatField(blank=True, null=True)),
                ('status', models.CharField(choices=[('up', 'Up'), ('down', 'Down'), ('warning', 'Warning'), ('unknown', 'Unknown')], max_length=10)),
                ('message', models.TextField(blank=True, null=True)),
                ('sensor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='results', to='monitoring.sensor')),
            ],
            options={
                'ordering': ['-timestamp'],
            },
        ),
    ]
