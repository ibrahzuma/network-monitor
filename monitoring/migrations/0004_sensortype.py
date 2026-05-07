from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0003_sensor_port'),
    ]

    operations = [
        migrations.CreateModel(
            name='SensorType',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.SlugField(max_length=32, unique=True, help_text='Unique slug. References a check handler in the registry.')),
                ('label', models.CharField(max_length=100)),
                ('description', models.TextField(blank=True)),
                ('category', models.CharField(max_length=20, default='custom', choices=[
                    ('reachability', 'Reachability'),
                    ('dns', 'DNS'),
                    ('http', 'HTTP'),
                    ('ssl', 'SSL/TLS'),
                    ('email', 'Email'),
                    ('remote', 'Remote Access'),
                    ('file_transfer', 'File Transfer'),
                    ('database', 'Database'),
                    ('protocol', 'Protocol'),
                    ('system', 'System Metric'),
                    ('environment', 'Environment Metric'),
                    ('custom', 'Custom'),
                ])),
                ('default_port', models.PositiveIntegerField(blank=True, null=True, help_text='Used when a sensor of this type has no explicit port set.')),
                ('check_handler', models.CharField(blank=True, max_length=32, help_text='Backing check function key. Leave blank to reuse the code.')),
                ('is_builtin', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'ordering': ['category', 'label']},
        ),
    ]
