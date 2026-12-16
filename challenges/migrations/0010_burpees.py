from decimal import Decimal

from django.db import migrations


def add_burpees(apps, schema_editor):
    """Before running, which moves to the end. A burpee is a squat, a push-up and a jump, so it scores like a dip."""
    challenge = apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027').first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    challenge.exercises.get_or_create(key='burpees', defaults={
        'name_cs': 'Angličáky',
        'name_en': 'Burpees',
        'points_per_unit': Decimal(3),
        'unit': 'reps',
        'order': order,
    })
    challenge.exercises.filter(key='running').update(order=order + 1)


def remove_burpees(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='burpees') \
        .delete()


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0009_rules_without_paralympians'),
    ]

    operations = [
        migrations.RunPython(add_burpees, remove_burpees),
    ]
