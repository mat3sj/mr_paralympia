from decimal import Decimal

from django.db import migrations, models


def add_swimming(apps, schema_editor):
    """Before running, which moves to the end. A kilometre takes a swimmer about five times as long as a runner, so
    it scores five times as much: 100 points, 0.1 a metre."""
    challenge = apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027').first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    challenge.exercises.get_or_create(key='swimming', defaults={
        'name_cs': 'Plavání',
        'name_en': 'Swimming',
        'points_per_unit': Decimal('0.1'),
        'unit': 'm',
        'order': order,
    })
    challenge.exercises.filter(key='running').update(order=order + 1)


def remove_swimming(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='swimming') \
        .delete()


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0011_entry_fee_60'),
    ]

    operations = [
        migrations.AlterField(
            model_name='exercise',
            name='unit',
            field=models.CharField(
                choices=[('reps', 'repetitions'), ('km', 'kilometres'), ('m', 'metres'), ('s', 'seconds')],
                default='reps',
                max_length=4,
                verbose_name='unit',
            ),
        ),
        migrations.RunPython(add_swimming, remove_swimming),
    ]
