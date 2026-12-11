from decimal import Decimal

from django.db import migrations, models


def add_calf_raises(apps, schema_editor):
    """Before running, which moves to the end. By name only: the 2027 challenge's start moved in production."""
    challenge = apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027').first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    challenge.exercises.get_or_create(key='calfraises', defaults={
        'name_cs': 'Výpony',
        'name_en': 'Calf raises',
        'points_per_unit': Decimal('0.5'),
        'unit': 'reps',
        'whole_points': True,
        'order': order,
    })
    challenge.exercises.filter(key='running').update(order=order + 1)


def remove_calf_raises(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='calfraises') \
        .delete()


class Migration(migrations.Migration):
    dependencies = [
        ("challenges", "0006_plank_dips"),
    ]

    operations = [
        migrations.AddField(
            model_name="exercise",
            name="whole_points",
            field=models.BooleanField(
                default=False,
                help_text="A day's points for the exercise are rounded down, e.g. 3 reps at 0.5 make 1 point.",
                verbose_name="whole points only",
            ),
        ),
        migrations.RunPython(add_calf_raises, remove_calf_raises),
    ]
