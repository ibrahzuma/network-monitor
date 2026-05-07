from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


def seed_builtins(apps, schema_editor):
    SensorType = apps.get_model('monitoring', 'SensorType')
    extras = [
        ('snmp_get',       'SNMP GET',          'protocol', 161,  'SNMPv2c GET on a single OID. Configure community + OID per sensor.'),
        ('custom_script',  'Custom Script',     'custom',   None, 'User-defined Python run() function. Bind a CustomCheck to the sensor.'),
    ]
    for code, label, category, port, desc in extras:
        SensorType.objects.update_or_create(
            code=code,
            defaults={'label': label, 'category': category, 'default_port': port,
                      'description': desc, 'is_builtin': True, 'check_handler': ''},
        )


def unseed_builtins(apps, schema_editor):
    SensorType = apps.get_model('monitoring', 'SensorType')
    SensorType.objects.filter(code__in=['snmp_get', 'custom_script']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0008_tier2'),
        ('accounts', '0002_systemsetting'),
    ]

    operations = [
        migrations.CreateModel(
            name='CustomCheck',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=64, unique=True)),
                ('description', models.CharField(blank=True, max_length=300)),
                ('code', models.TextField(default='', help_text='Python source. Must define a run(address, port) function.')),
                ('enabled', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['name']},
        ),
        migrations.AddField(
            model_name='sensor',
            name='snmp_oid',
            field=models.CharField(blank=True, max_length=128, help_text='SNMP object identifier, e.g. 1.3.6.1.2.1.1.1.0 (sysDescr).'),
        ),
        migrations.AddField(
            model_name='sensor',
            name='snmp_community',
            field=models.CharField(blank=True, default='public', max_length=64, help_text='SNMPv2c community string.'),
        ),
        migrations.AddField(
            model_name='sensor',
            name='custom_check',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sensors', to='monitoring.customcheck'),
        ),
        migrations.RunPython(seed_builtins, unseed_builtins),
    ]
