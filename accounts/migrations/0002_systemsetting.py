from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='SystemSetting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ntp_source', models.CharField(max_length=10, default='default', choices=[
                    ('default', 'Use country/global default'),
                    ('custom', 'Custom NTP server'),
                ])),
                ('country', models.CharField(max_length=10, default='global', choices=[
                    ('global', 'Global · pool.ntp.org'),
                    ('us', 'United States · us.pool.ntp.org'),
                    ('gb', 'United Kingdom · uk.pool.ntp.org'),
                    ('de', 'Germany · de.pool.ntp.org'),
                    ('fr', 'France · fr.pool.ntp.org'),
                    ('it', 'Italy · it.pool.ntp.org'),
                    ('es', 'Spain · es.pool.ntp.org'),
                    ('nl', 'Netherlands · nl.pool.ntp.org'),
                    ('se', 'Sweden · se.pool.ntp.org'),
                    ('no', 'Norway · no.pool.ntp.org'),
                    ('ru', 'Russia · ru.pool.ntp.org'),
                    ('cn', 'China · cn.pool.ntp.org'),
                    ('jp', 'Japan · jp.pool.ntp.org'),
                    ('kr', 'South Korea · kr.pool.ntp.org'),
                    ('in', 'India · in.pool.ntp.org'),
                    ('au', 'Australia · au.pool.ntp.org'),
                    ('br', 'Brazil · br.pool.ntp.org'),
                    ('mx', 'Mexico · mx.pool.ntp.org'),
                    ('ca', 'Canada · ca.pool.ntp.org'),
                    ('za', 'South Africa · za.pool.ntp.org'),
                ])),
                ('custom_ntp_server', models.CharField(blank=True, max_length=200, help_text='Hostname or IP. Used when "Custom NTP server" is selected.')),
                ('timezone', models.CharField(max_length=64, default='UTC', choices=[
                    ('UTC', 'UTC'),
                    ('America/New_York', 'America/New_York (UTC-5/-4)'),
                    ('America/Chicago', 'America/Chicago (UTC-6/-5)'),
                    ('America/Denver', 'America/Denver (UTC-7/-6)'),
                    ('America/Los_Angeles', 'America/Los_Angeles (UTC-8/-7)'),
                    ('America/Sao_Paulo', 'America/Sao_Paulo (UTC-3)'),
                    ('Europe/London', 'Europe/London (UTC+0/+1)'),
                    ('Europe/Berlin', 'Europe/Berlin (UTC+1/+2)'),
                    ('Europe/Paris', 'Europe/Paris (UTC+1/+2)'),
                    ('Europe/Moscow', 'Europe/Moscow (UTC+3)'),
                    ('Africa/Johannesburg', 'Africa/Johannesburg (UTC+2)'),
                    ('Africa/Cairo', 'Africa/Cairo (UTC+2/+3)'),
                    ('Asia/Dubai', 'Asia/Dubai (UTC+4)'),
                    ('Asia/Kolkata', 'Asia/Kolkata (UTC+5:30)'),
                    ('Asia/Shanghai', 'Asia/Shanghai (UTC+8)'),
                    ('Asia/Singapore', 'Asia/Singapore (UTC+8)'),
                    ('Asia/Tokyo', 'Asia/Tokyo (UTC+9)'),
                    ('Asia/Seoul', 'Asia/Seoul (UTC+9)'),
                    ('Australia/Sydney', 'Australia/Sydney (UTC+10/+11)'),
                    ('Pacific/Auckland', 'Pacific/Auckland (UTC+12/+13)'),
                ])),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'System Settings',
                'verbose_name_plural': 'System Settings',
            },
        ),
    ]
