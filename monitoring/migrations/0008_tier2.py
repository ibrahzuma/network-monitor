from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [('monitoring', '0007_tier1')]

    operations = [
        migrations.CreateModel(
            name='SensorChannel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=64)),
                ('unit', models.CharField(blank=True, max_length=20)),
                ('last_value', models.FloatField(blank=True, null=True)),
                ('last_text', models.CharField(blank=True, max_length=120)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('sensor', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='channels', to='monitoring.sensor')),
            ],
            options={'ordering': ['name'], 'unique_together': {('sensor', 'name')}},
        ),
        migrations.CreateModel(
            name='ReportSchedule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('recipients', models.CharField(max_length=500, help_text='Comma-separated email addresses.')),
                ('frequency', models.CharField(choices=[('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly')], default='weekly', max_length=10)),
                ('fmt', models.CharField(choices=[('csv', 'CSV attachment'), ('html', 'HTML inline')], default='csv', max_length=4)),
                ('enabled', models.BooleanField(default=True)),
                ('last_run', models.DateTimeField(blank=True, null=True)),
                ('next_run', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'ordering': ['-enabled', 'name']},
        ),
    ]
