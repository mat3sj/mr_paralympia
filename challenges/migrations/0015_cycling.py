from decimal import Decimal

from django.db import migrations

GUIDE = {
    'technique_cs': [
        'Sedlo si nastav tak vysoko, aby noha s pedálem dole zůstala jen lehce pokrčená. Nízké sedlo bolí na kolenou.',
        'Šlapej spíš lehčím převodem a rychleji než těžkým a pomalu. Kolena ti poděkují.',
        'Řídítka drž volně, lokty nech lehce pokrčené a ramena nezvedej k uším.',
        'Zapisuješ ujeté kilometry podle tachometru, hodinek nebo aplikace v telefonu. Elektrokolo se nepočítá: šlapat musí tvoje nohy, ne baterie.',
    ],
    'technique_en': [
        'Set the saddle so high that your leg stays only slightly bent with the pedal at the bottom. A low saddle hurts your knees.',
        'Pedal in an easier gear and faster rather than in a hard one and slowly. Your knees will thank you.',
        'Hold the handlebars loosely, keep your elbows slightly bent and your shoulders away from your ears.',
        'You log the kilometres ridden, from a bike computer, a watch or an app on your phone. E-bikes don\'t count: your legs have to do the pedalling, not a battery.',
    ],
    'tips_cs': [
        'Na rotopedu nebo spinningu zapiš kilometry z displeje. Když nic neměří, počítej 20 km za hodinu šlapání.',
        'Jeď tempem, při kterém by se dalo mluvit. Do kopce si přeřaď na nejlehčí převod, nikdo tě nehoní.',
        'Helmu nos vždycky, i na kratičkou cestu do práce. Ta se mimochodem počítá taky.',
        'V zimě rukavice, čelenka pod helmu a světla vepředu i vzadu. Když na silnici klouže, vezmi to radši na rotopedu.',
    ],
    'tips_en': [
        'On an exercise bike or in a spinning class, log the kilometres on the display. If nothing measures them, count 20 km an hour of pedalling.',
        'Ride at a pace at which you could still talk. Shift into the easiest gear uphill, nobody is chasing you.',
        'Always wear a helmet, even for a short ride to work. Which, by the way, counts too.',
        'In winter: gloves, a headband under the helmet and lights front and back. When the roads are icy, take it to an exercise bike instead.',
    ],
    'easier_cs': [
        'Rotoped nebo spinning s nízkým odporem.',
        'Kratší okruh po rovině, bez kopců.',
        'Několik kratších jízd během dne, třeba do práce a zpátky. Kilometry se sčítají.',
    ],
    'easier_en': [
        'An exercise bike or a spinning bike on low resistance.',
        'A shorter, flat loop without hills.',
        'Several shorter rides during the day, say to work and back. The kilometres add up.',
    ],
}


def add_cycling(apps, schema_editor):
    """Before running, which moves to the end. Triathlons pair 40 km of cycling with 10 km of running, and a
    kilometre on a bike takes about a quarter of the energy of a kilometre run, so it scores a quarter as much:
    5 points. Unlike swimming it doesn't score by time: an hour's easy ride is much less work than an hour's run."""
    challenge = apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027').first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    challenge.exercises.get_or_create(key='cycling', defaults={
        'name_cs': 'Kolo',
        'name_en': 'Cycling',
        'points_per_unit': Decimal(5),
        'unit': 'km',
        'order': order,
        **{field: '\n'.join(items) for field, items in GUIDE.items()},
    })
    challenge.exercises.filter(key='running').update(order=order + 1)


def remove_cycling(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='cycling') \
        .delete()


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0014_bulgarian_split_squat_guide'),
    ]

    operations = [
        migrations.RunPython(add_cycling, remove_cycling),
    ]
