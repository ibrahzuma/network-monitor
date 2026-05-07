from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [('alerts', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='notificationsetting',
            name='name',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='notificationsetting',
            name='channel_type',
            field=models.CharField(
                choices=[('email', 'Email'), ('slack', 'Slack Webhook'), ('webhook', 'Generic Webhook (JSON POST)')],
                default='email', max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='notificationsetting',
            name='webhook_url',
            field=models.URLField(blank=True, max_length=500, help_text='Slack incoming-webhook URL or any HTTPS endpoint that accepts JSON.'),
        ),
        migrations.AlterField(
            model_name='notificationsetting',
            name='email',
            field=models.EmailField(blank=True, max_length=254),
        ),
    ]
