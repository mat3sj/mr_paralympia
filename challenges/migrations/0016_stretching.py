from decimal import Decimal

from django.db import migrations, models

GUIDE = {
    'technique_cs': [
        'Začni zahřátý, třeba hned po cvičení. Zastudena se nejdřív pár minut projdi nebo rozhýbej.',
        'Do polohy jdi pomalu a jen tak daleko, kde cítíš tah, ne bolest.',
        'Dýchej klidně a zhluboka, dech nezadržuj.',
        'Vystřídej obě strany stejně dlouho. Zapisuješ celé minuty.',
    ],
    'technique_en': [
        'Start warm, say right after a workout. If you\'re cold, walk around or loosen up for a few minutes first.',
        'Move into the position slowly and only as far as you feel a pull, not pain.',
        'Breathe calmly and deeply, don\'t hold your breath.',
        'Give both sides the same time. You log whole minutes.',
    ],
    'tips_cs': [
        'Nevíš, čím začít? U každého cviku v téhle galerii je napsané, jak se po něm protáhnout.',
        'Pět minut každý den udělá víc než hodina jednou za měsíc.',
        'Ostrá bolest, brnění nebo bolest v kloubu znamená přestat, ne přitlačit.',
        'Pusť si časovač nebo pár písniček, ať minuty nehádáš.',
    ],
    'tips_en': [
        'Don\'t know where to start? Every exercise in this gallery says how to stretch after it.',
        'Five minutes every day do more than an hour once a month.',
        'Sharp pain, tingling or pain in a joint means stop, not push harder.',
        'Put on a timer or a few songs, so that you don\'t have to guess the minutes.',
    ],
    'easier_cs': [
        'Menší rozsah: i malý tah se počítá.',
        'Pomůcky: ručník kolem chodidla, polštář pod zadek nebo pod koleno, židle na opření.',
        'Několik kratších protažení během dne. Minuty se sčítají.',
    ],
    'easier_en': [
        'A smaller range: a gentle pull counts too.',
        'Props: a towel around your foot, a pillow under your bum or knee, a chair to lean on.',
        'Several shorter stretches during the day. The minutes add up.',
    ],
}

# How to stretch after each exercise, by its key: (Czech, English). Production's Bulgarian split squat was added by hand.
KEY_2_STRETCHES = {
    'pushups': (
        [
            'Hrudník: opři předloktí o futro dveří, loket ve výšce ramene, a pomalu se vytoč od ruky. 30 sekund na každou stranu.',
            'Triceps: zvedni loket vedle hlavy, dlaň dej mezi lopatky a druhou rukou loket jemně přitáhni. 30 sekund na každou ruku.',
            'Zápěstí: natáhni ruku před sebe a druhou jemně přitáhni prsty k sobě, nejdřív dlaní ven, pak dolů. 20 sekund na každý směr.',
        ],
        [
            'Chest: rest your forearm on a door frame, elbow at shoulder height, and slowly turn away from the arm. 30 seconds a side.',
            'Triceps: raise your elbow next to your head, put the palm between your shoulder blades and gently pull the elbow with your other hand. 30 seconds an arm.',
            'Wrists: reach an arm forward and gently pull the fingers towards you with the other hand, first palm out, then palm down. 20 seconds each way.',
        ],
    ),
    'squats': (
        [
            'Přední stehno: ve stoje přitáhni patu k zadku, kolena u sebe, pánev lehce podsazená. Klidně se drž zdi. 30 sekund na každou nohu.',
            'Zadek: vleže na zádech polož kotník přes koleno druhé nohy a její stehno si přitáhni k hrudníku. 30 sekund na každou stranu.',
            'Vnitřní stehna: vsedě spoj chodidla k sobě a kolena nech volně klesat k zemi. 30 až 60 sekund.',
        ],
        [
            'Front thigh: standing, pull your heel to your bum, knees together, hips tucked slightly under. Feel free to hold a wall. 30 seconds a leg.',
            'Glutes: lying on your back, rest an ankle on the other knee and pull that leg\'s thigh to your chest. 30 seconds a side.',
            'Inner thighs: sitting, put the soles of your feet together and let your knees sink towards the floor. 30 to 60 seconds.',
        ],
    ),
    'situps': (
        [
            'Břicho: lehni si na břicho, opři se o předloktí a zvedni hrudník. Boky zůstávají na zemi. 30 sekund.',
            'Bedra: vleže na zádech si obejmi kolena, přitáhni je k hrudníku a lehce se pohupuj. 30 sekund.',
            'Ohýbače kyčle: klekni si na jedno koleno, podsaď pánev a posuň ji dopředu. 30 sekund na každou stranu.',
        ],
        [
            'Belly: lie on your front, prop yourself up on your forearms and lift your chest. Your hips stay on the floor. 30 seconds.',
            'Lower back: lying on your back, hug your knees to your chest and rock gently. 30 seconds.',
            'Hip flexors: kneel on one knee, tuck your hips under and shift them forward. 30 seconds a side.',
        ],
    ),
    'pullups': (
        [
            'Široký sval zádový: v kleku posaď zadek na paty, ruce natáhni daleko před sebe a hrudník nech klesnout k zemi. 30 až 60 sekund.',
            'Bok: ve stoje se jednou rukou chyť futra ve výšce hlavy a zadek vystrč dozadu a do strany. 30 sekund na každou stranu.',
            'Biceps a předloktí: opři dlaň o zeď ve výšce ramene, prsty dozadu, a pomalu se od ní vytoč. 30 sekund na každou ruku.',
        ],
        [
            'Lats: kneeling, sit back on your heels, reach your arms far forward and let your chest sink to the floor. 30 to 60 seconds.',
            'Side: standing, hold a door frame at head height with one hand and push your hips back and to the side. 30 seconds a side.',
            'Biceps and forearms: put your palm on a wall at shoulder height, fingers pointing back, and slowly turn away from it. 30 seconds an arm.',
        ],
    ),
    'dips': (
        [
            'Hrudník a přední ramena: spoj ruce za zády, natáhni lokty a pomalu je zvedej, hrudník ven. 30 sekund.',
            'Triceps: zvedni loket vedle hlavy, dlaň dej mezi lopatky a druhou rukou loket jemně přitáhni. 30 sekund na každou ruku.',
            'Zadní rameno: nataženou ruku přitáhni druhou rukou přes hrudník, rameno drž dole. 30 sekund na každou stranu.',
        ],
        [
            'Chest and front shoulders: clasp your hands behind your back, straighten your elbows and slowly lift your arms, chest out. 30 seconds.',
            'Triceps: raise your elbow next to your head, put the palm between your shoulder blades and gently pull the elbow with your other hand. 30 seconds an arm.',
            'Back of the shoulder: pull a straight arm across your chest with the other one, keeping the shoulder down. 30 seconds a side.',
        ],
    ),
    'plank': (
        [
            'Břicho: lehni si na břicho, opři se o předloktí a zvedni hrudník. Boky zůstávají na zemi. 30 sekund.',
            'Záda: na všech čtyřech střídavě vyhrb záda jako kočka a pomalu je prohni. 8 až 10krát.',
            'Ramena a bedra: v kleku posaď zadek na paty, ruce natáhni před sebe a čelo polož na zem. 30 až 60 sekund.',
        ],
        [
            'Belly: lie on your front, prop yourself up on your forearms and lift your chest. Your hips stay on the floor. 30 seconds.',
            'Back: on all fours, alternate between rounding your back like a cat and slowly arching it. 8 to 10 times.',
            'Shoulders and lower back: kneeling, sit back on your heels, reach your arms forward and rest your forehead on the floor. 30 to 60 seconds.',
        ],
    ),
    'calfraises': (
        [
            'Horní část lýtka: opři se o zeď, jednu nohu dej dozadu, koleno propnuté a patu na zemi. 30 sekund na každou nohu.',
            'Spodní část lýtka: stejný postoj, ale zadní koleno pokrč a patu nech na zemi. 30 sekund na každou nohu.',
            'Chodidlo: vsedě si přitáhni prsty nohy k holeni, nebo chodidlem válej po zemi míček. 30 sekund na každou nohu.',
        ],
        [
            'Upper calf: lean against a wall, one leg behind you with the knee straight and the heel on the floor. 30 seconds a leg.',
            'Lower calf: the same stance, but bend the back knee and keep the heel down. 30 seconds a leg.',
            'Sole: sitting, pull your toes towards your shin, or roll a ball under your foot. 30 seconds a foot.',
        ],
    ),
    'burpees': (
        [
            'Nejdřív se minutu dvě procházej, než se zklidní dech. Pak teprve na zem.',
            'Ohýbače kyčle: klekni si na jedno koleno, podsaď pánev a posuň ji dopředu. 30 sekund na každou stranu.',
            'Hrudník: opři předloktí o futro dveří, loket ve výšce ramene, a pomalu se vytoč od ruky. 30 sekund na každou stranu.',
            'Lýtka a zadní stehna: z polohy na všech čtyřech zvedni zadek do stříšky a střídavě tlač paty k zemi. 30 až 60 sekund.',
        ],
        [
            'First walk around for a minute or two until your breath calms down. Only then get on the floor.',
            'Hip flexors: kneel on one knee, tuck your hips under and shift them forward. 30 seconds a side.',
            'Chest: rest your forearm on a door frame, elbow at shoulder height, and slowly turn away from the arm. 30 seconds a side.',
            'Calves and hamstrings: from all fours, lift your hips into an upside-down V and press your heels to the floor in turn. 30 to 60 seconds.',
        ],
    ),
    'swimming': (
        [
            'Ramena: nataženou ruku přitáhni druhou rukou přes hrudník, rameno drž dole. 30 sekund na každou stranu.',
            'Záda: ve stoje se opři rukama o zeď ve výšce pasu, ustup a hrudník nech klesnout mezi ruce. 30 sekund.',
            'Hrudník: opři předloktí o futro dveří nebo skříňku, loket ve výšce ramene, a pomalu se vytoč od ruky. 30 sekund na každou stranu.',
            'Krk: ucho nakloň k rameni, druhé rameno nech dole. 20 sekund na každou stranu, hlavně po prsou s hlavou nad vodou.',
        ],
        [
            'Shoulders: pull a straight arm across your chest with the other one, keeping the shoulder down. 30 seconds a side.',
            'Back: standing, put your hands on a wall at waist height, step back and let your chest sink between your arms. 30 seconds.',
            'Chest: rest your forearm on a door frame or a locker, elbow at shoulder height, and slowly turn away from the arm. 30 seconds a side.',
            'Neck: tilt your ear towards your shoulder and keep the other shoulder down. 20 seconds a side, above all after breaststroke with your head out of the water.',
        ],
    ),
    'cycling': (
        [
            'Ohýbače kyčle: klekni si na jedno koleno, podsaď pánev a posuň ji dopředu. 30 sekund na každou stranu, na kole jsou pořád zkrácené.',
            'Přední stehno: ve stoje přitáhni patu k zadku, kolena u sebe. Klidně se drž zdi nebo kola. 30 sekund na každou nohu.',
            'Zadek: vleže na zádech polož kotník přes koleno druhé nohy a její stehno si přitáhni k hrudníku. 30 sekund na každou stranu.',
            'Záda a hrudník: spoj ruce za zády, natáhni lokty a otevři hrudník. 30 sekund proti hrbení nad řídítky.',
        ],
        [
            'Hip flexors: kneel on one knee, tuck your hips under and shift them forward. 30 seconds a side; on a bike they stay shortened all the time.',
            'Front thigh: standing, pull your heel to your bum, knees together. Feel free to hold a wall or the bike. 30 seconds a leg.',
            'Glutes: lying on your back, rest an ankle on the other knee and pull that leg\'s thigh to your chest. 30 seconds a side.',
            'Back and chest: clasp your hands behind your back, straighten your elbows and open your chest. 30 seconds against hunching over the handlebars.',
        ],
    ),
    'running': (
        [
            'Posledních pár minut dojdi chůzí, protahuj se až potom.',
            'Lýtka: opři se o zeď nebo strom, jednu nohu dej dozadu, koleno propnuté a patu na zemi. 30 sekund na každou nohu.',
            'Zadní stehno: patu polož na nízký schod nebo obrubník, nohu skoro propni a s rovnými zády se předkloň. 30 sekund na každou nohu.',
            'Přední stehno: ve stoje přitáhni patu k zadku, kolena u sebe. 30 sekund na každou nohu.',
            'V zimě se protahuj až doma v teple, ne zpocený venku.',
        ],
        [
            'Walk the last few minutes and stretch only after that.',
            'Calves: lean against a wall or a tree, one leg behind you with the knee straight and the heel on the ground. 30 seconds a leg.',
            'Hamstrings: rest your heel on a low step or a kerb, keep the leg almost straight and lean forward with a flat back. 30 seconds a leg.',
            'Front thigh: standing, pull your heel to your bum, knees together. 30 seconds a leg.',
            'In winter, stretch at home in the warm, not sweaty outside.',
        ],
    ),
    'bulgariansquats': (
        [
            'Ohýbače kyčle: klekni si na jedno koleno, podsaď pánev a posuň ji dopředu. 30 sekund na každou stranu.',
            'Přední stehno: ve stoje přitáhni patu k zadku, kolena u sebe. Klidně se drž zdi. 30 sekund na každou nohu.',
            'Zadek: vleže na zádech polož kotník přes koleno druhé nohy a její stehno si přitáhni k hrudníku. 30 sekund na každou stranu.',
        ],
        [
            'Hip flexors: kneel on one knee, tuck your hips under and shift them forward. 30 seconds a side.',
            'Front thigh: standing, pull your heel to your bum, knees together. Feel free to hold a wall. 30 seconds a leg.',
            'Glutes: lying on your back, rest an ankle on the other knee and pull that leg\'s thigh to your chest. 30 seconds a side.',
        ],
    ),
}


def add_stretching(apps, schema_editor):
    """Before running, which moves to the end. A minute scores 1 point, less than a minute of easy cycling (about
    1.7) or running (about 3.3): stretching helps players last, but shouldn't replace the exercise."""
    challenge = apps.get_model('challenges', 'Challenge').objects.filter(name='Výzva 2027').first()
    if challenge is None:
        return
    order = max((exercise.order for exercise in challenge.exercises.exclude(key='running')), default=-1) + 1
    challenge.exercises.get_or_create(key='stretching', defaults={
        'name_cs': 'Protahování',
        'name_en': 'Stretching',
        'points_per_unit': Decimal(1),
        'unit': 'min',
        'order': order,
        **{field: '\n'.join(items) for field, items in GUIDE.items()},
    })
    challenge.exercises.filter(key='running').update(order=order + 1)


def remove_stretching(apps, schema_editor):
    apps.get_model('challenges', 'Exercise').objects \
        .filter(challenge__name='Výzva 2027', key='stretching') \
        .delete()


def add_stretches(apps, schema_editor):
    exercises = apps.get_model('challenges', 'Exercise').objects.filter(challenge__name='Výzva 2027')
    for key, (stretches_cs, stretches_en) in KEY_2_STRETCHES.items():
        exercises.filter(key=key).update(stretches_cs='\n'.join(stretches_cs), stretches_en='\n'.join(stretches_en))


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0015_cycling'),
    ]

    operations = [
        migrations.AlterField(
            model_name='exercise',
            name='unit',
            field=models.CharField(
                choices=[
                    ('reps', 'repetitions'),
                    ('km', 'kilometres'),
                    ('m', 'metres'),
                    ('s', 'seconds'),
                    ('min', 'minutes'),
                ],
                default='reps',
                max_length=4,
                verbose_name='unit',
            ),
        ),
        migrations.AddField(
            model_name='exercise',
            name='stretches_cs',
            field=models.TextField(
                blank=True, help_text='One stretch per line.', verbose_name='stretches afterwards in Czech',
            ),
        ),
        migrations.AddField(
            model_name='exercise',
            name='stretches_en',
            field=models.TextField(
                blank=True, help_text='One stretch per line.', verbose_name='stretches afterwards in English',
            ),
        ),
        migrations.RunPython(add_stretching, remove_stretching),
        migrations.RunPython(add_stretches, migrations.RunPython.noop),
    ]
