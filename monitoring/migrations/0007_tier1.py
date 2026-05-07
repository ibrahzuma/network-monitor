from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0006_discovery_automation'),
        ('devices', '0001_initial'),
        ('accounts', '0002_systemsetting'),
    ]

    operations = [
        # Sensor: pause window + custom thresholds
        migrations.AddField(
            model_name='sensor',
            name='paused_until',
            field=models.DateTimeField(blank=True, null=True, help_text='Skip checks until this time (auto-resumes after).'),
        ),
        migrations.AddField(
            model_name='sensor',
            name='use_custom_thresholds',
            field=models.BooleanField(default=False, help_text="Override the check's built-in thresholds with the values below."),
        ),
        migrations.AddField(
            model_name='sensor',
            name='warning_threshold',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='sensor',
            name='down_threshold',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='sensor',
            name='threshold_direction',
            field=models.CharField(choices=[('gt', '>'), ('lt', '<')], default='gt', max_length=2),
        ),

        # MaintenanceWindow
        migrations.CreateModel(
            name='MaintenanceWindow',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=100)),
                ('reason', models.CharField(blank=True, max_length=300)),
                ('starts_at', models.DateTimeField()),
                ('ends_at', models.DateTimeField()),
                ('suppress_checks', models.BooleanField(default=True, help_text='If True, skip checks entirely. If False, run but suppress alerts.')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ('device', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='maintenance_windows', to='devices.device')),
                ('sensor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='maintenance_windows', to='monitoring.sensor')),
            ],
            options={'ordering': ['-starts_at']},
        ),

        # AuditEvent
        migrations.CreateModel(
            name='AuditEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('action', models.CharField(choices=[('create', 'Create'), ('update', 'Update'), ('delete', 'Delete')], max_length=10)),
                ('object_type', models.CharField(max_length=64)),
                ('object_pk', models.CharField(blank=True, max_length=64)),
                ('object_repr', models.CharField(blank=True, max_length=200)),
                ('notes', models.CharField(blank=True, max_length=300)),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-timestamp']},
        ),
    ]
