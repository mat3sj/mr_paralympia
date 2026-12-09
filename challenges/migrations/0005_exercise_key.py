from django.db import migrations, models

# Keys the sync API uses for the existing exercises (of the 2027 challenge), by their Czech names.
NAME_CS_2_KEY = {
    'Kliky': 'pushups',
    'Dřepy': 'squats',
    'Sedy-lehy': 'situps',
    'Shyby': 'pullups',
    'Běh': 'running',
}


def set_keys(apps, schema_editor):
    Exercise = apps.get_model('challenges', 'Exercise')
    for name_cs, key in NAME_CS_2_KEY.items():
        Exercise.objects \
            .filter(name_cs=name_cs, key='') \
            .update(key=key)


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0004_challenge_strikes_healed_per_month'),
    ]

    operations = [
        migrations.AddField(
            model_name='exercise',
            name='key',
            field=models.SlugField(
                blank=True,
                help_text='Stable name for other apps, e.g. pushups',
                max_length=20,
                verbose_name='key',
            ),
        ),
        migrations.RunPython(set_keys, migrations.RunPython.noop),
    ]
