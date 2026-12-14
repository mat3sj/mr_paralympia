import datetime

from django.db import migrations


def start_in_january(apps, schema_editor):
    """Production moved the start to 1 December; the days before 1 January are now the warm-up. By name only."""
    apps.get_model('challenges', 'Challenge').objects \
        .filter(name='Výzva 2027') \
        .update(start_date=datetime.date(2027, 1, 1))


class Migration(migrations.Migration):
    dependencies = [
        ("challenges", "0007_calf_raises"),
    ]

    operations = [
        migrations.RunPython(start_in_january, migrations.RunPython.noop),
    ]
