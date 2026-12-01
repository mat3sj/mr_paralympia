import datetime

from django.db import migrations, models

# The rules of the 2027 challenge get a line about healing right after the one about strikes, unless an admin has
# rewritten that line already.
STRIKES_CS = 'Od 11. dne je každý den pod minimem strike. Prázdný den je taky strike. Třetí strike znamená konec.'
HEALING_CS = (
    'Na začátku každého nového měsíce se ti 2 nejstarší striky vyléčí. '
    'Kdo ale někdy dosáhne 3 striků, vypadává, i kdyby se mu další měsíc vyléčily.'
)
STRIKES_EN = (
    'From day 11 every day below the minimum is a strike. An empty day is a strike too. '
    'The third strike ends your challenge.'
)
HEALING_EN = (
    'When a new month starts, your 2 oldest strikes heal. '
    'Whoever reaches 3 strikes is out all the same, even if they would heal the next month.'
)


def challenges_2027(apps):
    return apps.get_model('challenges', 'Challenge').objects \
        .filter(name='Výzva 2027', start_date=datetime.date(2027, 1, 1))


def add_healing_to_rules(apps, schema_editor):
    for challenge in challenges_2027(apps):
        if HEALING_CS not in challenge.rules_cs:
            challenge.rules_cs = challenge.rules_cs.replace(STRIKES_CS, f'{STRIKES_CS}\n{HEALING_CS}')
        if HEALING_EN not in challenge.rules_en:
            challenge.rules_en = challenge.rules_en.replace(STRIKES_EN, f'{STRIKES_EN}\n{HEALING_EN}')
        challenge.save(update_fields=['rules_cs', 'rules_en'])


def remove_healing_from_rules(apps, schema_editor):
    for challenge in challenges_2027(apps):
        challenge.rules_cs = challenge.rules_cs.replace(f'\n{HEALING_CS}', '')
        challenge.rules_en = challenge.rules_en.replace(f'\n{HEALING_EN}', '')
        challenge.save(update_fields=['rules_cs', 'rules_en'])


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0003_challenge_setting_validators'),
    ]

    operations = [
        migrations.AddField(
            model_name='challenge',
            name='strikes_healed_per_month',
            field=models.PositiveIntegerField(default=2, verbose_name='strikes healed when a new month starts'),
        ),
        migrations.RunPython(add_healing_to_rules, remove_healing_from_rules),
    ]
