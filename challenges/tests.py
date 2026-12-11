import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from challenges.models import Challenge, Entry, Exercise, Participant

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
            ('running', Decimal(20), 'km', False),
        ])


class EntryPointsTests(TestCase):
    def test_whole_points_round_down(self):
        calf_raises = Exercise.objects.get(challenge__name='Výzva 2027', key='calfraises')
        plank = Exercise.objects.get(challenge__name='Výzva 2027', key='plank')
        cases = [(calf_raises, '3', 1), (calf_raises, '4', 2), (calf_raises, '1', 0), (plank, '7', Decimal('1.4'))]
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
        self.create_entry(self.anna_participant, self.pushups, days_ago(25), '10')  # before the start
        self.create_entry(self.anna_participant, self.pushups, days_ago(10), '20')
        self.create_entry(self.anna_participant, self.pushups, days_ago(1), '30')

        def amounts(**params):
            return [entry['amount'] for entry in self.get(**params).json()['entries']]

        self.assertEqual(amounts(), ['30'])
        self.assertEqual(amounts(**{'from': days_ago(10).isoformat()}), ['20', '30'])
        self.assertEqual(amounts(**{'from': days_ago(30).isoformat()}), ['20', '30'])
        self.assertEqual(self.get(**{'from': 'yesterday'}).status_code, 400)

    def test_open_from_is_the_start_early_on(self):
        self.challenge.start_date = days_ago(2)
        self.challenge.save()

        self.assertEqual(self.get().json()['challenge']['open_from'], days_ago(2).isoformat())
        self.assertEqual(self.post_pushups(days_ago(3)), 'locked')

    def test_nothing_is_open_before_the_start(self):
        self.challenge.start_date = days_ago(-3)
        self.challenge.save()

        data = self.get().json()

        self.assertIsNone(data['challenge']['open_from'])
        self.assertEqual(data['players'], ['anna@example.cz'])
        self.assertEqual(data['entries'], [])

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
