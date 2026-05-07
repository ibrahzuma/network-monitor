from django.db import migrations, models


# Seed lat/lng on a few well-known devices so the geo map has something to show.
KNOWN_LOCATIONS = {
    'Google':            (37.422, -122.084),   # Mountain View
    'Cloudflare':        (37.7758, -122.4128),  # San Francisco
    'GitHub':            (37.7821, -122.3937),
    'Wikipedia':         (37.7847, -122.4001),
    'Mozilla':           (37.3897, -122.0809),
    'Django Project':    (44.0521, -123.0868),
    'Python.org':        (44.0521, -123.0868),
    'DuckDuckGo':        (40.0379, -76.3055),    # Paoli, PA-ish
    'Fastly':            (37.7858, -122.3970),
    'Example.com':       (40.7484, -73.9857),    # NYC default
    'Google DNS Primary':     (37.422, -122.084),
    'Google DNS Secondary':   (37.422, -122.084),
    'Cloudflare DNS Primary': (37.7758, -122.4128),
    'Cloudflare DNS Secondary': (37.7758, -122.4128),
    'Quad9 DNS':              (47.3769, 8.5417),    # Zurich
    'jsDelivr':          (50.1109, 8.6821),    # Frankfurt
    'unpkg':             (40.7128, -74.0060),
    'cdnjs':             (37.7758, -122.4128),
    'jQuery CDN':        (32.7150, -117.1625),
    'esm.sh':            (1.3521, 103.8198),    # Singapore
    'Local Loopback':    (52.3676, 4.9041),     # Amsterdam
    'Worker Node 01':    (51.5074, -0.1278),    # London
    'Worker Node 02':    (35.6762, 139.6503),   # Tokyo
}


def seed_locations(apps, schema_editor):
    Device = apps.get_model('devices', 'Device')
    for d in Device.objects.all():
        if d.name in KNOWN_LOCATIONS:
            lat, lng = KNOWN_LOCATIONS[d.name]
            d.latitude = lat
            d.longitude = lng
            d.save(update_fields=['latitude', 'longitude'])


def unseed_locations(apps, schema_editor):
    pass  # leave the data alone on rollback


class Migration(migrations.Migration):

    dependencies = [('devices', '0002_depends_on')]

    operations = [
        migrations.AddField(
            model_name='device',
            name='latitude',
            field=models.FloatField(blank=True, null=True, help_text='Optional. Place the device on the geo map.'),
        ),
        migrations.AddField(
            model_name='device',
            name='longitude',
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.RunPython(seed_locations, unseed_locations),
    ]
