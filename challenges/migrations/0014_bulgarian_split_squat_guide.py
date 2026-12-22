from django.db import migrations

# The Bulgarian split squat was added to the 2027 challenge by hand in production, so only there it has this key.
GUIDE = {
    'technique_cs': [
        'Postav se zády k lavičce, schodu nebo posteli, zhruba velký krok od ní, a jednu nohu polož nártem dozadu na ni.',
        'Přední chodidlo je celé na zemi a nese skoro všechnu váhu. Zadní noha jen drží rovnováhu.',
        'Spouštěj se rovně dolů, dokud přední stehno není zhruba rovnoběžně se zemí a zadní koleno skoro u země. Přední koleno jde ve směru špičky.',
        'Přes patu přední nohy se vytlač zpátky nahoru. Jeden dřep je jedno opakování a každá noha se počítá zvlášť: deset na levé a deset na pravé je dvacet opakování.',
    ],
    'technique_en': [
        'Stand with your back to a bench, a step or a bed, about a big step away, and rest one foot on it behind you, laces down.',
        'Your front foot is flat on the floor and carries almost all your weight. The back leg is only there for balance.',
        'Lower yourself straight down until your front thigh is about parallel to the floor and your back knee nearly touches it. Your front knee follows your toes.',
        'Push back up through your front heel. Each squat is one rep and each leg counts on its own: ten on the left and ten on the right make twenty reps.',
    ],
    'tips_cs': [
        'Na obou nohách udělej stejně opakování, ať z tebe není kulturista po jedné noze.',
        'Hledej správnou vzdálenost: když přední koleno ujíždí daleko před špičku, popojdi dál od lavičky. Když se nemůžeš pořádně spustit, popojdi blíž.',
        'Lavička nebo postel nesmí ujíždět. Kvůli rovnováze se klidně drž zdi nebo opěradla židle.',
        'Mírný předklon trupu víc zapojí zadek, rovný trup víc přední stehno. Obojí je správně.',
    ],
    'tips_en': [
        'Do the same number of reps on both legs, or you\'ll end up a one-legged bodybuilder.',
        'Find the right distance: if your front knee travels far past your toes, step further from the bench. If you can\'t get down properly, step closer.',
        'The bench or bed must not slide. Feel free to hold a wall or the back of a chair for balance.',
        'A slight forward lean works your glutes more, an upright body your front thigh. Both are fine.',
    ],
    'easier_cs': [
        'Zadní noha na zemi místo na vyvýšení: dřep ve výpadu na místě.',
        'Nižší opora, třeba schod místo postele.',
        'Drž se zdi, zábradlí nebo opěradla a rukama si trochu pomáhej.',
        'Mělčí dřep, který postupně prohlubuješ.',
    ],
    'easier_en': [
        'Back foot on the floor instead of raised: a split squat in place.',
        'A lower support, say a step instead of a bed.',
        'Hold a wall, a rail or the back of a chair and help yourself up a little.',
        'Shallower squats that you make deeper over time.',
    ],
}


def add_guide(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='bulgariansquats') \
        .update(**{field: '\n'.join(items) for field, items in GUIDE.items()})


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0013_exercise_guide'),
    ]

    operations = [
        migrations.RunPython(add_guide, migrations.RunPython.noop),
    ]
