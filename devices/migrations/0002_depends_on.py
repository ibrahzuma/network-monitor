from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [('devices', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='device',
            name='depends_on',
            field=models.ForeignKey(
                blank=True, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='dependents',
                to='devices.device',
                help_text='If the parent device is down, alerts on this device are suppressed.',
            ),
        ),
    ]
