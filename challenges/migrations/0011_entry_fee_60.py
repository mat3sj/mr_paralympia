from django.db import migrations

# Výzva 2027 costs 60 CZK: 50 go to the winner, 10 to running the app. Rules an admin has rewritten keep their own text.
OLD_FEE, NEW_FEE = 50, 60
FEE_50_CS = 'Zapisovat můžeš, až admin potvrdí startovné 50 Kč.'
FEE_60_CS = (
    'Zapisovat můžeš, až admin potvrdí startovné 60 Kč. Z toho 50 Kč jde do výhry pro vítěze '
    'a 10 Kč na provoz serveru, který ti počítá kliky.'
)
FEE_50_EN = 'You can log exercise once an admin confirms the 50 CZK entry fee.'
FEE_60_EN = (
    'You can log exercise once an admin confirms the 60 CZK entry fee. 50 CZK of it goes to the winner '
    'and 10 CZK to running the server that counts your push-ups.'
)


def change_fee(apps, old_fee, new_fee, old_cs, new_cs, old_en, new_en):
    for challenge in apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027'):
        if challenge.entry_fee == old_fee:
            challenge.entry_fee = new_fee
        challenge.rules_cs = challenge.rules_cs.replace(old_cs, new_cs)
        challenge.rules_en = challenge.rules_en.replace(old_en, new_en)
        challenge.save(update_fields=['entry_fee', 'rules_cs', 'rules_en'])


def raise_fee(apps, schema_editor):
    change_fee(apps, OLD_FEE, NEW_FEE, FEE_50_CS, FEE_60_CS, FEE_50_EN, FEE_60_EN)


def lower_fee(apps, schema_editor):
    change_fee(apps, NEW_FEE, OLD_FEE, FEE_60_CS, FEE_50_CS, FEE_60_EN, FEE_50_EN)


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0010_burpees'),
    ]

    operations = [
        migrations.RunPython(raise_fee, lower_fee),
    ]
