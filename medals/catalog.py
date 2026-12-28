"""Every medal there is: names, what it is for, jokes and thresholds. How each one is measured is in rules.py.

Both languages sit side by side here instead of in locale/, because the English jokes are their own, not translations.
Nobody is told the gender of a player, so the Czech texts avoid it. Leaving a medal out of MEDALS takes it away from
everyone who has it; its drawing is in art.py.
"""
import bisect
import dataclasses
import datetime
from collections.abc import Callable

from django.utils.translation import get_language, ngettext

from challenges import stats

METAL = 'metal'  # for real work
POTATO = 'potato'  # for the ironic kind
STAMP = 'stamp'  # for one particular thing, without levels
FINAL = 'final'  # two that exist only once in a challenge


@dataclasses.dataclass(frozen=True)
class Text:
    cs: str
    en: str

    def __str__(self):
        return self.en if get_language() == 'en' else self.cs


METAL_LEVELS = [
    Text('bronzová medaile', 'bronze medal'),
    Text('stříbrná medaile', 'silver medal'),
    Text('zlatá medaile', 'gold medal'),
    Text('platinová medaile', 'platinum medal'),
    Text('vzácná medaile', 'rare medal'),
    Text('epická medaile', 'epic medal'),
    Text('legendární medaile', 'legendary medal'),
    Text('mýtická medaile', 'mythic medal'),
]
# With every level there is less potato left in it.
POTATO_LEVELS = [
    Text('syrová brambora', 'raw potato'),
    Text('vařená brambora', 'boiled potato'),
    Text('šťouchaná brambora', 'smashed potato'),
    Text('hranolky', 'fries'),
    Text('bramborák', 'potato pancake'),
    Text('bramborová kaše', 'mashed potatoes'),
    Text('kaše z pytlíku', 'instant mash'),
    Text('škrob', 'starch'),
]
# "The challenge awards you …": Czech needs another case.
AWARDED_POTATO_LEVELS = [
    Text('syrovou bramboru', 'a raw potato'),
    Text('vařenou bramboru', 'a boiled potato'),
    Text('šťouchanou bramboru', 'a smashed potato'),
    Text('hranolky', 'fries'),
    Text('bramborák', 'a potato pancake'),
    Text('bramborovou kaši', 'mashed potatoes'),
    Text('kaši z pytlíku', 'instant mash'),
    Text('škrob', 'starch'),
]
LINE_2_LEVEL_NAMES = {
    METAL: METAL_LEVELS,
    POTATO: POTATO_LEVELS,
    STAMP: [Text('razítko', 'stamp')],
}
# The level each of a metal medal's jokes starts at: the lower levels share them, the two highest have their own.
METAL_JOKE_FIRST_LEVELS = [1, 5, 7, 8]

# Swimming in metres, cycling and running in kilometres; a threshold of the Tin Man is how many of these a day covers.
TRIATHLONS = [
    (1, 0.1, 0.1),
    (400, 10, 2.5),
    (750, 20, 5),
    (1500, 40, 10),
    (1900, 90, 21.1),
    (3800, 180, 42.2),
]


def easter_monday(year):
    """The anonymous Gregorian algorithm for Easter Sunday, and a day."""
    a, (b, c) = year % 19, divmod(year, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    j = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * j) // 451
    month, day = divmod(h + j - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1) + datetime.timedelta(days=1)


def exercises(count):
    return ngettext('%(count)s exercise', '%(count)s exercises', count) % {'count': count}


def times(count):
    return stats.format_amount(count, 'reps')


def time(seconds):
    return stats.format_amount(seconds, 's')


def kilometres(count):
    return stats.format_amount(count, 'km')


def metres_as_kilometres(count):
    return kilometres(count / 1000)


def triathlon(number_of_distances):
    if number_of_distances == 1:
        return str(Text('od každého něco', 'a bit of each'))
    swimming, cycling, running = TRIATHLONS[number_of_distances - 1]
    return f"{stats.format_amount(swimming, 'm')} / {kilometres(cycling)} / {kilometres(running)}"


@dataclasses.dataclass(frozen=True)
class Medal:
    key: str
    line: str
    name: Text
    reason: Text  # what a player got it for, with the threshold as {amount}
    jokes: list  # a stamp has one, a metal medal four, a potato one for each of its levels
    condition: Text | None = None  # for the admins' list, where the reason doesn't say it all
    thresholds: list = dataclasses.field(default_factory=lambda: [1])  # by level; None where there is no such level
    format_amount: Callable = str
    date_in_year: Callable | None = None  # the day it is for
    level_names: list | None = None

    @property
    def levels(self):
        return [level for level, threshold in enumerate(self.thresholds, 1) if threshold is not None]

    def level_for(self, value):
        """The highest level the value reaches, or 0."""
        return max((level for level in self.levels if value >= self.thresholds[level - 1]), default=0)

    def date_in(self, challenge):
        """The day the medal is for, the first one since the challenge started."""
        date = self.date_in_year(challenge.start_date.year)
        return date if date >= challenge.start_date else self.date_in_year(challenge.start_date.year + 1)

    def icon(self, level):
        """The drawing among the static files; `manage.py draw_medals` makes them."""
        return f'medals/{self.key}-{level}.png'

    def level_name(self, level):
        return str((self.level_names or LINE_2_LEVEL_NAMES[self.line])[level - 1])

    def amount(self, level):
        return self.format_amount(self.thresholds[level - 1])

    def _fill(self, text, level, challenge):
        return str(text).format(
            amount=self.amount(level),
            fee=challenge.entry_fee,
            minimum=challenge.minimum_points(self.date_in(challenge)) if self.date_in_year else None,
        )

    def reason_for(self, level, challenge):
        return self._fill(self.reason, level, challenge)

    def _joke(self, level):
        if self.line == METAL:
            return self.jokes[bisect.bisect_right(METAL_JOKE_FIRST_LEVELS, level) - 1]
        return self.jokes[self.levels.index(level)]

    def joke_for(self, level, challenge):
        return self._fill(self._joke(level), level, challenge)

    def is_first_with_joke(self, level):
        return level == next(other for other in self.levels if self._joke(other) == self._joke(level))


MEDALS = [
    Medal(
        'attendance', METAL,
        name=Text('Docházka', 'Attendance'),
        condition=Text('Dny se záznamem.', 'Days with a record.'),
        reason=Text('{amount} se záznamem', '{amount} with a record'),
        jokes=[
            Text(
                'Ve škole by za to byla pochvala. Tady je aspoň plíšek.',
                'At school this would earn you a gold star. Here you get a bit of tin.',
            ),
            Text('Fíkus v kanceláři chybí častěji.', 'The office ficus misses more days than this.'),
            Text('Píchačky už zdraví jménem.', 'The time clock says hello by name.'),
            Text('Sto dní. Fíkus mezitím dostal výpověď.', 'A hundred days. The ficus has been let go.'),
        ],
        thresholds=[1, 7, 14, 30, 45, 60, 80, 100], format_amount=stats.days_text,
    ),
    Medal(
        'smorgasbord', METAL,
        name=Text('Švédský stůl', 'Smorgasbord'),
        condition=Text(
            'Různé cviky za jediný den. Cvik se počítá od 5 bodů.',
            'Different exercises in a single day. An exercise counts from 5 points.',
        ),
        reason=Text('{amount} za jediný den', '{amount} in a single day'),
        jokes=[
            Text(
                'Od všeho trochu a pak se nedá hýbat. Přesně jako na svatbě.',
                'A bit of everything, and then nobody can move. Just like a wedding.',
            ),
            Text('Kuchař se přišel podívat, kdo to všechno snědl.', 'The chef came out to see who ate it all.'),
            Text(
                'Došlo i na ozdobu. Petržel prý byla výborná.',
                'Even the garnish is gone. The parsley was excellent, apparently.',
            ),
            Text(
                'Není co sklízet. Kuchař si šel objednat pizzu.',
                'There is nothing left to clear. The chef is ordering a pizza.',
            ),
        ],
        thresholds=[3, 5, 6, 7, 8, 9, 11, 13], format_amount=exercises,
    ),
    Medal(
        'pusher', METAL,
        name=Text('Klikař', 'Push to Open'),
        condition=Text('Dny v kuse s aspoň 20 kliky.', 'Days in a row with at least 20 push-ups.'),
        reason=Text('{amount} v kuse aspoň 20 kliků denně', '{amount} in a row with at least 20 push-ups a day'),
        jokes=[
            Text(
                'Klikařem se člověk nerodí. Dře se na to dvacetkrát denně.',
                'A door takes one push. This takes twenty a day.',
            ),
            Text('Podlaha nabídla tykání.', 'The floor suggested a first-name basis.'),
            Text('Podlaha už má v telefonu vlastní vyzvánění.', 'The floor has its own ringtone by now.'),
            Text(
                'Sto dní v kuse. Dveře se radši otevírají samy.',
                'A hundred days in a row. Doors now open by themselves, out of respect.',
            ),
        ],
        thresholds=[5, 10, 20, 30, 45, 60, 80, 100], format_amount=stats.days_text,
    ),
    Medal(
        'hanging', METAL,
        name=Text('Kareš junior', 'Kareš Junior'),
        condition=Text('Shyby za celou výzvu.', 'Pull-ups over the whole challenge.'),
        reason=Text('{amount} shyb za celou výzvu', 'Pull-ups over the whole challenge: {amount}'),
        jokes=[
            Text(
                'Jan Kareš jich dal přes tisíc za hodinu. Junior na to má celou výzvu.',
                'Jan Kareš did over a thousand in an hour. Junior gets the whole challenge.',
            ),
            Text('Netopýři si dělají poznámky.', 'Bats are taking notes.'),
            Text('Senior začal nervózně zamykat hrazdu.', 'Senior has started locking up the bar.'),
            Text(
                'Vzkaz pro pana Kareše: junior chce převzít firmu.',
                'A message for Mr Kareš: Junior would like to take over the family business.',
            ),
        ],
        thresholds=[50, 150, 300, 600, 1200, 2500, 4000, 6000], format_amount=times,
    ),
    Medal(
        'marathon', METAL,
        name=Text('Maraton na splátky', 'Marathon in Instalments'),
        condition=Text(
            'Naběhané kilometry za celou výzvu. 246 km je Spartathlon, z Atén do Sparty.',
            'Kilometres run over the whole challenge. 246 km is the Spartathlon, from Athens to Sparta.',
        ),
        reason=Text('{amount} běhu za celou výzvu', '{amount} of running over the whole challenge'),
        jokes=[
            Text(
                'Feidippidés to dal naráz a víme, jak dopadl.',
                'Pheidippides did it in one go, and we know how that ended.',
            ),
            Text(
                'Boty mají najeto, prodat už půjdou jen na díly.',
                'With this mileage, the shoes will only sell for parts.',
            ),
            Text(
                'Splátky doběhly, teď naskakují úroky. V kolenou.',
                'The instalments are paid off. Now comes the interest, in the knees.',
            ),
            Text(
                'Feidippidés se ptá, jestli by příště nestačila esemeska.',
                'Pheidippides asks if a text message would do next time.',
            ),
        ],
        thresholds=[10, 21.1, 42.2, 80, 150, 246, 400, 600], format_amount=kilometres,
    ),
    Medal(
        'seaside', METAL,
        name=Text('Na kole k moři', 'Cycling to the Sea'),
        condition=Text(
            'Najeté kilometry za celou výzvu. 200 km je zhruba do Brna, 500 přes celou republiku, 750 z Prahy k Jadranu.',
            'Kilometres cycled over the whole challenge. 200 km is about Prague to Brno, 500 across the country, 750 from Prague to the Adriatic.',
        ),
        reason=Text('{amount} na kole za celou výzvu', '{amount} of cycling over the whole challenge'),
        jokes=[
            Text(
                'Kilometry sedí, směr ne. Všechno kolem komína.',
                "The kilometres are right, the direction isn't. All of it was around the block.",
            ),
            Text(
                'U moře pořád nikdo. Zato kolem komína už je vyjetá kolej.',
                'Still no sea. There is a groove around the block, though.',
            ),
            Text(
                'Podle tachometru už je vidět moře. Podle výhledu pořád sousedův plot.',
                "The odometer says that's the sea. The view says it's still next door's fence.",
            ),
            Text(
                'Jadran minutý o 250 kilometrů. Brzdit se mělo dřív.',
                'Overshot the Adriatic by 250 kilometres. There were brakes.',
            ),
        ],
        thresholds=[25, 50, 100, 200, 350, 500, 750, 1000], format_amount=kilometres,
    ),
    Medal(
        'carp', METAL,
        name=Text('Kapr ve vaně', 'Carp in the Bathtub'),
        condition=Text(
            'Naplavaná vzdálenost za celou výzvu. 34 km je kanál La Manche.',
            'Distance swum over the whole challenge. 34 km is the English Channel.',
        ),
        reason=Text('{amount} plavání za celou výzvu', '{amount} of swimming over the whole challenge'),
        jokes=[
            Text(
                'Kilometr je asi 670 délek vany. Kapr uznale mlčí.',
                'A kilometre is about 670 bathtub lengths. The carp is quietly impressed.',
            ),
            Text('Kapr ukončil kariéru.', 'The carp has retired.'),
            Text('Kapr se vrátil z důchodu. Dělá manažera.', 'The carp is back from retirement, as a manager.'),
            Text(
                'Dvakrát přes La Manche. Mezi prsty už roste blána.',
                'Twice across the Channel. The webbed toes are coming in nicely.',
            ),
        ],
        thresholds=[1000, 3000, 6000, 10000, 20000, 34000, 50000, 75000], format_amount=metres_as_kilometres,
    ),
    Medal(
        'tin_man', METAL,
        name=Text('Plechový muž', 'Tin Man'),
        condition=Text(
            'Plavání, kolo a běh v jednom dni, v kilometrech. Zlatá je sprint, vzácná olympijský triatlon, legendární poloviční a mýtická celý Ironman.',
            'Swimming, cycling and running in one day, in kilometres. Gold is a sprint, rare an Olympic triathlon, legendary a half and mythic a full Ironman.',
        ),
        reason=Text(
            'Plavání, kolo a běh v jednom dni: {amount}',
            'Swimming, cycling and running in one day: {amount}',
        ),
        jokes=[
            Text('Na železo to ještě není, ale plech už drží.', 'Not iron yet, but the tin is holding.'),
            Text(
                'Tohle už je železo. V kovošrotu by za to dali slušnou cenu.',
                'This is iron now. A scrapyard would pay good money for it.',
            ),
            Text('Napůl železo, napůl rýže s kuřetem.', 'Half iron, half chicken and rice.'),
            Text(
                'Celý Ironman. Letištní rám pípá už z parkoviště.',
                'A full Ironman. Airport scanners start beeping from the car park.',
            ),
        ],
        thresholds=[1, 2, 3, None, 4, None, 5, 6], format_amount=triathlon,
    ),
    Medal(
        'patient', METAL,
        name=Text('Anglický pacient', 'The English Patient'),
        condition=Text('Angličáky za jediný den.', 'Burpees in a single day.'),
        reason=Text('{amount} angličák za jediný den', 'Burpees in a single day: {amount}'),
        jokes=[
            Text(
                'Stav stabilizovaný. Pacient leží na zemi a odmítá vstát do dalšího.',
                'In Czech, a burpee is called an Englishman. This one is on the floor and refuses to get up.',
            ),
            Text(
                'Primář svolal konzilium a všichni si šli radši lehnout.',
                'The consultants held a meeting and then all went for a lie-down.',
            ),
            Text(
                'Volala pojišťovna. Chce vědět, kdo tohle dělá dobrovolně.',
                'The insurance company called to ask who does this voluntarily.',
            ),
            Text(
                'Dvě stě angličáků na podlaze. Ambasáda žádá vysvětlení.',
                'Two hundred Englishmen on the floor. The embassy would like a word.',
            ),
        ],
        thresholds=[10, 20, 35, 50, 75, 100, 150, 200], format_amount=times,
    ),
    Medal(
        'carpenter', METAL,
        name=Text('Truhlář', 'Carpenter'),
        condition=Text(
            'Čas v planku za jediný den, klidně na víckrát.',
            'Time in a plank in a single day, in as many goes as it takes.',
        ),
        reason=Text('{amount} planku za jediný den', '{amount} of plank in a single day'),
        jokes=[
            Text(
                'Kdo tvrdí, že život utíká, ještě nestál v prkně.',
                'Whoever says life flies by has never held a plank.',
            ),
            Text('Na zádech by se dala prostřít večeře pro čtyři.', 'That back could seat four for dinner.'),
            Text(
                'Čtvrthodina v prkně. Ikea se ptá na návod.',
                'Fifteen minutes as a plank. Ikea is asking for the instructions.',
            ),
            Text(
                'Dvacet minut. Kůrovec už si to přišel obhlédnout.',
                'Twenty minutes. A woodworm has come round for a viewing.',
            ),
        ],
        thresholds=[120, 180, 300, 420, 600, 720, 900, 1200], format_amount=time,
    ),
    Medal(
        'hundred', METAL,
        name=Text('Kilo', 'A Ton'),
        condition=Text(
            'Opakování jednoho cviku za den, bez výponů. Stovka je kilo, pětistovka pětikilo a tisícovka litr.',
            'Repetitions of one exercise in a day, calf raises aside. A hundred is a ton.',
        ),
        reason=Text('{amount} jeden cvik za jediný den', 'One exercise in a single day: {amount}'),
        jokes=[
            Text('Účtenka přijde zítra při chůzi ze schodů.', 'The receipt comes tomorrow, on the stairs.'),
            Text('Transakce proběhla, kolena ji reklamují.', 'The payment went through, the knees want a refund.'),
            Text(
                'Banka volá, jestli o té platbě tělo ví.',
                'The bank is calling to check that the body authorised this.',
            ),
            Text('Litr za den. A přitom úplně nealko.', 'Ten tons in one day. That usually takes a lorry licence.'),
        ],
        thresholds=[100, 150, 200, 300, 400, 500, 750, 1000], format_amount=times,
    ),
    Medal(
        'rubber', METAL,
        name=Text('Guma', 'Rubber Band'),
        condition=Text('Dny s aspoň 5 minutami protahování.', 'Days with at least 5 minutes of stretching.'),
        reason=Text('{amount} s aspoň 5 minutami protahování', '{amount} with at least 5 minutes of stretching'),
        jokes=[
            Text(
                'Na palce u nohou už je vidět. Dosáhnout na ně je další projekt.',
                'The toes are in sight. Reaching them is the next project.',
            ),
            Text(
                'Tkaničky se odteď zavazují v předklonu a s úsměvem.',
                'Shoelaces are now tied from a forward bend, with a smile.',
            ),
            Text('Na drbání zad už nejsou potřeba futra.', 'Scratching that back no longer takes a door frame.'),
            Text('Při kýchnutí hrozí špagát.', 'Sneeze with care, it may end in the splits.'),
        ],
        thresholds=[3, 7, 14, 30, 45, 60, 80, 100], format_amount=stats.days_text,
    ),
    Medal(
        'overtime', METAL,
        name=Text('Přesčas', 'Overtime'),
        condition=Text(
            'Dny s aspoň dvojnásobkem minima, od 11. dne.',
            'Days with at least double the minimum, from day 11.',
        ),
        reason=Text('{amount} s aspoň dvojnásobkem minima', '{amount} with at least double the minimum'),
        jokes=[
            Text('Neproplácí se a náhradní volno stojí strike.', 'Unpaid, and time off in lieu costs a strike.'),
            Text(
                'Inspekce práce se ptá, jestli je všechno v pořádku.',
                'The labour inspector is asking if everything is all right.',
            ),
            Text('Odbory vyhlásily stávku. Nohy se přidaly.', 'The union has called a strike. Not that kind.'),
            Text(
                'V kanceláři už je postel, kartáček a trvalé bydliště.',
                'The office now has a bed, a toothbrush and a registered address.',
            ),
        ],
        thresholds=[1, 3, 6, 10, 15, 20, 30, 40], format_amount=stats.days_text,
    ),
    Medal(
        'clean_record', METAL,
        name=Text('Čistý rejstřík', 'Clean Record'),
        condition=Text('Dny v řadě bez striku, od 11. dne.', 'Days in a row without a strike, from day 11.'),
        reason=Text('{amount} v řadě bez striku', '{amount} in a row without a strike'),
        jokes=[
            Text(
                'Výpis na počkání. Na úřadě s ním nic nevyřídíš, ale vypadá pěkně.',
                'Issued while you wait. No office will accept it, but it looks nice.',
            ),
            Text(
                'Svatozář je v ceně, leštění si hradí hráč.',
                "The halo is included, polishing is at the player's expense.",
            ),
            Text('Vatikán si vyžádal videozáznam.', 'The Vatican has asked for the footage.'),
            Text(
                'Sto dní bez striku. Andělé si stěžují na nekalou konkurenci.',
                'A hundred days without a strike. The angels are complaining of unfair competition.',
            ),
        ],
        thresholds=[7, 14, 21, 30, 45, 60, 80, 100], format_amount=stats.days_text,
    ),
    Medal(
        'lazarus', METAL,
        name=Text('Lazar', 'Lazarus'),
        condition=Text(
            'Na konci měsíce dva striky, prvního zase nula.',
            'Two strikes at the end of a month, none on the first.',
        ),
        reason=Text(
            'Na konci měsíce dva striky, prvního zase nula ({amount})',
            'Two strikes at the end of a month, none on the first ({amount})',
        ),
        jokes=[
            Text(
                'Kámen odvalen, hrob vrácen v původním stavu.',
                'Stone rolled away, tomb returned in its original condition.',
            ),
            Text('Hrobník už to bere osobně.', 'The gravedigger is starting to take it personally.'),
            Text(
                'Potřetí. Hrobník začal účtovat storno.',
                'Third time. The gravedigger now charges a cancellation fee.',
            ),
            Text('Počtvrté. Kočky se přihlásily na školení.', 'Fourth time. Cats have signed up for the course.'),
        ],
        thresholds=[None, None, 1, None, 2, None, 3, 4], format_amount=times,
    ),
    Medal(
        'chicken_leg', POTATO,
        name=Text('Chicken leg', 'Chicken Leg'),
        condition=Text(
            'Dny v kuse se záznamem, ale bez jediného cviku na nohy. Za nohy se počítají dřepy, bulharské dřepy, výpony, angličáky, běh i kolo.',
            'Days in a row with a record but no leg exercise. Squats, split squats, calf raises, burpees, running and cycling count as legs.',
        ),
        reason=Text('{amount} v kuse bez jediného cviku na nohy', '{amount} in a row without a single leg exercise'),
        jokes=[
            Text(
                'Tři dny bez nohou. Zatím se to dá svést na rozvrh.',
                'Three days without legs. It can still be blamed on the schedule.',
            ),
            Text(
                'Pět dní. Nohy se ptají, jestli něco provedly.',
                'Five days. The legs are asking if they did something wrong.',
            ),
            Text('Týden. Nahoře Rambo, dole Bambi.', 'A week. Rambo upstairs, Bambi downstairs.'),
            Text(
                'Deset dní. Kalhoty se nosí už jen ze slušnosti.',
                'Ten days. Trousers are now worn purely out of politeness.',
            ),
            Text(
                'Dva týdny. Čápi posílají přihlášku do spolku.',
                'Two weeks. The storks have sent a membership form.',
            ),
            Text('Tři týdny. Podává se s kaší.', 'Three weeks. Best served with mash.'),
            Text(
                'Měsíc. Drůbežárna posílá náborový leták.',
                'A month. The poultry farm has sent a recruitment leaflet.',
            ),
            Text('Šest týdnů. Takhle začínaly velryby.', 'Six weeks. This is how whales got started.'),
        ],
        thresholds=[3, 5, 7, 10, 14, 21, 30, 45], format_amount=stats.days_text,
    ),
    Medal(
        'accounting', POTATO,
        name=Text('Kreativní účetnictví', 'Creative Accounting'),
        condition=Text(
            'Tři a víc uplynulých dní zapsaných v jeden den.',
            'Three or more past days written down in one day.',
        ),
        reason=Text(
            'Tři a víc dní zapsaných najednou ({amount})',
            'Three or more days written down at once ({amount})',
        ),
        jokes=[
            Text(
                'Tři dny zapsané najednou. Uzávěrka, jak má být, jen chybí účtenky.',
                'Three days written down at once. The books are closed, only the receipts are missing.',
            ),
            Text(
                'Podruhé. Jednou je náhoda, dvakrát je účetní období.',
                'The second time. Once is a coincidence, twice is a fiscal period.',
            ),
            Text(
                'Potřetí. Kliky se tu vykazují zpětně, jako služební cesty.',
                'The third time. Push-ups are claimed in arrears here, like travel expenses.',
            ),
            Text(
                'Popáté. Auditor prosí aspoň o jednoho svědka.',
                'The fifth time. The auditor would settle for a single witness.',
            ),
            Text(
                'Posedmé. Propiska má natrénováno víc než biceps.',
                'The seventh time. The pen is in better shape than the biceps.',
            ),
            Text(
                'Podesáté. Kliky jsou prý v příloze č. 3. Příloha č. 3 chybí.',
                'The tenth time. The push-ups are in Appendix 3. Appendix 3 is missing.',
            ),
            Text(
                'Počtrnácté. Všechno sedí na korunu, a to je právě podezřelé.',
                "The fourteenth time. It adds up to the penny, which is exactly what's suspicious.",
            ),
            Text(
                'Poosmnácté. Sídlo výzvy se přesouvá na Kypr.',
                'The eighteenth time. The challenge is moving its headquarters to Cyprus.',
            ),
        ],
        thresholds=[1, 2, 3, 5, 7, 10, 14, 18], format_amount=times,
    ),
    Medal(
        'rest_day', POTATO,
        name=Text('Restday', 'Rest Day'),
        condition=Text(
            'Dva prázdné dny po sobě a třetí zase splněno, od 11. dne.',
            'Two empty days in a row and the third one done again, from day 11.',
        ),
        reason=Text(
            'Dva prázdné dny po sobě a třetí zase splněno ({amount})',
            'Two empty days in a row and the third one done again ({amount})',
        ),
        jokes=[
            Text(
                'Dva dny volna za dva striky. Dražší wellness v republice nenajdeš.',
                'Two days off for two strikes. There is no pricier spa in the country.',
            ),
            Text(
                'Podruhé. Sval prý roste v klidu, takže tenhle už musí být obrovský.',
                'The second time. Muscles are said to grow at rest, so this one must be enormous.',
            ),
            Text('Potřetí. Odbory by to nevyjednaly líp.', 'The third time. No union could have negotiated better.'),
            Text(
                'Počtvrté. Odpočinek na profesionální úrovni, cvičení zůstává koníčkem.',
                'The fourth time. Resting at a professional level, exercise remains a hobby.',
            ),
        ],
        thresholds=[None, 1, None, 2, None, 3, None, 4], format_amount=times,
    ),
    Medal(
        'couch', POTATO,
        name=Text('Jednou nahoře, jednou na gauči', 'One Day Up, One Day on the Couch'),
        condition=Text(
            'Dvojnásobek minima a hned další den strike.',
            'Double the minimum and a strike the very next day.',
        ),
        reason=Text(
            'Dvojnásobek minima a hned další den strike ({amount})',
            'Double the minimum and a strike the very next day ({amount})',
        ),
        jokes=[
            Text(
                'Jeden den dvojnásobek, druhý den strike. Průměr vychází krásně.',
                'Double one day, a strike the next. The average looks lovely.',
            ),
            Text(
                'Podruhé. Stejným tempem se opravovala D1.',
                'The second time. Motorways get repaired at the same pace.',
            ),
            Text(
                'Potřetí. Kardiolog by ten graf poslal na další vyšetření.',
                'The third time. A cardiologist would send this chart for further tests.',
            ),
            Text(
                'Počtvrté. V gauči je důlek, v tabulce taky.',
                'The fourth time. There is a dent in the couch, and one in the board.',
            ),
        ],
        thresholds=[None, 1, None, 2, None, 3, None, 4], format_amount=times,
    ),
    Medal(
        'exactly', POTATO,
        name=Text('Ani o klik víc', 'Not One Push-up More'),
        condition=Text(
            'Dny splněné přesně, nejvýš 2 body nad minimum.',
            'Days done exactly, at most 2 points over the minimum.',
        ),
        reason=Text('{amount} splněných přesně na minimum', '{amount} done exactly to the minimum'),
        jokes=[
            Text(
                'Třikrát přesně na minimum. Kdo dává víc, kazí ostatním normy.',
                'Exactly the minimum, three times. Anyone doing more is spoiling it for the rest.',
            ),
            Text(
                'Popáté. Klik navíc by se stejně nikde neproplatil.',
                "The fifth time. An extra push-up wouldn't be reimbursed anyway.",
            ),
            Text(
                'Podesáté. To už není lenost, to je přesné strojírenství.',
                "The tenth time. This isn't laziness, it's precision engineering.",
            ),
            Text(
                'Popatnácté. Lékárník by nevážil pečlivěji.',
                "The fifteenth time. A pharmacist wouldn't weigh it more carefully.",
            ),
            Text(
                'Pětadvacátý den. Švýcaři se ptají, kdo to seřizoval.',
                'Day twenty-five. The Swiss are asking who calibrated this.',
            ),
            Text('Pětatřicátý den. Na co není papír, to se necvičí.', 'Day thirty-five. No paperwork, no push-up.'),
            Text(
                'Padesátý den. Slovo rezerva zmizelo ze slovníku.',
                'Day fifty. The word "spare" is gone from the dictionary.',
            ),
            Text(
                'Sedmdesátý den. V Sèvres uvolňují místo vedle etalonu kilogramu.',
                'Day seventy. In Sèvres they are clearing a spot next to the standard kilogram.',
            ),
        ],
        thresholds=[3, 5, 10, 15, 25, 35, 50, 70], format_amount=stats.days_text,
    ),
    Medal(
        'broken_record', POTATO,
        name=Text('Ohraná deska', 'Broken Record'),
        condition=Text(
            'Dny v kuse jen s jedním a tím samým cvikem.',
            'Days in a row with one and the same exercise only.',
        ),
        reason=Text('{amount} v kuse jen jeden a ten samý cvik', '{amount} in a row with one and the same exercise'),
        jokes=[
            Text(
                'Tři dny jediný cvik. Ještě se to dá vydávat za specializaci.',
                'Three days of a single exercise. It still passes for specialisation.',
            ),
            Text(
                'Pět dní. Ostatních dvanáct cviků si myslí, že je chyba v nich.',
                "Five days. The other twelve exercises think it's their fault.",
            ),
            Text(
                'Týden. Soused zdola už ten rytmus zná nazpaměť.',
                'A week. The neighbour downstairs knows the rhythm by heart.',
            ),
            Text(
                'Deset dní. Ten jeden sval už chce vlastní číslo na dresu.',
                'Ten days. That one muscle wants its own number on the jersey.',
            ),
            Text(
                'Dva týdny. Jedna písnička, jeden interpret, jeden sval.',
                'Two weeks. One song, one artist, one muscle.',
            ),
            Text(
                'Tři týdny. Zbytek těla podal žádost o přeložení.',
                'Three weeks. The rest of the body has applied for a transfer.',
            ),
            Text(
                'Měsíc. Z těla je jeden sval a jeho doprovod.',
                "A month. What's left is one muscle and its entourage.",
            ),
            Text(
                'Šest týdnů. Sval se osamostatnil a hledá si vlastní byt.',
                'Six weeks. The muscle has gone independent and is looking for its own flat.',
            ),
        ],
        thresholds=[3, 5, 7, 10, 14, 21, 30, 45], format_amount=stats.days_text,
    ),
    Medal(
        'cinderella', POTATO,
        name=Text('Popelka', 'Cinderella'),
        condition=Text(
            'Den uložený naposledy mezi 23. hodinou a půlnocí.',
            'A day last saved between 11 pm and midnight.',
        ),
        reason=Text(
            'Zapsáno mezi 23. hodinou a půlnocí ({amount})',
            'Written down between 11 pm and midnight ({amount})',
        ),
        jokes=[
            Text(
                'Zapsáno těsně před půlnocí. Střevíček sedí, kliky snad taky.',
                'Written down just before midnight. The slipper fits, and hopefully so do the push-ups.',
            ),
            Text(
                'Potřetí. Kočár čeká s nastartovaným motorem.',
                'The third time. The carriage is waiting with its engine running.',
            ),
            Text(
                'Pošesté. Princ šel spát, tady se ještě dřepuje.',
                'The sixth time. The prince has gone to bed, the squats go on.',
            ),
            Text(
                'Podesáté. Holubi přebrali hrách, popel i výmluvy.',
                'The tenth time. The doves have sorted the peas, the ashes and the excuses.',
            ),
            Text(
                'Popatnácté. Dýně žádá o pevnou pracovní dobu.',
                'The fifteenth time. The pumpkin is asking for regular working hours.',
            ),
            Text(
                'Podvacáté. Kmotřička si ve 22:00 vypíná telefon.',
                'The twentieth time. The fairy godmother switches her phone off at ten.',
            ),
            Text(
                'Poosmadvacáté. Hodiny na věži chtějí příplatek za noční.',
                'The twenty-eighth time. The tower clock wants a night-shift bonus.',
            ),
            Text(
                'Počtyřicáté. Ples skončil, uklízečka prosí zvednout nohy.',
                'The fortieth time. The ball is over, the cleaner is asking everyone to lift their feet.',
            ),
        ],
        thresholds=[1, 3, 6, 10, 15, 20, 28, 40], format_amount=times,
    ),
    Medal(
        'round_numbers', POTATO,
        name=Text('Od oka', 'Give or Take'),
        condition=Text(
            'Dny v kuse, kdy jdou všechna opakování dělit deseti.',
            'Days in a row when every count of repetitions divides by ten.',
        ),
        reason=Text('{amount} v kuse samá kulatá čísla', '{amount} in a row of nothing but round numbers'),
        jokes=[
            Text(
                'Pět dní samých kulatých čísel. Zatím to může být náhoda.',
                'Five days of nothing but round numbers. It could still be a coincidence.',
            ),
            Text('Týden. Statistik zvedá obočí.', 'A week. A statistician raises an eyebrow.'),
            Text('Deset dní. I ten počet dní je kulatý.', 'Ten days. Even the number of days is round.'),
            Text(
                'Dva týdny. Číslo 47 v téhle domácnosti neexistuje.',
                'Two weeks. The number 47 does not exist in this household.',
            ),
            Text(
                'Tři týdny. Buď výborná disciplína, nebo výborný odhad.',
                'Three weeks. Either excellent discipline or excellent guesswork.',
            ),
            Text(
                'Měsíc. Vesmír směřuje k chaosu, tenhle zápis ne.',
                "A month. The universe tends towards chaos, this record doesn't.",
            ),
            Text(
                'Pětačtyřicet dní. Do tabulky přibude sloupec „plus minus“.',
                'Forty-five days. The board is getting a "plus or minus" column.',
            ),
            Text('Šedesát dní. Pí se odteď rovná třem.', 'Sixty days. From now on, pi equals three.'),
        ],
        thresholds=[5, 7, 10, 14, 21, 30, 45, 60], format_amount=stats.days_text,
    ),
    Medal(
        'cat', POTATO,
        name=Text('Kočka na topení', 'Cat on the Radiator'),
        condition=Text(
            'Celé minimum jen protahováním, od 11. dne.',
            'The whole minimum done by stretching, from day 11.',
        ),
        reason=Text('Celé minimum jen protahováním ({amount})', 'The whole minimum done by stretching ({amount})'),
        jokes=[
            Text(
                'Celé minimum protahováním. Kočky to dělají odjakživa a body za to nemají.',
                'The whole minimum by stretching. Cats have always done it, and get no points.',
            ),
            Text(
                'Potřetí. Zbývá začít shazovat věci ze stolu.',
                'The third time. Next up: pushing things off the table.',
            ),
            Text(
                'Popáté. Nejslunnější místo na koberci je obsazené.',
                'The fifth time. The sunniest spot on the carpet is taken.',
            ),
            Text(
                'Poosmé. Sprint přijde, až někdo otevře konzervu.',
                'The eighth time. The sprint comes when someone opens a tin.',
            ),
            Text(
                'Podvanácté. Ostatní cviky se berou na vědomí a ignorují.',
                'The twelfth time. Other exercises are noted and ignored.',
            ),
            Text(
                'Poosmnácté. Veterinář je s formou spokojený.',
                'The eighteenth time. The vet is pleased with the form.',
            ),
            Text(
                'Popětadvacáté. Rozsah už dovolí spát v krabici od bot.',
                'The twenty-fifth time. Flexible enough to sleep in a shoebox.',
            ),
            Text(
                'Počtyřicáté. Zbývá osm životů a nula kliků.',
                'The fortieth time. Eight lives left, and zero push-ups.',
            ),
        ],
        thresholds=[1, 3, 5, 8, 12, 18, 25, 40], format_amount=times,
    ),
    Medal(
        'sixth_sense', POTATO,
        name=Text('Šestý smysl', 'The Sixth Sense'),
        condition=Text('Dny zapsané po vyřazení ze hry.', 'Days logged after being eliminated.'),
        reason=Text('{amount} zapsaných až po vyřazení', '{amount} logged after being eliminated'),
        jokes=[
            Text(
                'Třetí den po vyřazení pořád zapisuje. Vidí mrtvé kliky.',
                'Three days after being eliminated and still logging. Sees dead push-ups.',
            ),
            Text(
                'Týden. Všichni to vědí, jen se to bojí říct.',
                "A week. Everyone knows, they're just afraid to say it.",
            ),
            Text('Dva týdny. Duch soutěže, a to doslova.', 'Two weeks. The spirit of the challenge, literally.'),
            Text(
                'Tři týdny. Z tabulky se po půlnoci ozývají dřepy.',
                'Three weeks. After midnight, squats can be heard from the board.',
            ),
            Text(
                'Měsíc. Takovou docházku nemá skoro nikdo ze živých.',
                'A month. Hardly anyone alive has attendance like this.',
            ),
            Text(
                'Pětačtyřicet dní. Pozvaný exorcista už cvičí taky.',
                'Forty-five days. The exorcist has started working out too.',
            ),
            Text(
                'Dva měsíce. Do pravidel se připisuje posmrtný život.',
                'Two months. An afterlife is being added to the rules.',
            ),
            Text('Osmdesátý den. Kdo tu vlastně vypadl?', 'Day eighty. Who was it that got eliminated again?'),
        ],
        thresholds=[3, 7, 14, 21, 30, 45, 60, 80], format_amount=stats.days_text,
    ),
    Medal(
        'monday', POTATO,
        name=Text('Od pondělka', 'Starting Monday'),
        condition=Text('Strike v neděli a v pondělí splněno.', 'A strike on Sunday and Monday done.'),
        reason=Text(
            'Strike v neděli a v pondělí splněno ({amount})',
            'A strike on Sunday and Monday done ({amount})',
        ),
        jokes=[
            Text('V neděli nic, v pondělí nový život.', 'Nothing on Sunday, a new life on Monday.'),
            Text(
                'Druhý nový život. Ten minulý nestihl ani vychladnout.',
                "The second new life. The last one hadn't even gone cold.",
            ),
            Text(
                'Třetí nový začátek. Skončit se zatím nepovedlo ani jednou.',
                "The third fresh start. Quitting hasn't worked out even once.",
            ),
            Text(
                'Popáté. Tohle pondělí už platí doopravdy, jako ta čtyři předtím.',
                'The fifth time. This Monday is for real, just like the four before it.',
            ),
        ],
        thresholds=[None, 1, None, 2, None, 3, None, 5], format_amount=times,
    ),
    Medal(
        'sponsor', STAMP,
        name=Text('Generální partner', 'Title Sponsor'),
        condition=Text(
            'Zaplacené startovné, vyřazení a ani jeden záznam. Nahrazuje Předsevzetí.',
            'Entry fee paid, eliminated and not a single record. Replaces Resolution.',
        ),
        reason=Text(
            'Zaplacené startovné, vyřazení a ani jeden záznam',
            'Entry fee paid, eliminated and not a single record',
        ),
        jokes=[Text(
            'Vklad {fee} Kč, výkon nula. Výzva děkuje svému generálnímu partnerovi.',
            '{fee} CZK in, zero push-ups out. The challenge thanks its title sponsor.',
        )],
    ),
    Medal(
        'first_out', STAMP,
        name=Text('První na baru', 'First to the Bar'),
        condition=Text(
            'První vyřazení ve výzvě. Generální partneři se nepočítají.',
            "The first one eliminated. Title sponsors don't count.",
        ),
        reason=Text('První vyřazení ve výzvě', 'The first one eliminated'),
        jokes=[Text('Někdo musel jít napřed a zabrat stůl.', 'Someone had to go ahead and get a table.')],
    ),
    Medal(
        'resolution', STAMP,
        name=Text('Předsevzetí', 'Resolution'),
        reason=Text('Vyřazení ještě v lednu', 'Eliminated while it was still January'),
        jokes=[Text(
            'Na novoroční předsevzetí slušný nadprůměr.',
            "For a New Year's resolution, comfortably above average.",
        )],
    ),
    Medal(
        'hangover', STAMP,
        name=Text('Kocovina', 'Hangover'),
        reason=Text('Záznam z 1. ledna', 'A record from 1 January'),
        jokes=[Text('Hlava bolela všechny. Tady aspoň i ruce.', "Everyone's head hurt. Here, so did the arms.")],
        date_in_year=lambda year: datetime.date(year, 1, 1),
    ),
    Medal(
        'answer', STAMP,
        name=Text('Odpověď na všechno', 'The Answer to Everything'),
        reason=Text('Den s přesně 42 body', 'A day with exactly 42 points'),
        jokes=[Text(
            'Odpověď na život, vesmír a vůbec. Od 8. dne už ale ne na denní minimum.',
            'The answer to life, the universe and everything. From day 8, just not to the daily minimum.',
        )],
    ),
    Medal(
        'valentine', STAMP,
        name=Text('Valentýn na podlaze', 'Valentine on the Floor'),
        reason=Text('Splněno 14. února, minimum {minimum}', '14 February done, minimum {minimum}'),
        jokes=[Text('S podlahou to začíná být vážné.', 'Things with the floor are getting serious.')],
        date_in_year=lambda year: datetime.date(year, 2, 14),
    ),
    Medal(
        'easter', STAMP,
        name=Text('Pomlázka', 'Easter Whip'),
        reason=Text('Splněno na Velikonoční pondělí, minimum {minimum}', 'Easter Monday done, minimum {minimum}'),
        jokes=[Text(
            'Navzdory beránkovi, vajíčkům i slivovici u sousedů.',
            "Despite the lamb cake, the eggs and the neighbours' slivovitz.",
        )],
        date_in_year=easter_monday,
    ),
    Medal(
        'april', STAMP,
        name=Text('Apríl', 'April Fool'),
        reason=Text('Pořád ve hře 1. dubna', 'Still in on 1 April'),
        jokes=[Text(
            'Minimum je {minimum} bodů denně. Kéž by to byl vtip.',
            'The minimum is {minimum} points a day. If only that were a joke.',
        )],
        date_in_year=lambda year: datetime.date(year, 4, 1),
    ),
    Medal(
        'fourth', FINAL,
        name=Text('Bramborová medaile', 'Potato Medal'),
        reason=Text('Čtvrté místo v celé výzvě', 'Fourth place in the whole challenge'),
        jokes=[Text(
            'Jediná brambora tady, která je doopravdy za sport.',
            'The only potato here that is actually for sport.',
        )],
        level_names=[Text('zlatá brambora', 'golden potato')],
    ),
    Medal(
        'champion', FINAL,
        name=Text('Mr. Paralympia', 'Mr. Paralympia'),
        reason=Text('Poslední ve hře', 'The last one standing'),
        jokes=[Text('Všichni ostatní si šli lehnout dřív.', 'Everyone else went to lie down sooner.')],
        level_names=METAL_LEVELS[-1:],
    ),
]
KEY_2_MEDAL = {medal.key: medal for medal in MEDALS}
