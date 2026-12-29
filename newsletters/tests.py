import datetime
import io
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from challenges.models import Challenge, Entry, Exercise, Participant
from medals.models import Award
from newsletters.elimination import send_elimination_emails
from newsletters.emails import send_due_newsletters, unsubscribe_token
from newsletters.models import SentNewsletter


def at(year, month, day, hour):
    return timezone.make_aware(datetime.datetime(year, month, day, hour, 30))


class NewsletterTests(TestCase):
    """Players get their stats of a month, quarter or year by email on its first day after, each once."""

    def setUp(self):
        Challenge.objects.all().delete()
        challenge = Challenge.objects.create(
            name='Test', start_date=datetime.date(2026, 3, 1), entry_fee=50,
            bank_account='670100-2210457032/6210', rules_cs='-', rules_en='-',
        )
        self.pushups = Exercise.objects.create(
            challenge=challenge, name_cs='Kliky', name_en='Push-ups', key='pushups', points_per_unit=1,
        )
        User = get_user_model()
        self.anna = User.objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.boris = User.objects.create_user(
            'boris@example.cz', is_approved=True, first_name='Boris', last_name='Malý', birth_year=1990,
            contact_method='email',
        )
        self.participant = Participant.objects.create(
            challenge=challenge, user=self.anna, has_paid=True, paid_at=timezone.now(),
        )
        Participant.objects.create(challenge=challenge, user=self.boris, has_paid=True, paid_at=timezone.now())
        self.log(datetime.date(2026, 2, 27), 10)  # the warm-up
        self.log(datetime.date(2026, 3, 10), 40)
        self.log(datetime.date(2026, 4, 2), 30)
        self.log(datetime.date(2026, 4, 3), 30)

    def log(self, date, amount):
        Entry.objects.create(participant=self.participant, exercise=self.pushups, date=date, amount=Decimal(amount))

    def test_sends_last_months_stats_once(self):
        send_due_newsletters(at(2026, 5, 1, 7))

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ['anna@example.cz'])
        self.assertEqual(email.subject, 'Duben 2026 v Mr. Paralympia: 60 bodů')
        self.assertIn('▲ 50 % oproti minulému měsíci', email.body)
        self.assertIn('2 – dny se záznamem z 30', email.body)
        self.assertIn('- Kliky: 60×, 60 b.', email.body)
        self.assertIn(f'/stats/?player={self.anna.pk}&since=2026-04-01&until=2026-04-30', email.body)
        html = email.alternatives[0][0]
        self.assertIn('Body po dnech', html)
        self.assertTrue(email.extra_headers['List-Unsubscribe'].startswith('<https://'))
        # Boris logged nothing in April.
        self.assertEqual(
            set(SentNewsletter.objects.values_list('user__email', 'kind', 'first_date', 'is_skipped')),
            {('anna@example.cz', 'month', datetime.date(2026, 4, 1), False),
             ('boris@example.cz', 'month', datetime.date(2026, 4, 1), True)},
        )

        send_due_newsletters(at(2026, 5, 3, 12))

        self.assertEqual(len(mail.outbox), 1)

    def test_waits_for_the_morning_and_gives_up_after_a_week(self):
        send_due_newsletters(at(2026, 5, 1, 6))
        send_due_newsletters(at(2026, 5, 9, 12))

        self.assertEqual(len(mail.outbox), 0)

    def test_on_new_years_day_only_the_biggest_goes(self):
        self.log(datetime.date(2026, 12, 30), 25)
        self.anna.gets_quarterly_newsletter = True
        self.anna.save()

        send_due_newsletters(at(2027, 1, 1, 8))

        self.assertEqual([email.subject for email in mail.outbox], ['Tvůj rok 2026 v Mr. Paralympia: 135 bodů'])
        self.assertEqual(
            set(self.anna.sent_newsletters.values_list('kind', 'is_skipped')),
            {('year', False), ('quarter', True), ('month', True)},
        )

    def test_warmup_and_challenge_points_both_show(self):
        send_due_newsletters(at(2027, 1, 1, 8))

        body = mail.outbox[0].body
        self.assertIn('100 ve výzvě, 10 v rozcvičce', body)
        self.assertIn('\nTest: ', body)  # how the player stands in the challenge

    def test_a_player_who_started_during_the_period_counts_from_their_first_record(self):
        Entry.objects.filter(date__lt=datetime.date(2026, 4, 1)).delete()

        send_due_newsletters(at(2027, 1, 1, 8))

        email = mail.outbox[0]
        self.assertIn('2 – dny se záznamem z 274', email.body)  # 2 April to 31 December
        html = email.alternatives[0][0]
        self.assertIn('title="duben 2026: 60"', html)  # the chart starts in April too
        self.assertNotIn('březen 2026', html)

    def test_challenges_stand_as_on_the_periods_last_day(self):
        Challenge.objects.update(start_date=datetime.date(2026, 5, 1))
        self.log(datetime.date(2026, 4, 20), 5)

        send_due_newsletters(at(2026, 5, 1, 7))

        self.assertIn('Test: rozcvička, začíná 1. 5. 2026, 1. místo z 2 v tabulce.', mail.outbox[0].body)

    def test_cron_logs_what_went(self):
        output = io.StringIO()
        call_command('send_newsletters', stdout=output)
        self.assertEqual(output.getvalue(), '')

    def test_only_what_the_player_wants(self):
        self.anna.gets_monthly_newsletter = False
        self.anna.save()

        send_due_newsletters(at(2026, 5, 1, 7))

        self.assertEqual(len(mail.outbox), 0)

    def test_in_the_players_language(self):
        self.anna.language = 'en'
        self.anna.save()

        send_due_newsletters(at(2026, 5, 1, 7))

        self.assertEqual(mail.outbox[0].subject, 'April 2026 in Mr. Paralympia: 60 points')
        self.assertIn('▲ 50 % compared with last month', mail.outbox[0].body)

    def test_command_sends_one_to_look_at(self):
        self.anna.gets_monthly_newsletter = False
        self.anna.save()

        call_command(
            'send_newsletters', user='ANNA@example.cz', kind='month', date='2026-03-15', to='me@example.cz',
            stdout=io.StringIO(),
        )

        self.assertEqual(mail.outbox[0].to, ['me@example.cz'])
        self.assertEqual(mail.outbox[0].subject, 'Březen 2026 v Mr. Paralympia: 40 bodů')
        self.assertFalse(SentNewsletter.objects.exists())


class UnsubscribeTests(TestCase):
    def setUp(self):
        self.anna = get_user_model().objects.create_user('anna@example.cz', is_approved=True)
        self.url = reverse('newsletter_unsubscribe', args=[unsubscribe_token(self.anna, 'month')])

    def test_a_link_only_asks(self):
        response = self.client.get(self.url)

        self.assertContains(response, 'Zastavit měsíční statistiky?')
        self.anna.refresh_from_db()
        self.assertTrue(self.anna.gets_monthly_newsletter)

    def test_one_click_stops_that_kind_only(self):
        response = self.client.post(self.url)

        self.assertContains(response, 'Měsíční statistiky už chodit nebudou')
        self.anna.refresh_from_db()
        self.assertEqual(
            (self.anna.gets_monthly_newsletter, self.anna.gets_quarterly_newsletter, self.anna.gets_yearly_newsletter),
            (False, False, True),
        )

    def test_a_token_that_isnt_ours(self):
        self.assertEqual(self.client.post(reverse('newsletter_unsubscribe', args=['nope'])).status_code, 404)

    def test_works_for_a_player_signed_in_but_not_approved_yet(self):
        self.anna.is_approved = False
        self.anna.save()
        self.client.force_login(self.anna)

        self.assertEqual(self.client.get(self.url).status_code, 200)


class ProfileTests(TestCase):
    def test_player_picks_the_newsletters(self):
        anna = get_user_model().objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990,
            contact_method='email',
        )
        self.client.force_login(anna)
        self.assertContains(self.client.get(reverse('profile')), 'Co chodí e-mailem')

        self.client.post(reverse('profile'), {
            'first_name': 'Anna', 'last_name': 'Nová', 'birth_year': 1990, 'contact_method': 'email',
            'language': 'cs', 'gets_quarterly_newsletter': 'on',
        })

        anna.refresh_from_db()
        self.assertEqual(
            (anna.gets_monthly_newsletter, anna.gets_quarterly_newsletter, anna.gets_yearly_newsletter),
            (False, True, False),
        )


class EliminationTests(TestCase):
    """A player who dropped out gets what they reached by email, once their last strike can't be repaired."""

    def setUp(self):
        Challenge.objects.all().delete()
        # Strikes from day 11, 11 March; a day locks after 5 more, so the one of the 13th on the 19th.
        self.challenge = Challenge.objects.create(
            name='Test', start_date=datetime.date(2026, 3, 1), minimum_increment=0, entry_fee=50,
            bank_account='670100-2210457032/6210', rules_cs='-', rules_en='-',
        )
        self.pushups = Exercise.objects.create(
            challenge=self.challenge, name_cs='Kliky', name_en='Push-ups', key='pushups', points_per_unit=1,
        )
        self.anna = self.join('Anna', last_day=10)
        self.boris = self.join('Boris', last_day=60)
        self.cyril = self.join('Cyril', last_day=60)

    def join(self, name, last_day):
        user = get_user_model().objects.create_user(
            f'{name.lower()}@example.cz', is_approved=True, first_name=name, last_name='Nový', birth_year=1990,
        )
        participant = Participant.objects.create(
            challenge=self.challenge, user=user, has_paid=True, paid_at=at(2026, 2, 20, 12),
        )
        Entry.objects.bulk_create([
            Entry(participant=participant, exercise=self.pushups, date=self.challenge.date_of_day(day), amount=10 + day)
            for day in range(1, last_day + 1)
        ])
        return participant

    def test_goes_once_on_the_morning_the_last_strike_locks(self):
        self.assertEqual(send_elimination_emails(at(2026, 3, 18, 12)), [])
        self.assertEqual(send_elimination_emails(at(2026, 3, 19, 6)), [])
        self.assertEqual(send_elimination_emails(at(2026, 3, 19, 7)), ['anna@example.cz'])
        self.assertEqual(send_elimination_emails(at(2026, 3, 19, 8)), [])
        self.assertEqual(len(mail.outbox), 1)

    def test_what_is_in_it(self):
        Award.objects.create(
            participant=self.anna, medal_key='attendance', level=1, awarded_on=datetime.date(2026, 3, 2),
        )
        send_elimination_emails(at(2026, 3, 19, 7))
        email = mail.outbox[0]
        self.assertEqual(email.to, ['anna@example.cz'])
        self.assertEqual(email.subject, 'Vypadáváš z výzvy: 155 bodů, 1 medaile')
        self.assertIn('13. den byl poslední', email.body)
        self.assertIn('Rozhodly striky: 11. 3., 12. 3., 13. 3. Ten poslední už nejde opravit', email.body)
        self.assertIn('155 – bodů ve výzvě', email.body)
        self.assertIn('10 – dní se splněným minimem z 13', email.body)
        self.assertIn('20 – nejlepší den, úterý 10. 3.', email.body)
        self.assertIn('- Kliky: 155×, 155 b.', email.body)
        self.assertIn('- Docházka, bronzová medaile: 1 den se záznamem.', email.body)
        self.assertIn('V tabulce máš 3. místo z 3. Ve hře zůstávají 2 hráči.', email.body)
        html = email.alternatives[0][0]
        self.assertIn('Body po dnech', html)
        self.assertIn('/static/medals/attendance-1.png', html)

    def test_todays_medals_are_in_it_instead_of_an_email_of_their_own(self):
        output = io.StringIO()
        with mock.patch('django.utils.timezone.now', return_value=at(2026, 3, 19, 7)):
            call_command('award_medals', stdout=output)
        self.assertIn('sent the elimination email to anna@example.cz', output.getvalue())
        to_anna = [email for email in mail.outbox if email.to == ['anna@example.cz']]
        self.assertEqual(len(to_anna), 1)
        self.assertIn('První na baru', to_anna[0].body)
        self.assertFalse(self.anna.awards.filter(emailed_at=None).exists())

    def test_without_a_record(self):
        Entry.objects.filter(participant=self.anna).delete()
        send_elimination_emails(at(2026, 3, 19, 7))
        self.assertEqual(mail.outbox[0].subject, 'Vypadáváš z výzvy')
        self.assertIn('Startovné ale dorazilo v pořádku', mail.outbox[0].body)
        self.assertNotIn('Kliky', mail.outbox[0].body)

    def test_the_last_one_out_learns_who_won(self):
        Participant.objects.filter(pk=self.cyril.pk).delete()
        self.assertEqual(send_elimination_emails(at(2026, 3, 19, 7)), ['anna@example.cz'])
        self.assertIn('Výzva tím skončila, vyhrává: Boris Nový.', mail.outbox[0].body)

    def test_an_old_elimination_stays_quiet(self):
        self.assertEqual(send_elimination_emails(at(2026, 3, 26, 7)), [])

    def test_in_english(self):
        get_user_model().objects.filter(pk=self.anna.user.pk).update(language='en')
        send_elimination_emails(at(2026, 3, 19, 7))
        self.assertEqual(mail.outbox[0].subject, 'You are out of the challenge: 155 points')
        self.assertIn('Then he won seven.', mail.outbox[0].body)

    def test_a_failed_one_goes_an_hour_later(self):
        with mock.patch('newsletters.elimination.EmailMultiAlternatives.send', side_effect=OSError), \
                self.assertLogs('newsletters.elimination', 'ERROR'):
            self.assertEqual(send_elimination_emails(at(2026, 3, 19, 7)), [])
        self.assertEqual(send_elimination_emails(at(2026, 3, 19, 8)), ['anna@example.cz'])
