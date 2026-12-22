from django.db import migrations, models

# The guide of each 2027 exercise, by its key: one item per line, as the admin shows it.
KEY_2_GUIDE = {
    'pushups': {
        'technique_cs': [
            'Dlaně polož na zem o něco šířeji než ramena, prsty míří dopředu.',
            'Tělo drž od hlavy po paty rovné jako prkno: zatni břicho i zadek.',
            'Spouštěj se, dokud hrudník není pár centimetrů nad zemí. Lokty jdou šikmo dozadu, zhruba 45° od těla, ne do stran.',
            'Vytlač se zpátky do propnutých paží. Počítá se celý pohyb dolů a nahoru.',
        ],
        'technique_en': [
            'Put your hands on the floor slightly wider than your shoulders, fingers pointing forward.',
            'Keep your body straight as a plank from head to heels: brace your belly and squeeze your glutes.',
            'Lower yourself until your chest is a few centimetres above the floor. Your elbows go back at about 45° to your body, not out to the sides.',
            'Push back up to straight arms. Only the full way down and up counts.',
        ],
        'tips_cs': [
            'Dolů pomalu, nahoru svižně. Pět pořádných kliků je víc než deset prohnutých.',
            'Denní dávku si rozděl do sérií během dne, třeba pětkrát deset místo padesáti najednou.',
            'Bolí zápěstí? Opři se o pěsti nebo o madla činek.',
            'Nádech dolů, výdech nahoru.',
        ],
        'tips_en': [
            'Slow on the way down, brisk on the way up. Five good push-ups beat ten saggy ones.',
            'Split the day\'s dose into sets throughout the day, say five sets of ten instead of fifty in one go.',
            'Sore wrists? Do them on your fists or on dumbbell handles.',
            'Breathe in on the way down, out on the way up.',
        ],
        'easier_cs': [
            'Kliky o stůl, linku nebo zeď: čím výš máš ruce, tím je to lehčí. Postupně jdi níž.',
            'Kliky z kolen: tělo zůstává rovné od kolen po hlavu, zadek nevystrkuj.',
        ],
        'easier_en': [
            'Push-ups against a table, a kitchen counter or a wall: the higher your hands, the easier it is. Go lower over time.',
            'Knee push-ups: keep your body straight from knees to head, no sticking your bum up.',
        ],
    },
    'squats': {
        'technique_cs': [
            'Chodidla postav na šířku ramen, špičky mírně ven.',
            'Ruce natáhni před sebe kvůli rovnováze, hrudník drž nahoře a dívej se dopředu.',
            'Zadek posílej dozadu a dolů jako na židli. Kolena jdou ve směru špiček a paty zůstávají na zemi.',
            'Jdi aspoň tak hluboko, aby stehna byla rovnoběžně se zemí, a přes celá chodidla se vytlač zpátky do stoje.',
        ],
        'technique_en': [
            'Stand with your feet shoulder-width apart, toes turned slightly out.',
            'Reach your arms forward for balance, keep your chest up and look ahead.',
            'Send your hips back and down as if sitting on a chair. Your knees follow your toes and your heels stay on the floor.',
            'Go at least so deep that your thighs are parallel to the floor, then push through your whole feet back up to standing.',
        ],
        'tips_cs': [
            'Kolena nepadají dovnitř, spíš je lehce tlač ven.',
            'Zvedají se ti paty? Zkus širší postoj, nebo si pod paty podlož tenkou knížku, dokud se kotníky neuvolní.',
            'Záda drž rovná, nekulat se.',
            'Dřepy se dají dělat kdykoli: při čekání na vodu na čaj, během reklamy, při telefonátu.',
        ],
        'tips_en': [
            'Don\'t let your knees cave in; if anything, push them slightly out.',
            'Heels lifting? Try a wider stance, or put a thin book under your heels until your ankles loosen up.',
            'Keep your back straight, don\'t round it.',
            'Squats fit anywhere: waiting for the kettle, during the ads, on a phone call.',
        ],
        'easier_cs': [
            'Dřep na židli: lehce si sedni, jen se dotkni, a vstaň bez pomoci rukou.',
            'Dřep s oporou: drž se kliky dveří nebo linky a rukama si trochu pomáhej.',
            'Mělčí dřep, který postupně prohlubuješ.',
        ],
        'easier_en': [
            'Chair squats: sit down lightly, just touch the seat, and stand up without your hands.',
            'Supported squats: hold a door handle or the kitchen counter and help yourself up a little.',
            'Shallower squats that you make deeper over time.',
        ],
    },
    'situps': {
        'technique_cs': [
            'Lehni si na záda, kolena pokrč a chodidla nech na zemi.',
            'Ruce zkřiž na hrudi nebo dej prsty ke spánkům. Za hlavu netahej.',
            'Zvedej se postupně, obratel po obratli, až se hrudníkem přiblížíš ke kolenům.',
            'Stejně pomalu se vrať až na lopatky. Sed a leh jsou dohromady jedno opakování.',
        ],
        'technique_en': [
            'Lie on your back with your knees bent and feet on the floor.',
            'Cross your arms on your chest or put your fingertips to your temples. Don\'t pull on your head.',
            'Curl up one vertebra at a time until your chest comes close to your knees.',
            'Roll back down just as slowly to your shoulder blades. Up and down make one rep.',
        ],
        'tips_cs': [
            'Nehoupej se a netrhej švihem. Pomalé spouštění dá břichu nejvíc.',
            'Bolí tě kostrč? Podlož si karimatku nebo složený ručník.',
            'Bradu drž lehce u hrudníku, krk nech volný.',
            'Při zvedání vydechuj.',
        ],
        'tips_en': [
            'No swinging or jerking. The slow way down does the most for your abs.',
            'Sore tailbone? Put a mat or a folded towel under it.',
            'Keep your chin slightly tucked and your neck relaxed.',
            'Breathe out as you come up.',
        ],
        'easier_cs': [
            'Zaháknutá chodidla: pod gauč, pod skříň, nebo ti je někdo podrží.',
            'Ruce natažené před sebe, které tě vytáhnou nahoru.',
            'Pomoc rukama: při zvedání se chyť za stehna a dotáhni se.',
        ],
        'easier_en': [
            'Anchored feet: under the sofa, under a cupboard, or someone holds them.',
            'Arms reaching forward, pulling you up.',
            'Help from your hands: grab your thighs on the way up and pull yourself along.',
        ],
    },
    'pullups': {
        'technique_cs': [
            'Chyť hrazdu nadhmatem (dlaně od sebe), o něco šířeji než ramena.',
            'Začni ve visu s propnutými pažemi. Ramena stáhni dolů od uší a zpevni břicho.',
            'Přitahuj se, dokud nemáš bradu nad hrazdou. Lokty táhni dolů k bokům.',
            'Pod kontrolou se spusť až do propnutých paží. Počítá se celý rozsah.',
        ],
        'technique_en': [
            'Grab the bar overhand (palms facing away), slightly wider than your shoulders.',
            'Start from a dead hang with straight arms. Pull your shoulders down away from your ears and brace your belly.',
            'Pull up until your chin is over the bar. Drive your elbows down to your sides.',
            'Lower yourself under control all the way to straight arms. Only the full range counts.',
        ],
        'tips_cs': [
            'Nehoupej se a nekopej nohama. Švih není síla.',
            'Podhmat (dlaně k sobě) je pro většinu lidí lehčí a počítá se taky.',
            'Hrazdu najdeš na dětském nebo workoutovém hřišti, doma pomůže hrazda do futer.',
            'Trénuj i obyčejný vis: čím déle vydržíš viset, tím pevnější úchop.',
        ],
        'tips_en': [
            'No swinging or kicking. Momentum is not strength.',
            'An underhand grip (palms facing you) is easier for most people and counts too.',
            'Look for a bar at a playground or a street workout park; at home a doorway bar does the job.',
            'Practise plain hanging too: the longer you can hang, the stronger your grip.',
        ],
        'easier_cs': [
            'Shyby s odporovou gumou: smyčku přehoď přes hrazdu a opři do ní koleno nebo chodidlo.',
            'Negativní shyby: vyskoč nebo vylez bradou nad hrazdu a spouštěj se co nejpomaleji, aspoň tři vteřiny.',
            'Přítahy ve visu ležmo: na nízké hrazdě, tělo šikmo pod ní, přitahuj hrudník k hrazdě.',
        ],
        'easier_en': [
            'Band-assisted pull-ups: loop a resistance band over the bar and put your knee or foot in it.',
            'Negative pull-ups: jump or climb up to chin over the bar and lower yourself as slowly as you can, three seconds at least.',
            'Inverted rows: on a low bar, body slanted under it, pull your chest to the bar.',
        ],
    },
    'dips': {
        'technique_cs': [
            'Vzepři se na bradlech na propnutých pažích. Ramena stáhni dolů od uší, nohy můžeš pokrčit.',
            'Spouštěj se pokrčením loktů, dokud nemáš nadloktí rovnoběžně se zemí.',
            'Lokty míří dozadu, ne do stran, trup je v lehkém předklonu.',
            'Vytlač se zpátky do propnutých paží.',
        ],
        'technique_en': [
            'Support yourself on the parallel bars with straight arms. Pull your shoulders down away from your ears; you can bend your knees.',
            'Lower yourself by bending your elbows until your upper arms are parallel to the floor.',
            'Your elbows point back, not out, and your upper body leans slightly forward.',
            'Push back up to straight arms.',
        ],
        'tips_cs': [
            'Nechoď hlouběji, než ti ramena dovolí. Bolest vpředu v rameni znamená stop.',
            'Bradla najdeš na workoutovém hřišti nebo v posilovně. Doma poslouží roh kuchyňské linky.',
            'Do spodní pozice nepadej, jeď dolů pomalu a pod kontrolou.',
        ],
        'tips_en': [
            'Don\'t go deeper than your shoulders allow. Pain in the front of the shoulder means stop.',
            'Look for parallel bars at a street workout park or a gym. At home, the corner of a kitchen counter works.',
            'Don\'t drop into the bottom; go down slowly and under control.',
        ],
        'easier_cs': [
            'Kliky vzad o židli nebo lavičku: ruce za sebou na hraně, pokrčené nohy na zemi. S nataženýma nohama je to těžší.',
            'Bradla s dopomocí: nohama se opírej o zem nebo o bednu a odlehčuj si.',
            'Negativní kliky na bradlech: jen pomalé spouštění, nahoru si pomoz nohama.',
        ],
        'easier_en': [
            'Bench dips on a chair or a bench: hands behind you on the edge, knees bent, feet on the floor. Straight legs make it harder.',
            'Assisted dips: rest your feet on the floor or a box to take off some weight.',
            'Negative dips: only lower yourself slowly, and use your legs to get back up.',
        ],
    },
    'plank': {
        'technique_cs': [
            'Opři se o předloktí, lokty máš přímo pod rameny, nohy natažené na špičkách.',
            'Tělo drž v jedné přímce od hlavy po paty. Zadek ani nahoru, ani prohnutý dolů.',
            'Zatni břicho a zadek, jako by tě měl někdo praštit do břicha.',
            'Dýchej normálně a drž. Počítá se jen čas ve správné poloze: jakmile se rozpadne, zastav stopky.',
        ],
        'technique_en': [
            'Rest on your forearms with your elbows right under your shoulders, legs straight, on your toes.',
            'Keep your body in one straight line from head to heels. Hips neither up nor sagging.',
            'Brace your belly and squeeze your glutes as if expecting a punch in the stomach.',
            'Breathe normally and hold. Only time in good form counts: once it falls apart, stop the clock.',
        ],
        'tips_cs': [
            'Víc kratších plánků (třeba čtyřikrát 30 vteřin) je lepší než jeden, ve kterém se poslední půlminutu prohýbáš.',
            'Bolí tě bedra? Víc zatni zadek a podsaď pánev.',
            'Dívej se do země, krk drž v prodloužení páteře.',
            'Pusť si písničku a vydrž do konce.',
        ],
        'tips_en': [
            'Several shorter planks (say four times 30 seconds) beat one where you sag for the last half minute.',
            'Lower back hurts? Squeeze your glutes harder and tuck your pelvis.',
            'Look at the floor, keep your neck in line with your spine.',
            'Put on a song and hold until it ends.',
        ],
        'easier_cs': [
            'Plank na kolenou: tělo rovné od kolen po hlavu.',
            'Plank s rukama na stole nebo lavičce: čím výš, tím lehčí.',
            'Plank na dlaních s propnutými pažemi, pro někoho je příjemnější než na předloktích.',
        ],
        'easier_en': [
            'Knee plank: body straight from knees to head.',
            'Plank with your hands on a table or a bench: the higher, the easier.',
            'High plank on your hands with straight arms, which some find easier than on forearms.',
        ],
    },
    'calfraises': {
        'technique_cs': [
            'Postav se rovně, chodidla na šířku pánve a rovnoběžně.',
            'Zvedni se co nejvýš na špičky a nahoře chvilku vydrž.',
            'Pomalu se spusť zpátky na paty.',
            'Váhu drž nad palcem a ukazováčkem, ne na malíčku.',
        ],
        'technique_en': [
            'Stand tall with your feet hip-width apart and parallel.',
            'Rise as high as you can onto your toes and pause at the top.',
            'Lower yourself slowly back onto your heels.',
            'Keep your weight over your big and second toe, not on your little toe.',
        ],
        'tips_cs': [
            'Body za výpony se za den zaokrouhlují dolů na celé, takže dělej sudé počty.',
            'Na hraně schodu získáš větší rozsah: paty spouštěj pod úroveň schodu.',
            'Klidně se drž zdi nebo zábradlí. Jde o lýtka, ne o rovnováhu.',
            'Výpony se dají dělat kdekoli: při čištění zubů, ve frontě, na zastávce.',
        ],
        'tips_en': [
            'A day\'s points for calf raises are rounded down to whole ones, so do even numbers.',
            'On the edge of a step you get a bigger range: lower your heels below the step.',
            'Feel free to hold a wall or a rail. This is about calves, not balance.',
            'Calf raises fit anywhere: brushing your teeth, in a queue, at the bus stop.',
        ],
        'easier_cs': [
            'Výpony vsedě: na židli s chodidly na zemi zvedej paty. Lehké, ale lýtka to cítí.',
        ],
        'easier_en': [
            'Seated calf raises: sit on a chair with your feet on the floor and lift your heels. Easy, but your calves feel it.',
        ],
    },
    'burpees': {
        'technique_cs': [
            'Ze stoje se svižně sniž do dřepu a polož dlaně na zem před chodidla.',
            'Výskokem odhoď nohy dozadu do pozice kliku.',
            'Udělej klik.',
            'Přeskoč nohama zpátky k dlaním a z dřepu vyskoč s rukama nad hlavou. To je jedno opakování.',
        ],
        'technique_en': [
            'From standing, drop briskly into a squat and put your hands on the floor in front of your feet.',
            'Jump your feet back into a push-up position.',
            'Do a push-up.',
            'Jump your feet back to your hands and leap up from the squat with your arms overhead. That is one rep.',
        ],
        'tips_cs': [
            'Najdi si tempo, které udržíš. Angličáky zadýchají každého.',
            'Doskakuj měkce přes špičky do pokrčených kolen.',
            'Když odhazuješ nohy dozadu, drž zpevněné břicho, ať se neprohneš v bedrech.',
            'Mezi sériemi se klidně postav a vydýchej.',
        ],
        'tips_en': [
            'Find a pace you can keep. Burpees leave everyone out of breath.',
            'Land softly on the balls of your feet with your knees bent.',
            'Keep your belly braced as your feet go back, so your lower back doesn\'t sag.',
            'Feel free to stand and catch your breath between sets.',
        ],
        'easier_cs': [
            'Bez skákání: nohy dozadu i zpátky vykroč jednu po druhé a místo výskoku se jen postav na špičky.',
            'Klik z kolen, nebo klik úplně vynech.',
            'Ruce na lavičce nebo schodu místo na zemi.',
        ],
        'easier_en': [
            'No jumping: step your feet back and forward one at a time, and instead of the jump just rise onto your toes.',
            'A knee push-up, or skip the push-up altogether.',
            'Hands on a bench or a step instead of the floor.',
        ],
    },
    'swimming': {
        'technique_cs': [
            'Plav jakýmkoli stylem: kraul, prsa, znak. Zapisuješ uplavané metry.',
            'Tělo drž co nejvíc vodorovně u hladiny, hlavu v prodloužení páteře. Zvednutá hlava stahuje nohy ke dnu.',
            'Vydechuj do vody a nad hladinou se jen krátce nadechni. Zadržovaný dech unavuje nejvíc.',
            'Prsa: záběr rukama, nádech, kop nohama a chvilka splývání. Kraul: střídavé záběry, kop z kyčlí, nádech stranou.',
        ],
        'technique_en': [
            'Swim any stroke: front crawl, breaststroke, backstroke. You log the metres swum.',
            'Keep your body as flat as you can near the surface, head in line with your spine. A raised head sinks your legs.',
            'Breathe out into the water and take only a short breath above it. Holding your breath tires you most.',
            'Breaststroke: pull with your arms, breathe, kick and glide for a moment. Front crawl: alternate arm strokes, kick from the hips, breathe to the side.',
        ],
        'tips_cs': [
            'Počítej bazény: ve 25m bazénu jsou 4 délky 100 metrů, tedy 10 bodů.',
            'Plavecké brýle změní všechno: oči nepálí a do vody se vydechuje mnohem líp.',
            'Odpočívej u kraje, kolikrát potřebuješ. Metry se sčítají.',
        ],
        'tips_en': [
            'Count lengths: in a 25 m pool, 4 lengths make 100 metres, which is 10 points.',
            'Swimming goggles change everything: your eyes don\'t sting and breathing out into the water gets much easier.',
            'Rest at the wall as often as you need. The metres add up.',
        ],
        'easier_cs': [
            'Plavání s plaveckou deskou nebo piškotem mezi nohama.',
            'Střídání stylů: na odpočinek se přetoč na znak.',
            'Kratší úseky s pauzou, třeba čtyřikrát 25 metrů místo stovky v kuse.',
        ],
        'easier_en': [
            'Swimming with a kickboard or a pull buoy between your legs.',
            'Switching strokes: roll onto your back for a rest.',
            'Shorter stretches with breaks, say four times 25 metres instead of a hundred in one go.',
        ],
    },
    'running': {
        'technique_cs': [
            'Běž vzpřímeně, s lehkým předklonem z kotníků, a ramena nech volná.',
            'Došlapuj pod sebe, ne daleko před tělo. Kratší a rychlejší kroky šetří kolena.',
            'Ruce pokrč zhruba do pravého úhlu a kmitej jimi dopředu a dozadu, ne přes tělo.',
            'Zapisuješ uběhnuté kilometry podle hodinek nebo aplikace v telefonu.',
        ],
        'technique_en': [
            'Run tall with a slight lean forward from your ankles, shoulders relaxed.',
            'Land under your body, not far out in front. Shorter, quicker steps spare your knees.',
            'Bend your arms to about a right angle and swing them forward and back, not across your body.',
            'You log the kilometres run, from a watch or an app on your phone.',
        ],
        'tips_cs': [
            'Běhej tempem, při kterém by se dalo mluvit. Když nemůžeš popadnout dech, zpomal.',
            'Vzdálenost přidávej pomalu, zhruba o desetinu za týden.',
            'Pořádné běžecké boty jsou lepší investice než cokoli jiného.',
            'V zimě se obleč do vrstev a vezmi si čelovku a něco reflexního.',
        ],
        'tips_en': [
            'Run at a pace at which you could still talk. If you can\'t catch your breath, slow down.',
            'Add distance slowly, about a tenth a week.',
            'Proper running shoes are a better investment than anything else.',
            'In winter, dress in layers and take a head torch and something reflective.',
        ],
        'easier_cs': [
            'Střídání běhu a chůze, třeba minutu běžíš a minutu jdeš. Počítá se celá vzdálenost.',
            'Pomalejší tempo a kratší okruh.',
        ],
        'easier_en': [
            'Run-walk: run for a minute, walk for a minute. The whole distance counts.',
            'A slower pace and a shorter loop.',
        ],
    },
}


def add_guides(apps, schema_editor):
    exercises = apps.get_model('challenges', 'Exercise').objects.filter(challenge__name='Výzva 2027')
    for key, guide in KEY_2_GUIDE.items():
        exercises \
            .filter(key=key) \
            .update(**{field: '\n'.join(items) for field, items in guide.items()})


class Migration(migrations.Migration):
    dependencies = [
        ('challenges', '0012_swimming'),
    ]

    operations = [
        migrations.AddField(
            model_name='exercise',
            name='technique_cs',
            field=models.TextField(blank=True, help_text='One step per line.', verbose_name='technique in Czech'),
        ),
        migrations.AddField(
            model_name='exercise',
            name='technique_en',
            field=models.TextField(blank=True, help_text='One step per line.', verbose_name='technique in English'),
        ),
        migrations.AddField(
            model_name='exercise',
            name='tips_cs',
            field=models.TextField(blank=True, help_text='One tip per line.', verbose_name='beginner tips in Czech'),
        ),
        migrations.AddField(
            model_name='exercise',
            name='tips_en',
            field=models.TextField(blank=True, help_text='One tip per line.', verbose_name='beginner tips in English'),
        ),
        migrations.AddField(
            model_name='exercise',
            name='easier_cs',
            field=models.TextField(
                blank=True,
                help_text='One per line. They are logged as the exercise itself.',
                verbose_name='easier variants in Czech',
            ),
        ),
        migrations.AddField(
            model_name='exercise',
            name='easier_en',
            field=models.TextField(
                blank=True,
                help_text='One per line. They are logged as the exercise itself.',
                verbose_name='easier variants in English',
            ),
        ),
        migrations.RunPython(add_guides, migrations.RunPython.noop),
    ]
