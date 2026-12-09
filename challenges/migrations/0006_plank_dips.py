import datetime
from decimal import Decimal

from django.db import migrations, models

# Added to the 2027 challenge before running, which moves to the end: (key, Czech name, English name, points, unit).
NEW_EXERCISES = [
    ('dips', 'Kliky na bradlech', 'Dips', Decimal('3'), 'reps'),
    ('plank', 'Plank', 'Plank', Decimal('0.2'), 's'),
]


def add_exercises(apps, schema_editor):
    Challenge = apps.get_model('challenges', 'Challenge')
    challenge = Challenge.objects.filter(name='Výzva 2027', start_date=datetime.date(2027, 1, 1)).first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    for key, name_cs, name_en, points_per_unit, unit in NEW_EXERCISES:
        challenge.exercises.get_or_create(key=key, defaults={
            'name_cs': name_cs,
            'name_en': name_en,
            'points_per_unit': points_per_unit,
            'unit': unit,
            'order': order,
        })
        order += 1
    challenge.exercises.filter(key='running').update(order=order)


def remove_exercises(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key__in=[key for key, *_rest in NEW_EXERCISES]) \
        .delete()


class Migration(migrations.Migration):
    dependencies = [
        ("challenges", "0005_exercise_key"),
    ]

    operations = [
        migrations.AlterField(
            model_name="exercise",
            name="unit",
            field=models.CharField(
                choices=[
                    ("reps", "repetitions"),
                    ("km", "kilometres"),
                    ("s", "seconds"),
                ],
                default="reps",
                max_length=4,
                verbose_name="unit",
            ),
        ),
        migrations.RunPython(add_exercises, remove_exercises),
    ]
