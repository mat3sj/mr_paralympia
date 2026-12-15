from django.db import migrations

# The rules end with a joke about Paralympians; Mr. Paralympia is a nod to Mr. Olympia, not to them. Rules an admin
# has rewritten keep their own ending.
PARALYMPIANS_CS = 'Body zapisuj poctivě. Paralympionici taky nepodvádějí.'
MUSCLES_CS = 'Body zapisuj poctivě. Kliky, které si jen připíšeš, svaly nedělají.'
PARALYMPIANS_EN = "Log honestly. Paralympians don't cheat either."
MUSCLES_EN = 'Log honestly. Push-ups you only write down build no muscle.'


def replace_in_rules(apps, old_cs, new_cs, old_en, new_en):
    for challenge in apps.get_model('challenges', 'Challenge').objects.all():
        challenge.rules_cs = challenge.rules_cs.replace(old_cs, new_cs)
        challenge.rules_en = challenge.rules_en.replace(old_en, new_en)
        challenge.save(update_fields=['rules_cs', 'rules_en'])


def drop_paralympians(apps, schema_editor):
    replace_in_rules(apps, PARALYMPIANS_CS, MUSCLES_CS, PARALYMPIANS_EN, MUSCLES_EN)


def bring_back_paralympians(apps, schema_editor):
    replace_in_rules(apps, MUSCLES_CS, PARALYMPIANS_CS, MUSCLES_EN, PARALYMPIANS_EN)


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0008_challenge_2027_starts_in_january'),
    ]

    operations = [
        migrations.RunPython(drop_paralympians, bring_back_paralympians),
    ]
