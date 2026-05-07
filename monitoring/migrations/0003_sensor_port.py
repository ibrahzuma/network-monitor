from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0002_expand_sensor_types'),
    ]

    operations = [
        migrations.AddField(
            model_name='sensor',
            name='port',
            field=models.PositiveIntegerField(
                blank=True, null=True,
                help_text='Optional port. Leave blank to use the default for this sensor type (e.g. 22 SSH, 25 SMTP, 443 HTTPS, 5432 Postgres).',
            ),
        ),
    ]
