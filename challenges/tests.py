import datetime
import importlib
from decimal import Decimal

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation

from challenges.models import Challenge, Entry, Exercise, Participant
from challenges.standings import build_scoreboard
from challenges.stats import (
    CHALLENGE, MONTH, QUARTER, WARMUP, YEAR, Filters, Stats, format_amount, period_bounds, previous_bounds, ranking,
)

TOKEN = 'test-token'


def days_ago(days):
    return timezone.localdate() - datetime.timedelta(days=days)


class ExerciseMigrationTests(TestCase):
    def test_2027_exercises(self):
        exercises = Exercise.objects \
            .filter(challenge__name='Výzva 2027') \
            .values_list('key', 'points_per_unit', 'unit', 'whole_points')
        self.assertEqual(list(exercises), [
            ('pushups', Decimal(1), 'reps', False),
            ('squats', Decimal(1), 'reps', False),
            ('situps', Decimal(2), 'reps', False),
            ('pullups', Decimal(4), 'reps', False),
            ('dips', Decimal(3), 'reps', False),
            ('plank', Decimal('0.2'), 's', False),
            ('calfraises', Decimal('0.5'), 'reps', True),
            ('burpees', Decimal(3), 'reps', False),
            ('swimming', Decimal('0.1'), 'm', False),
            ('cycling', Decimal(5), 'km', False),
            ('stretching', Decimal(1), 'min', False),
            ('running', Decimal(20), 'km', False),
        ])


class ChallengeMigrationTests(TestCase):
    def test_2027_starts_on_new_years_day(self):
        self.assertEqual(Challenge.objects.get(name='Výzva 2027').start_date, datetime.date(2027, 1, 1))

    def test_2027_costs_60_with_the_split_in_the_rules(self):
        challenge = Challenge.objects.get(name='Výzva 2027')
        self.assertEqual(challenge.entry_fee, 60)
        self.assertIn('startovné 60 Kč. Z toho 50 Kč jde do výhry pro vítěze a 10 Kč na provoz', challenge.rules_cs)
        self.assertIn('60 CZK entry fee. 50 CZK of it goes to the winner and 10 CZK to running', challenge.rules_en)


class EntryPointsTests(TestCase):
    def test_whole_points_round_down(self):
        calf_raises = Exercise.objects.get(challenge__name='Výzva 2027', key='calfraises')
        plank = Exercise.objects.get(challenge__name='Výzva 2027', key='plank')
        swimming = Exercise.objects.get(challenge__name='Výzva 2027', key='swimming')
        cycling = Exercise.objects.get(challenge__name='Výzva 2027', key='cycling')
        stretching = Exercise.objects.get(challenge__name='Výzva 2027', key='stretching')
        cases = [
            (calf_raises, '3', 1), (calf_raises, '4', 2), (calf_raises, '1', 0), (plank, '7', Decimal('1.4')),
            (swimming, '1000', 100), (swimming, '25', Decimal('2.5')), (cycling, '12.5', Decimal('62.5')),
            (stretching, '15', 15),
        ]
        for exercise, amount, points in cases:
            with self.subTest(exercise=exercise.key, amount=amount):
                self.assertEqual(Entry(exercise=exercise, amount=Decimal(amount)).points, points)


@override_settings(SYNC_TOKEN=TOKEN)
class SyncApiTests(TestCase):
    def setUp(self):
        # The 2027 challenge from the migrations starts later, so it would be the current one.
        Challenge.objects.all().delete()
        self.challenge = Challenge.objects.create(
            name='Test',
            start_date=days_ago(20),
            adaptation_days=100,  # no strikes, so the challenge can't end
            edit_days=5,
            entry_fee=50,
            bank_account='670100-2210457032/6210',
            rules_cs='-',
            rules_en='-',
        )
        self.pushups = self.create_exercise('Kliky', 'pushups')
        self.running = self.create_exercise('Běh', 'running', unit='km')
        self.plank = self.create_exercise('Prkno', '')
        User = get_user_model()
        self.anna = User.objects.create_user('Anna@Example.cz', is_approved=True)
        self.boris = User.objects.create_user('boris@example.cz', is_approved=True)
        User.objects.create_user('admin@example.cz', is_staff=True)
        User.objects.create_user('waiting@example.cz')
        User.objects.create_user('gone@example.cz', is_approved=True, is_active=False)
        self.anna_participant = Participant.objects.create(
            challenge=self.challenge,
            user=self.anna,
            has_paid=True,
            paid_at=timezone.now(),
        )
        self.boris_participant = Participant.objects.create(challenge=self.challenge, user=self.boris)

    def create_exercise(self, name, key, unit='reps'):
        return Exercise.objects.create(
            challenge=self.challenge,
            name_cs=name,
            name_en=name,
            key=key,
            points_per_unit=1,
            unit=unit,
        )

    def create_entry(self, participant, exercise, date, amount):
        return Entry.objects.create(participant=participant, exercise=exercise, date=date, amount=Decimal(amount))

    def get(self, **params):
        return self.client.get(reverse('api_sync'), params, headers={'Authorization': f'Bearer {TOKEN}'})

    def post(self, entries):
        return self.client.post(
            reverse('api_sync'),
            {'entries': entries},
            content_type='application/json',
            headers={'Authorization': f'Bearer {TOKEN}'},
        )

    def post_pushups(self, date):
        entry = {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': date.isoformat(), 'amount': 5}
        return self.post([entry]).json()['results'][0]

    def amount_of(self, exercise, date):
        return Entry.objects \
            .filter(participant=self.anna_participant, exercise=exercise, date=date) \
            .values_list('amount', flat=True) \
            .first()

    @override_settings(SYNC_TOKEN='')
    def test_is_off_without_token_setting(self):
        self.assertEqual(self.get().status_code, 404)

    def test_needs_the_token(self):
        for headers in [{}, {'Authorization': 'Bearer wrong'}, {'Authorization': TOKEN}]:
            with self.subTest(headers=headers):
                for response in [
                    self.client.get(reverse('api_sync'), headers=headers),
                    self.client.post(reverse('api_sync'), {}, content_type='application/json', headers=headers),
                ]:
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.json(), {'error': 'unauthorized'})

    def test_get_lists_paid_players_and_their_keyed_entries_since_open_from(self):
        self.create_entry(self.anna_participant, self.pushups, days_ago(1), '40.0')
        self.create_entry(self.anna_participant, self.running, days_ago(2), '5.5')
        self.create_entry(self.anna_participant, self.plank, days_ago(1), '30')  # no key
        self.create_entry(self.anna_participant, self.pushups, days_ago(6), '10')  # locked already
        self.create_entry(self.boris_participant, self.pushups, days_ago(1), '20')  # hasn't paid

        response = self.get()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'today': days_ago(0).isoformat(),
            'challenge': {
                'start_date': days_ago(20).isoformat(),
                'end_date': None,
                'open_from': days_ago(5).isoformat(),
                'edit_days': 5,
                'first_day_minimum': 10,
                'minimum_increment': 5,
                'exercises': [
                    {'key': 'pushups', 'unit': 'reps', 'points_per_unit': '1', 'whole_points': False},
                    {'key': 'running', 'unit': 'km', 'points_per_unit': '1', 'whole_points': False},
                ],
            },
            'approved_emails': ['admin@example.cz', 'anna@example.cz', 'boris@example.cz'],
            'players': ['anna@example.cz'],
            'entries': [
                {'email': 'anna@example.cz', 'exercise': 'running', 'date': days_ago(2).isoformat(), 'amount': '5.5'},
                {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': days_ago(1).isoformat(), 'amount': '40'},
            ],
        })

    def test_get_from(self):
        self.create_entry(self.anna_participant, self.pushups, days_ago(25), '10')  # in the warm-up
        self.create_entry(self.anna_participant, self.pushups, days_ago(10), '20')
        self.create_entry(self.anna_participant, self.pushups, days_ago(1), '30')

        def amounts(**params):
            return [entry['amount'] for entry in self.get(**params).json()['entries']]

        self.assertEqual(amounts(), ['30'])
        self.assertEqual(amounts(**{'from': days_ago(10).isoformat()}), ['20', '30'])
        self.assertEqual(amounts(**{'from': days_ago(30).isoformat()}), ['10', '20', '30'])
        self.assertEqual(self.get(**{'from': 'yesterday'}).status_code, 400)

    def test_warmup_days_stay_open_after_the_start(self):
        self.challenge.start_date = days_ago(2)
        self.challenge.save()

        self.assertEqual(self.get().json()['challenge']['open_from'], days_ago(5).isoformat())
        self.assertEqual(self.post_pushups(days_ago(3)), 'saved')
        self.assertEqual(self.post_pushups(days_ago(6)), 'locked')

    def test_warmup_is_open_before_the_start(self):
        self.challenge.start_date = days_ago(-3)
        self.challenge.save()

        self.assertEqual(self.post_pushups(days_ago(1)), 'saved')
        self.assertEqual(self.post_pushups(days_ago(-1)), 'locked')
        data = self.get().json()

        self.assertEqual(data['challenge']['open_from'], days_ago(5).isoformat())
        self.assertEqual(data['players'], ['anna@example.cz'])
        self.assertEqual(data['entries'], [
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': days_ago(1).isoformat(), 'amount': '5'},
        ])

    def test_nothing_is_open_once_the_challenge_finished(self):
        # Both players get their only allowed strike on the first day, which locked long ago, so they share the win.
        Challenge.objects \
            .filter(pk=self.challenge.pk) \
            .update(adaptation_days=0, strikes_to_eliminate=1)
        Participant.objects.update(has_paid=True, paid_at=None)

        challenge = self.get().json()['challenge']
        self.assertIsNone(challenge['open_from'])
        self.assertEqual(challenge['end_date'], self.challenge.start_date.isoformat())
        self.assertEqual(self.post_pushups(days_ago(0)), 'locked')

    def test_without_a_challenge(self):
        Challenge.objects.all().delete()

        data = self.get().json()

        self.assertIsNone(data['challenge'])
        self.assertEqual(data['players'], [])
        self.assertEqual(data['entries'], [])
        self.assertEqual(len(data['approved_emails']), 3)
        self.assertEqual(self.post_pushups(days_ago(0)), 'invalid')

    def test_post(self):
        self.create_entry(self.anna_participant, self.pushups, days_ago(1), '10')
        self.create_entry(self.anna_participant, self.running, days_ago(1), '3')
        today = days_ago(0).isoformat()

        response = self.post([
            {'email': 'ANNA@example.cz', 'exercise': 'pushups', 'date': today, 'amount': '40'},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': days_ago(1).isoformat(), 'amount': 20},
            {'email': 'anna@example.cz', 'exercise': 'running', 'date': days_ago(2).isoformat(), 'amount': 5.5},
            {'email': 'anna@example.cz', 'exercise': 'running', 'date': days_ago(1).isoformat(), 'amount': '0'},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': days_ago(6).isoformat(), 'amount': 10},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': days_ago(-1).isoformat(), 'amount': 10},
            {'email': 'boris@example.cz', 'exercise': 'pushups', 'date': today, 'amount': 10},
            {'email': 'nobody@example.cz', 'exercise': 'pushups', 'date': today, 'amount': 10},
            {'email': 'anna@example.cz', 'exercise': 'plank', 'date': today, 'amount': 10},
            {'email': 'anna@example.cz', 'exercise': '', 'date': today, 'amount': 10},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': 'today', 'amount': 10},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': today, 'amount': 'many'},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': today, 'amount': -1},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': today, 'amount': 100000},
            {'email': 'anna@example.cz', 'exercise': 'running', 'date': today, 'amount': '5.25'},
            {'email': 'anna@example.cz', 'exercise': 'pushups', 'date': today},
            'pushups',
        ])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'results': ['saved'] * 4 + ['locked'] * 2 + ['invalid'] * 11})
        self.assertEqual(self.amount_of(self.pushups, days_ago(0)), Decimal('40'))
        self.assertEqual(self.amount_of(self.pushups, days_ago(1)), Decimal('20'))
        self.assertEqual(self.amount_of(self.running, days_ago(2)), Decimal('5.5'))
        self.assertIsNone(self.amount_of(self.running, days_ago(1)))
        self.assertEqual(Entry.objects.count(), 3)

    def test_post_needs_json_with_entries(self):
        for body in ['not json', '[]', '{}', '{"entries": 5}']:
            with self.subTest(body=body):
                response = self.client.post(
                    reverse('api_sync'),
                    body,
                    content_type='application/json',
                    headers={'Authorization': f'Bearer {TOKEN}'},
                )
                self.assertEqual(response.status_code, 400)


class WarmupTests(TestCase):
    """Before the start players log at the first day's minimum and can't get a strike."""

    def setUp(self):
        Challenge.objects.all().delete()
        self.challenge = Challenge.objects.create(
            name='Test',
            start_date=days_ago(-3),
            first_day_minimum=10,
            minimum_increment=5,
            adaptation_days=0,  # strikes from the first day
            edit_days=5,
            entry_fee=50,
            bank_account='670100-2210457032/6210',
            rules_cs='-',
            rules_en='-',
        )
        self.pushups = Exercise.objects.create(
            challenge=self.challenge,
            name_cs='Kliky',
            name_en='Push-ups',
            points_per_unit=1,
        )
        self.anna = get_user_model().objects.create_user(
            'anna@example.cz',
            is_approved=True,
            first_name='Anna',
            last_name='Nová',
            birth_year=1990,
            contact_method='email',
        )
        self.participant = Participant.objects.create(
            challenge=self.challenge,
            user=self.anna,
            has_paid=True,
            paid_at=timezone.now() - datetime.timedelta(days=30),
        )
        Participant.objects.filter(pk=self.participant.pk).update(created_at=self.participant.paid_at)
        self.client.force_login(self.anna)

    def log(self, date, amount):
        Entry.objects.create(participant=self.participant, exercise=self.pushups, date=date, amount=amount)

    def standing(self):
        return build_scoreboard(self.challenge, timezone.localdate()).standings[0]

    def test_minimum_stays_at_the_first_days_before_the_start(self):
        start = self.challenge.start_date
        minimums = [self.challenge.minimum_points(start + datetime.timedelta(days=days)) for days in [-30, -1, 0, 1]]

        self.assertEqual(minimums, [10, 10, 10, 15])

    def test_no_strikes_before_the_start(self):
        self.log(days_ago(1), 3)  # below the minimum

        standing = self.standing()

        self.assertEqual((standing.strike_dates, standing.status), ([], 'playing'))
        self.assertEqual(standing.day_state(days_ago(1)), 'warmup')
        self.assertEqual(standing.day_state(days_ago(2)), 'warmup')

    def test_strikes_count_from_the_start_only(self):
        self.challenge.start_date = days_ago(2)
        self.challenge.save()

        standing = self.standing()

        self.assertEqual(standing.strike_dates, [days_ago(2), days_ago(1)])
        self.assertEqual(standing.day_state(days_ago(3)), 'warmup')

    def test_logs_a_warmup_day(self):
        response = self.client.get(reverse('day'))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_warmup'])
        self.assertEqual(response.context['minimum'], 10)
        self.assertEqual([chip['date'] for chip in response.context['chips']], [days_ago(5 - days) for days in range(6)])

        field = f'exercise-{self.pushups.id}'
        self.client.post(reverse('day', args=[days_ago(1).isoformat()]), {field: '12'})
        # Locked, and before the days shown: it must not land on the first open day.
        self.client.post(reverse('day', args=[days_ago(6).isoformat()]), {field: '12'})

        self.assertEqual(list(Entry.objects.values_list('date', 'amount')), [(days_ago(1), Decimal(12))])

    def test_board_shows_warmup_days_with_entries(self):
        self.log(days_ago(9), 20)

        response = self.client.get(reverse('board'))

        columns = response.context['columns']
        self.assertEqual((columns[0]['date'], columns[-1]['date']), (days_ago(9), days_ago(0)))
        self.assertTrue(all(column['is_warmup'] and column['minimum'] == 10 for column in columns))
        cells = response.context['rows'][0]['cells']
        self.assertEqual([cell['state'] for cell in cells[:2]], ['ok', 'warmup'])

    def test_total_counts_the_warmup_until_the_start(self):
        self.log(days_ago(2), 20)
        self.log(days_ago(1), 30)

        self.assertEqual(self.standing().total_points, 50)

    def test_total_counts_only_challenge_days_from_the_start(self):
        self.challenge.start_date = days_ago(1)
        self.challenge.save()
        self.log(days_ago(2), 20)  # warm-up
        self.log(days_ago(1), 30)
        self.log(days_ago(0), 40)

        response = self.client.get(reverse('board'))

        standing = response.context['rows'][0]['standing']
        self.assertEqual(standing.total_points, 70)
        # The warm-up day stays on the board, only out of the total.
        self.assertIn(days_ago(2), [column['date'] for column in response.context['columns']])
        self.assertEqual(standing.points_on(days_ago(2)), 20)
        self.assertContains(response, 'Celkem počítá jen dny výzvy, rozcvičku ne.')

    def test_board_shows_the_nickname_instead_of_the_name(self):
        self.assertContains(self.client.get(reverse('board')), '<b>Anna Nová</b>')

        self.anna.nickname = 'Kulturistka'
        self.anna.save(update_fields=['nickname'])

        response = self.client.get(reverse('board'))
        self.assertContains(response, '<b>Kulturistka</b>')
        self.assertContains(response, '<h4>Anna Nová „Kulturistka“</h4>')


class InviteTests(TestCase):
    """Players can invite friends while they can still join: on the rules and once today's minimum is done."""

    def setUp(self):
        Challenge.objects.all().delete()
        self.challenge = Challenge.objects.create(
            name='Test',
            start_date=days_ago(2),
            first_day_minimum=10,
            minimum_increment=0,
            adaptation_days=10,
            edit_days=5,
            entry_fee=50,
            bank_account='670100-2210457032/6210',
            rules_cs='-',
            rules_en='-',
        )
        self.pushups = Exercise.objects.create(
            challenge=self.challenge, name_cs='Kliky', name_en='Push-ups', points_per_unit=1,
        )
        anna = get_user_model().objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.participant = Participant.objects.create(
            challenge=self.challenge, user=anna, has_paid=True, paid_at=timezone.now(),
        )
        self.client.force_login(anna)

    def log_today(self, amount):
        Entry.objects.create(participant=self.participant, exercise=self.pushups, date=days_ago(0), amount=amount)

    def close_joining(self):
        self.challenge.start_date = days_ago(16)
        self.challenge.save()

    def test_rules_invite_while_joining_is_open(self):
        self.assertContains(self.client.get(reverse('join')), 'data-share')

        self.close_joining()

        self.assertNotContains(self.client.get(reverse('join')), 'data-share')

    def test_my_day_invites_once_todays_minimum_is_done(self):
        self.log_today(9)
        self.assertNotContains(self.client.get(reverse('day')), 'data-share')

        Entry.objects.update(amount=10)
        response = self.client.get(reverse('day'))

        self.assertContains(response, 'data-share')
        self.assertContains(response, 'https://wa.me/?text=')

    def test_my_day_stops_inviting_once_joining_is_closed(self):
        self.close_joining()
        self.log_today(10)

        self.assertNotContains(self.client.get(reverse('day')), 'data-share')


class JoinTests(TestCase):
    """Payment details show up only after joining, so that nobody pays without being in the challenge."""

    def setUp(self):
        Challenge.objects.all().delete()
        self.challenge = Challenge.objects.create(
            name='Test',
            start_date=days_ago(2),
            first_day_minimum=10,
            minimum_increment=0,
            adaptation_days=10,
            edit_days=5,
            entry_fee=50,
            bank_account='670100-2210457032/6210',
            rules_cs='-',
            rules_en='-',
        )
        self.anna = get_user_model().objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.client.force_login(self.anna)

    def test_payment_details_wait_for_joining(self):
        response = self.client.get(reverse('join'))
        self.assertContains(response, 'join-button')
        self.assertNotContains(response, 'class="qr"')
        self.assertNotContains(response, self.challenge.bank_account)

        response = self.client.post(reverse('join'), follow=True)

        self.assertTrue(Participant.objects.filter(challenge=self.challenge, user=self.anna).exists())
        self.assertNotContains(response, 'join-button')
        self.assertContains(response, 'class="qr"')
        self.assertContains(response, self.challenge.bank_account)

    def test_whatsapp_group_shows_after_joining(self):
        url = 'https://chat.whatsapp.com/abc'
        Challenge.objects.update(whatsapp_group_url=url)
        self.assertNotContains(self.client.get(reverse('join')), url)

        self.assertContains(self.client.post(reverse('join'), follow=True), url)

        Challenge.objects.update(whatsapp_group_url='')
        self.assertNotContains(self.client.get(reverse('join')), 'chat.whatsapp.com')

    def test_payment_details_disappear_once_paid(self):
        Participant.objects.create(challenge=self.challenge, user=self.anna, has_paid=True, paid_at=timezone.now())

        response = self.client.get(reverse('join'))

        self.assertNotContains(response, 'class="qr"')
        self.assertNotContains(response, 'join-button')


class ExerciseGuideTests(TestCase):
    """The exercises page shows how to do each exercise of the current challenge, in the player's language."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.client.force_login(self.user)

    def test_every_2027_exercise_has_a_guide_and_a_drawing(self):
        response = self.client.get(reverse('exercises'))

        for card in response.context['cards']:
            exercise = card['exercise']
            with self.subTest(exercise=exercise.key):
                for field in ['technique_cs', 'technique_en', 'tips_cs', 'tips_en', 'easier_cs', 'easier_en']:
                    self.assertTrue(getattr(exercise, field), field)
                if exercise.key != 'stretching':
                    self.assertTrue(exercise.stretches_cs)
                    self.assertEqual(len(exercise.stretches_cs.splitlines()), len(exercise.stretches_en.splitlines()))
                self.assertEqual(card['figure'], f'challenges/figures/{exercise.key}.svg')
        self.assertEqual(len(response.context['cards']), 12)
        self.assertContains(response, 'class="figure"', count=12)
        self.assertContains(response, 'Protažení po cviku', count=11)
        self.assertContains(response, '1 b. za minutu')

    def test_bulgarian_split_squat_from_production_gets_a_guide_and_a_drawing(self):
        """Production has it, added by hand; the tests' database does not."""
        migration = importlib.import_module('challenges.migrations.0014_bulgarian_split_squat_guide')
        Exercise.objects.create(
            challenge=Challenge.objects.get(name='Výzva 2027'), name_cs='Bulharský dřep', name_en='Bulgarian split squat',
            key='bulgariansquats', points_per_unit=2,
        )

        migration.add_guide(django_apps, None)
        response = self.client.get(reverse('exercises'))

        card = next(card for card in response.context['cards'] if card['exercise'].key == 'bulgariansquats')
        self.assertEqual(len(card['exercise'].technique), 4)
        self.assertEqual(card['figure'], 'challenges/figures/bulgariansquats.svg')
        self.assertContains(response, 'každá noha se počítá zvlášť')

    def test_guide_in_the_players_language(self):
        self.assertContains(self.client.get(reverse('exercises')), '<li>Kliky z kolen: tělo zůstává rovné')

        self.user.language = 'en'
        self.user.save()

        self.assertContains(self.client.get(reverse('exercises')), '<li>Knee push-ups: keep your body straight')

    def test_exercise_without_a_guide_or_drawing(self):
        Challenge.objects.all().delete()
        challenge = Challenge.objects.create(
            name='Test', start_date=days_ago(0), entry_fee=50, bank_account='670100-2210457032/6210',
            rules_cs='-', rules_en='-',
        )
        Exercise.objects.create(
            challenge=challenge, name_cs='Hvězdy', name_en='Jumping jacks', key='jacks', points_per_unit=1,
            tips_cs='Skákej.\n\n  Mávej.  \n',
        )

        response = self.client.get(reverse('exercises'))

        self.assertIsNone(response.context['cards'][0]['figure'])
        self.assertContains(response, '<ul><li>Skákej.</li><li>Mávej.</li></ul>', html=False)
        self.assertNotContains(response, 'Jak na to')
        self.assertNotContains(response, 'class="figure"')

    def test_my_day_links_every_exercise_to_its_guide(self):
        challenge = Challenge.objects.get(name='Výzva 2027')
        Participant.objects.create(challenge=challenge, user=self.user, has_paid=True, paid_at=timezone.now())
        Exercise.objects.create(challenge=challenge, name_cs='Hvězdy', name_en='Jumping jacks', points_per_unit=1)
        pushups = challenge.exercises.get(key='pushups')

        response = self.client.get(reverse('day'))

        self.assertContains(response, f'href="{reverse("exercises")}#exercise-{pushups.id}"')
        self.assertContains(response, 'aria-label="Jak na to: Kliky"')
        self.assertContains(response, 'class="guide-link"', count=12)  # not the jumping jacks, which have none
        self.assertContains(self.client.get(reverse('exercises')), f'id="exercise-{pushups.id}"')

    def test_signed_out_visitors_sign_in_first(self):
        self.client.logout()

        self.assertRedirects(
            self.client.get(reverse('exercises')), f'{reverse("account_login")}?next={reverse("exercises")}',
        )


class StatsTests(TestCase):
    """Every player's stats across all challenges, warm-ups included, with filters."""

    def setUp(self):
        Challenge.objects.all().delete()
        self.old = self.create_challenge('Old', datetime.date(2025, 9, 1))
        self.new = self.create_challenge('New', datetime.date(2026, 9, 1))
        User = get_user_model()
        self.anna = User.objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.boris = User.objects.create_user(
            'boris@example.cz', is_approved=True, first_name='Boris', last_name='Malý', birth_year=1990,
            contact_method='email', nickname='Bořek',
        )
        anna_old = self.join(self.old, self.anna)
        anna_new = self.join(self.new, self.anna)
        boris_new = self.join(self.new, self.boris)
        self.log(anna_old, 'pushups', datetime.date(2025, 8, 30), 10)  # warm-up
        self.log(anna_old, 'pushups', datetime.date(2025, 9, 1), 20)
        self.log(anna_old, 'pushups', datetime.date(2025, 9, 2), 30)
        self.log(anna_old, 'running', datetime.date(2025, 9, 2), '5.5')
        self.log(anna_old, 'pushups', datetime.date(2025, 9, 4), 5)
        self.log(anna_new, 'pushups', datetime.date(2026, 8, 31), 40)  # warm-up
        self.log(anna_new, 'running', datetime.date(2026, 9, 1), 2)
        self.log(boris_new, 'pushups', datetime.date(2026, 9, 1), 100)
        self.today = datetime.date(2026, 12, 20)
        self.client.force_login(self.anna)

    def create_challenge(self, name, start_date):
        challenge = Challenge.objects.create(
            name=name, start_date=start_date, entry_fee=50, bank_account='670100-2210457032/6210',
            rules_cs='-', rules_en='-',
        )
        # The same exercises in both, with other names in the new one, as admins rename them.
        suffix = ' (km)' if name == 'New' else ''
        Exercise.objects.create(
            challenge=challenge, name_cs='Kliky', name_en='Push-ups', key='pushups', points_per_unit=1, order=0,
        )
        Exercise.objects.create(
            challenge=challenge, name_cs=f'Běh{suffix}', name_en='Running', key='running', points_per_unit=20,
            unit='km', order=1,
        )
        return challenge

    def join(self, challenge, user):
        return Participant.objects.create(challenge=challenge, user=user, has_paid=True, paid_at=timezone.now())

    def log(self, participant, key, date, amount):
        exercise = participant.challenge.exercises.get(key=key)
        Entry.objects.create(participant=participant, exercise=exercise, date=date, amount=Decimal(amount))

    def stats(self, **filters):
        return Stats(self.anna, Filters(**filters), self.today)

    def test_all_time(self):
        stats = self.stats()

        self.assertEqual((stats.points, stats.challenge_points, stats.warmup_points), (255, 205, 50))
        self.assertEqual(len(stats.days), 6)
        self.assertEqual(stats.best_day, {'date': datetime.date(2025, 9, 2), 'points': 140})
        self.assertEqual(stats.longest_streak, (2, datetime.date(2025, 9, 1), datetime.date(2025, 9, 2)))
        self.assertEqual(stats.average, Decimal('42.5'))

    def test_exercises_add_up_across_challenges_by_key(self):
        with translation.override('cs'):
            rows = self.stats().exercises

        self.assertEqual(
            [(row['name'], row['amount'], row['points'], row['days']) for row in rows],
            [('Běh (km)', '7,5 km', 150, 2), ('Kliky', '105×', 105, 5)],
        )
        self.assertEqual((rows[0]['best_amount'], rows[0]['best_date']), ('5,5 km', datetime.date(2025, 9, 2)))

    def test_challenges(self):
        rows = self.stats().challenges

        self.assertEqual(
            [(row['challenge'].name, row['challenge_points'], row['warmup_points'], row['days']) for row in rows],
            [('New', 40, 40, 2), ('Old', 165, 10, 4)],
        )
        self.assertEqual((rows[0]['players'], rows[1]['players']), (2, 1))

    def test_filters(self):
        cases = [
            ({'phase': WARMUP}, 50),
            ({'phase': CHALLENGE}, 205),
            ({'challenge': self.old}, 175),
            ({'exercise': 'running'}, 150),
            ({'first_date': datetime.date(2026, 1, 1)}, 80),
            ({'first_date': datetime.date(2025, 9, 2), 'last_date': datetime.date(2025, 9, 2)}, 140),
            ({'challenge': self.new, 'phase': WARMUP, 'exercise': 'pushups'}, 40),
        ]
        for filters, points in cases:
            with self.subTest(filters=filters):
                self.assertEqual(self.stats(**filters).points, points)

    def test_ranking(self):
        rows = ranking(Filters())
        self.assertEqual(
            [(row['user'], row['points'], row['days']) for row in rows], [(self.anna, 255, 6), (self.boris, 100, 1)],
        )

        rows = ranking(Filters(challenge=self.new))
        self.assertEqual([(row['user'], row['points']) for row in rows], [(self.boris, 100), (self.anna, 80)])

    def test_chart_goes_by_day_week_or_month(self):
        cases = [
            ({'first_date': datetime.date(2025, 8, 30), 'last_date': datetime.date(2025, 9, 10)}, 'day', 12),
            ({'first_date': datetime.date(2025, 8, 1), 'last_date': datetime.date(2025, 10, 31)}, 'week', 14),
            ({}, 'month', 17),  # August 2025 to today, December 2026
        ]
        for filters, step, count in cases:
            with self.subTest(step=step):
                chart = self.stats(**filters).chart
                self.assertEqual((chart['step'], len(chart['buckets'])), (step, count))

        chart = self.stats(first_date=datetime.date(2025, 8, 30), last_date=datetime.date(2025, 9, 10)).chart
        buckets = chart['buckets']
        self.assertEqual((buckets[0]['warmup'], buckets[0]['challenge']), (10, 0))
        self.assertEqual(
            (buckets[3]['first_date'], buckets[3]['challenge'], buckets[3]['total']), (datetime.date(2025, 9, 2), 140, 140),
        )
        self.assertEqual(buckets[3]['challenge_height'], 70.0)  # of a top of 200

    def test_chart_never_goes_past_today(self):
        chart = self.stats(first_date=datetime.date(2026, 12, 1), last_date=datetime.date(2026, 12, 31)).chart
        self.assertIsNone(chart)  # nothing logged in December

        self.log(self.anna.participants.get(challenge=self.new), 'pushups', self.today, 10)
        chart = self.stats(first_date=datetime.date(2026, 12, 1), last_date=datetime.date(2026, 12, 31)).chart
        self.assertEqual(chart['buckets'][-1]['first_date'], self.today)

    def test_periods(self):
        cases = [
            (period_bounds(MONTH, datetime.date(2026, 2, 14)), ('2026-02-01', '2026-02-28')),
            (period_bounds(QUARTER, datetime.date(2026, 5, 5)), ('2026-04-01', '2026-06-30')),
            (period_bounds(YEAR, datetime.date(2026, 5, 5)), ('2026-01-01', '2026-12-31')),
            (previous_bounds(MONTH, datetime.date(2026, 1, 1)), ('2025-12-01', '2025-12-31')),
            (previous_bounds(QUARTER, datetime.date(2026, 1, 10)), ('2025-10-01', '2025-12-31')),
        ]
        for (first_date, last_date), expected in cases:
            self.assertEqual((first_date.isoformat(), last_date.isoformat()), expected)

    def test_amounts(self):
        cases = [
            ((Decimal(3725), 's'), '1 h 2 min'), ((Decimal(90), 's'), '1 min 30 s'), ((Decimal(120), 's'), '2 min'),
            ((Decimal(45), 's'), '45 s'), ((Decimal('42.2'), 'km'), '42,2 km'), ((Decimal(10), 'km'), '10 km'),
            ((Decimal(1500), 'm'), '1\xa0500 m'), ((Decimal(1234), 'reps'), '1\xa0234×'),
            ((Decimal(45), 'min'), '45 min'), ((Decimal(60), 'min'), '1 h'), ((Decimal(95), 'min'), '1 h 35 min'),
        ]
        with translation.override('cs'):
            for (amount, unit), text in cases:
                self.assertEqual(format_amount(amount, unit), text)

    def test_page_shows_my_stats_and_everyone_else(self):
        response = self.client.get(reverse('stats'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['player'], self.anna)
        self.assertEqual(response.context['stats'].points, 255)
        self.assertEqual([row['user'] for row in response.context['ranking']], [self.anna, self.boris])
        self.assertContains(response, '<option value="%s">Bořek</option>' % self.boris.pk, html=True)
        self.assertContains(response, 'Body po měsících')

    def test_page_shows_another_player_with_the_filters(self):
        response = self.client.get(reverse('stats'), {'player': self.boris.pk, 'challenge': self.new.pk})

        self.assertEqual(response.context['player'], self.boris)
        self.assertEqual(response.context['stats'].points, 100)
        self.assertEqual(response.context['challenges'][0]['challenge'], self.new)
        ranking_url = response.context['ranking'][1]['url']
        self.assertIn(f'challenge={self.new.pk}', ranking_url)
        self.assertIn(f'player={self.anna.pk}', ranking_url)

    def test_page_ignores_filters_that_are_not_valid(self):
        response = self.client.get(
            reverse('stats'), {'player': 999, 'challenge': 'x', 'phase': 'all', 'since': 'nope'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['player'], self.anna)
        self.assertEqual(response.context['stats'].points, 255)

    def test_period_presets_keep_the_other_filters(self):
        today = timezone.localdate()
        first_date, last_date = period_bounds(MONTH, today)

        response = self.client.get(reverse('stats'), {'exercise': 'pushups', 'since': first_date, 'until': last_date})

        presets = response.context['presets']
        self.assertEqual([preset['is_on'] for preset in presets], [False, True, False, False, False])
        self.assertEqual(presets[0]['url'], '?exercise=pushups')
        self.assertContains(response, 'Tady zatím nic zapsaného není.')

    def test_a_player_who_never_played_sees_the_others(self):
        cyril = get_user_model().objects.create_user(
            'cyril@example.cz', is_approved=True, first_name='Cyril', last_name='Nový', birth_year=1990,
            contact_method='email',
        )
        self.client.force_login(cyril)

        response = self.client.get(reverse('stats'))

        self.assertEqual(response.context['player'], cyril)
        self.assertTrue(response.context['stats'].is_empty)
        self.assertEqual(len(response.context['ranking']), 2)
