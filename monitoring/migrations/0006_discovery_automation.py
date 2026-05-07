from django.db import migrations, models
import django.db.models.deletion


def seed_default_rules(apps, schema_editor):
    Rule = apps.get_model('monitoring', 'AutoRestartRule')
    defaults = [
        ('Discovery Agent', 'Restarts after 3 failed heartbeats',  True,  True),
        ('Flow Collector',  'Flush cache on 90% memory',            True,  True),
        ('Log Forwarder',   'No automatic restart policy',          False, True),
    ]
    for name, desc, enabled, is_builtin in defaults:
        Rule.objects.update_or_create(
            name=name,
            defaults={'description': desc, 'enabled': enabled, 'is_builtin': is_builtin},
        )


def unseed(apps, schema_editor):
    apps.get_model('monitoring', 'AutoRestartRule').objects.filter(is_builtin=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0005_seed_sensortypes'),
        ('devices', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='DiscoveryEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('ip', models.GenericIPAddressField()),
                ('identity', models.CharField(blank=True, max_length=200)),
                ('method', models.CharField(default='icmp', max_length=10, choices=[
                    ('icmp', 'PING/ICMP'),
                    ('snmp_v1', 'SNMP v1'),
                    ('snmp_v2c', 'SNMP v2c'),
                    ('snmp_v3', 'SNMP v3'),
                    ('ssh_api', 'SSH/API'),
                    ('http', 'HTTP'),
                ])),
                ('status', models.CharField(default='pending', max_length=15, choices=[
                    ('provisioned', 'PROVISIONED'),
                    ('manual_review', 'MANUAL_REVIEW'),
                    ('auth_failure', 'AUTH_FAILURE'),
                    ('unreachable', 'UNREACHABLE'),
                    ('pending', 'PENDING'),
                ])),
                ('notes', models.CharField(blank=True, max_length=300)),
                ('device', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='discovery_events', to='devices.device')),
            ],
            options={'ordering': ['-timestamp']},
        ),
        migrations.CreateModel(
            name='AutoRestartRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('description', models.CharField(blank=True, max_length=300)),
                ('enabled', models.BooleanField(default=True)),
                ('is_builtin', models.BooleanField(default=False)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'ordering': ['-is_builtin', 'name']},
        ),
        migrations.CreateModel(
            name='AutomationSetting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('auto_restart_master', models.BooleanField(default=True)),
                ('discovery_throttle_pps', models.PositiveIntegerField(default=500)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.RunPython(seed_default_rules, unseed),
    ]
