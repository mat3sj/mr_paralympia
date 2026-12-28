import datetime
from decimal import Decimal
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone, translation

from challenges.models import Challenge, Entry, Exercise, Participant
from challenges.standings import build_scoreboard, date_range
from medals.art import KEY_2_MARK
from medals.awarding import award_medals
from medals.catalog import KEY_2_MEDAL, MEDALS, METAL, easter_monday
from medals.emails import send_award_emails
from medals.models import Award, best_awards, mark_seen, unseen_awards
from medals.rules import KEY_2_RULE, levels_of
from newsletters.emails import MEDALS as MEDAL_EMAILS
from newsletters.emails import unsubscribe_token

START = datetime.date(2027, 1, 1)


def at(date, hour=7):
    return timezone.make_aware(datetime.datetime.combine(date, datetime.time(hour, 5)))


class CatalogTests(SimpleTestCase):
    def test_every_medal_has_a_rule_and_a_drawing(self):
        self.assertEqual(set(KEY_2_RULE), set(KEY_2_MEDAL))
        self.assertEqual(set(KEY_2_MARK), set(KEY_2_MEDAL))
        for medal in MEDALS:
            for level in medal.levels:
                self.assertTrue((settings.BASE_DIR / 'static' / medal.icon(level)).exists(), medal.icon(level))

    def test_every_level_has_its_texts(self):
        challenge = Challenge(start_date=START, entry_fee=60)
        for medal in MEDALS:
            self.assertEqual(len(medal.jokes), 4 if medal.line == METAL else len(medal.levels), medal.key)
            for level in medal.levels:
                for language in ['cs', 'en']:
                    with translation.override(language):
                        texts = [
                            medal.level_name(level), medal.reason_for(level, challenge), medal.joke_for(level, challenge),
                        ]
                        self.assertTrue(all(texts) and not any('{' in text or 'None' in text for text in texts), texts)

    def test_the_two_highest_metal_levels_have_their_own_jokes(self):
        challenge = Challenge(start_date=START, entry_fee=60)
        carp = KEY_2_MEDAL['carp']
        jokes = [carp.joke_for(level, challenge) for level in carp.levels]
        self.assertEqual([jokes.index(joke) + 1 for joke in jokes], [1, 1, 1, 1, 5, 5, 7, 8])
        self.assertEqual([level for level in carp.levels if carp.is_first_with_joke(level)], [1, 5, 7, 8])

    def test_thresholds_grow(self):
        for medal in MEDALS:
            thresholds = [threshold for threshold in medal.thresholds if threshold is not None]
            self.assertEqual(thresholds, sorted(set(thresholds)), medal.key)

    def test_ten_kilometres_of_swimming_are_halfway(self):
        carp = KEY_2_MEDAL['carp']
        self.assertEqual(carp.level_for(Decimal(1000)), 1)
        self.assertEqual(carp.level_for(Decimal(10000)), 4)
        with translation.override('cs'):
            self.assertEqual(carp.amount(8), '75 km')

    def test_easter_monday(self):
        self.assertEqual(easter_monday(2027), datetime.date(2027, 3, 29))
        self.assertEqual(easter_monday(2028), datetime.date(2028, 4, 17))


class MedalTestCase(TestCase):
    """A challenge from 1 January 2027 with a minimum of 10 points every day, strikes from day 11."""

    def setUp(self):
        Challenge.objects.all().delete()
        self.challenge = Challenge.objects.create(
            name='Test', start_date=START, minimum_increment=0, entry_fee=60,
            bank_account='670100-2210457032/6210', rules_cs='-', rules_en='-',
        )
        self.exercises = {
            key: Exercise.objects.create(
                challenge=self.challenge, name_cs=key, name_en=key, key=key, points_per_unit=1, unit=unit,
            )
            for key, unit in [('pushups', 'reps'), ('squats', 'reps'), ('stretching', 'min')]
        }
        self.anna = self.join('Anna')
        self.boris = self.join('Boris')

    def join(self, name):
        user = get_user_model().objects.create_user(
            f'{name.lower()}@example.cz', is_approved=True, first_name=name, last_name='Nová', birth_year=1990,
            contact_method='sms', phone='+420777123456',
        )
        return Participant.objects.create(
            challenge=self.challenge, user=user, has_paid=True, paid_at=at(datetime.date(2026, 12, 20)),
        )

    def log(self, participant, date, amount=12, key='pushups', saved_at=None):
        entry = Entry.objects.create(
            participant=participant, exercise=self.exercises[key], date=date, amount=Decimal(amount),
        )
        Entry.objects.filter(pk=entry.pk).update(updated_at=saved_at or at(date, 18))

    def log_days(self, participant, first_day, last_day, **kwargs):
        for date in date_range(self.day(first_day), self.day(last_day)):
            self.log(participant, date, **kwargs)

    def day(self, number):
        return self.challenge.date_of_day(number)

    def levels(self, participant, today):
        scoreboard = build_scoreboard(self.challenge, today)
        return levels_of(scoreboard.standing_of(participant), scoreboard)


class RuleTests(MedalTestCase):
    def test_a_day_counts_once_it_is_over(self):
        self.log(self.anna, self.day(1))
        self.assertEqual(self.levels(self.anna, self.day(1)), {})
        self.assertEqual(self.levels(self.anna, self.day(2)), {'attendance': 1, 'hangover': 1})

    def test_warmup_does_not_count(self):
        self.log(self.anna, self.day(0), 500)
        self.assertEqual(self.levels(self.anna, self.day(1)), {})

    def test_potatoes_wait_until_the_days_are_locked(self):
        self.log_days(self.anna, 1, 3)
        self.assertNotIn('chicken_leg', self.levels(self.anna, self.day(8)))
        self.assertEqual(self.levels(self.anna, self.day(9))['chicken_leg'], 1)

    def test_one_squat_saves_from_chicken_leg(self):
        self.log_days(self.anna, 1, 3)
        self.log(self.anna, self.day(2), 1, 'squats')
        self.assertNotIn('chicken_leg', self.levels(self.anna, self.day(9)))

    def test_rest_day_needs_a_comeback(self):
        self.log_days(self.anna, 1, 12)
        self.log_days(self.boris, 1, 12)
        self.log(self.anna, self.day(15))
        self.assertEqual(self.levels(self.anna, self.day(21))['rest_day'], 2)
        self.assertNotIn('rest_day', self.levels(self.boris, self.day(21)))

    def test_lazarus(self):
        """Strikes on 30 and 31 January heal on 1 February."""
        self.log_days(self.anna, 1, 29)
        self.log(self.anna, self.day(32))
        for player in [self.boris, self.join('Cyril')]:  # with one player left, the challenge would be over
            self.log_days(player, 1, 38)
        self.assertEqual(self.levels(self.anna, self.day(38))['lazarus'], 3)

    def test_accounting(self):
        for day in [1, 2, 3]:
            self.log(self.anna, self.day(day), saved_at=at(self.day(4)))
            self.log(self.boris, self.day(day))
        self.assertEqual(self.levels(self.anna, self.day(5))['accounting'], 1)
        self.assertNotIn('accounting', self.levels(self.boris, self.day(5)))

    def test_cinderella(self):
        self.log(self.anna, self.day(1), saved_at=at(self.day(1), 23))
        self.log(self.boris, self.day(1), saved_at=at(self.day(2), 23))
        self.assertEqual(self.levels(self.anna, self.day(3))['cinderella'], 1)
        self.assertNotIn('cinderella', self.levels(self.boris, self.day(3)))

    def test_eliminated_player_gets_only_the_sixth_sense(self):
        """Out on day 13; the later days count only for the medal for logging anyway."""
        self.join('Cyril')
        self.log_days(self.boris, 1, 25)
        self.log_days(self.anna, 1, 10)
        self.log_days(self.anna, 14, 24, amount=100)
        levels = self.levels(self.anna, self.day(25))
        self.assertEqual(levels['sixth_sense'], 2)
        self.assertEqual(levels['attendance'], 2)
        self.assertNotIn('overtime', levels)
        self.assertNotIn('pusher', levels)

    def test_sponsor_does_not_count_as_the_first_out(self):
        """Cyril never logs and is out on day 13, as is Anna; Boris is out a day later."""
        cyril = self.join('Cyril')
        for name in ['Dana', 'Emil']:
            self.log_days(self.join(name), 1, 30)
        self.log_days(self.anna, 1, 10)
        self.log_days(self.boris, 1, 11)
        today = self.day(25)
        self.assertEqual(set(self.levels(cyril, today)), {'sponsor'})
        self.assertLessEqual({'first_out', 'resolution'}, set(self.levels(self.anna, today)))
        self.assertIn('resolution', self.levels(self.boris, today))
        self.assertNotIn('first_out', self.levels(self.boris, today))

    def test_finish(self):
        """One is out every day from day 13 on, until only Anna is left: the one three days before the end is fourth."""
        players = [self.boris, self.join('Cyril'), self.join('Dana'), self.join('Emil')]
        self.log_days(self.anna, 1, 30)
        for index, player in enumerate(players):
            self.log_days(player, 1, 10 + index)
        self.assertNotIn('champion', self.levels(self.anna, self.day(21)))
        today = self.day(22)
        self.assertIn('champion', self.levels(self.anna, today))
        self.assertEqual(
            [player.user.first_name for player in [self.anna, *players] if 'fourth' in self.levels(player, today)],
            ['Cyril'],
        )

    def test_april(self):
        self.log_days(self.anna, 1, 91)
        self.log_days(self.boris, 1, 88)  # strikes on 30 and 31 March heal, the one on 1 April doesn't eliminate
        cyril, dana = self.join('Cyril'), self.join('Dana')
        self.log_days(cyril, 1, 87)  # strikes on 29, 30 and 31 March
        self.log_days(dana, 1, 90)
        april = datetime.date(2027, 4, 1)
        self.assertEqual(self.day(91), april)
        self.assertNotIn('april', self.levels(self.anna, april + datetime.timedelta(days=5)))
        today = april + datetime.timedelta(days=6)
        self.assertEqual(
            [player.user.first_name for player in [self.anna, self.boris, cyril, dana] if 'april' in self.levels(player, today)],
            ['Anna', 'Boris', 'Dana'],
        )


class AwardingTests(MedalTestCase):
    def given(self, participant):
        return set(participant.awards.values_list('medal_key', 'level'))

    def test_nothing_before_seven(self):
        self.log(self.anna, self.day(1))
        self.assertEqual(award_medals(at(self.day(2), 6)), [])
        self.assertEqual(len(award_medals(at(self.day(2), 7))), 2)

    def test_each_level_once_and_once_a_day(self):
        self.log_days(self.anna, 1, 7)
        award_medals(at(self.day(4)))
        self.assertEqual(self.given(self.anna), {('attendance', 1), ('hangover', 1)})
        self.assertEqual(award_medals(at(self.day(5))), [])
        award_medals(at(self.day(8)))
        self.assertIn(('attendance', 2), self.given(self.anna))
        self.log(self.anna, self.day(3), 30, 'squats')
        self.assertEqual(award_medals(at(self.day(8), 9)), [])  # 42 points on day 3 wait until tomorrow
        award_medals(at(self.day(9)))
        self.assertIn(('answer', 1), self.given(self.anna))

    def test_a_medal_stays_when_the_record_goes(self):
        self.log(self.anna, self.day(1))
        award_medals(at(self.day(2)))
        Entry.objects.all().delete()
        award_medals(at(self.day(3)))
        self.assertEqual(len(best_awards([self.anna])[self.anna.id]), 2)

    def test_only_the_highest_level_shows(self):
        self.log_days(self.anna, 1, 7)
        for day in [2, 8]:
            award_medals(at(self.day(day)))
        attendance = [award.level for award in best_awards([self.anna])[self.anna.id] if award.medal_key == 'attendance']
        self.assertEqual(attendance, [2])

    def test_revoked_medal_is_hidden_and_not_given_again(self):
        self.log(self.anna, self.day(1))
        award_medals(at(self.day(2)))
        Award.objects.filter(medal_key='hangover').update(is_revoked=True)
        self.assertEqual(award_medals(at(self.day(3))), [])
        self.assertEqual([award.medal_key for award in best_awards([self.anna])[self.anna.id]], ['attendance'])

    def test_a_spared_player_gets_no_potatoes(self):
        self.log_days(self.anna, 1, 3)
        self.log_days(self.boris, 1, 3)
        Participant.objects.filter(pk=self.anna.pk).update(gets_potato_medals=False)
        award_medals(at(self.day(9)))
        self.assertNotIn(('chicken_leg', 1), self.given(self.anna))
        self.assertIn(('chicken_leg', 1), self.given(self.boris))
        Participant.objects.filter(pk=self.boris.pk).update(gets_potato_medals=False)
        self.assertNotIn('chicken_leg', [award.medal_key for award in best_awards([self.boris])[self.boris.id]])

    def test_medal_out_of_the_catalog_is_not_shown(self):
        Award.objects.create(participant=self.anna, medal_key='turkey', level=1, awarded_on=self.day(2))
        self.assertEqual(best_awards([self.anna]), {})


class EmailTests(MedalTestCase):
    def give(self, medal_key, level, day):
        return Award.objects.create(participant=self.anna, medal_key=medal_key, level=level, awarded_on=self.day(day))

    def send(self, day):
        mail.outbox.clear()
        send_award_emails(at(self.day(day)))
        return mail.outbox

    def test_first_medal_comes_by_email_once(self):
        self.give('attendance', 1, 2)
        [email] = self.send(2)
        self.assertEqual(email.to, ['anna@example.cz'])
        self.assertEqual(email.subject, 'Bronzová medaile: Docházka')
        self.assertIn('Ve škole by za to byla pochvala.', email.body)
        self.assertIn(f'/players/{self.anna.user.pk}/', email.body)
        self.assertIn('/static/medals/attendance-1.png', email.alternatives[0].content)
        self.assertEqual(self.send(2), [])

    def test_low_level_waits_for_a_higher_one(self):
        self.give('attendance', 1, 2)
        self.send(2)
        self.give('hanging', 2, 5)
        self.assertEqual(self.send(5), [])
        self.give('chicken_leg', 6, 7)
        [email] = self.send(7)
        self.assertEqual(email.subject, 'Výzva ti uděluje bramborovou kaši a 1 další')
        self.assertIn('Kareš junior, stříbrná medaile', email.body)
        self.assertIn('jedině ve dřepu', email.body)

    def test_in_english(self):
        get_user_model().objects.filter(pk=self.anna.user.pk).update(language='en')
        self.give('chicken_leg', 6, 7)
        [email] = self.send(7)
        self.assertEqual(email.subject, 'The challenge awards you mashed potatoes')

    def test_failed_email_is_tried_again(self):
        self.give('pusher', 3, 21)
        with mock.patch('medals.emails.EmailMultiAlternatives.send', side_effect=OSError), \
                self.assertLogs('medals.emails', 'ERROR'):
            self.assertEqual(self.send(21), [])
        self.assertEqual(len(self.send(21)), 1)

    def test_unsubscribe(self):
        link = reverse('newsletter_unsubscribe', args=[unsubscribe_token(self.anna.user, MEDAL_EMAILS)])
        self.assertContains(self.client.get(link), 'Zastavit e-maily o medailích?')
        self.assertContains(self.client.post(link), 'E-maily o medailích už chodit nebudou')
        self.give('pusher', 3, 21)
        self.assertEqual(self.send(21), [])


class PageTests(MedalTestCase):
    def setUp(self):
        super().setUp()
        Award.objects.create(participant=self.anna, medal_key='chicken_leg', level=6, awarded_on=self.day(27))
        self.client.force_login(self.boris.user)

    def test_board_leads_to_the_profile_with_medals(self):
        profile_url = reverse('player', args=[self.anna.user.pk])
        board = self.client.get(reverse('board'))
        self.assertContains(board, f'href="{profile_url}"')
        self.assertContains(board, 'data-title="Chicken leg, bramborová kaše"')
        profile = self.client.get(profile_url)
        self.assertContains(profile, 'Chicken leg')
        self.assertContains(profile, '21 dní v kuse bez jediného cviku na nohy.')
        self.assertContains(profile, 'Tři týdny. Podává se s kaší.')
        self.assertNotContains(profile, '777123456')
        self.assertNotContains(profile, 'anna@example.cz')

    def test_only_players_have_a_profile(self):
        stranger = get_user_model().objects.create_user('stranger@example.cz', is_approved=True, first_name='Cizí')
        self.assertEqual(self.client.get(reverse('player', args=[stranger.pk])).status_code, 404)
        Participant.objects.filter(pk=self.boris.pk).delete()
        self.assertEqual(self.client.get(reverse('player', args=[self.boris.user.pk])).status_code, 200)

    def test_own_medals_on_the_profile_form(self):
        self.client.force_login(self.anna.user)
        self.assertContains(self.client.get(reverse('profile')), 'Chicken leg, bramborová kaše')

    def test_only_admins_see_the_list(self):
        self.assertEqual(self.client.get(reverse('medal_list')).status_code, 302)
        get_user_model().objects.filter(pk=self.boris.user.pk).update(is_staff=True)
        response = self.client.get(reverse('medal_list'))
        self.assertContains(response, '36 medailí')
        self.assertContains(response, 'Anna Nová')

    def test_admins_see_how_many_have_which_medal(self):
        get_user_model().objects.filter(pk=self.boris.user.pk).update(is_staff=True)
        for participant, level in [(self.anna, 1), (self.anna, 3), (self.boris, 3)]:
            Award.objects.create(
                participant=participant, medal_key='attendance', level=level, awarded_on=self.day(level + 1),
            )
        response = self.client.get(reverse('medal_list'))
        self.assertContains(response, 'aria-label="Docházka, zlatá medaile: 2"')
        self.assertNotContains(response, 'aria-label="Docházka, bronzová medaile')  # Anna counts at her gold
        self.assertContains(response, 'aria-label="Chicken leg, bramborová kaše: 1"')
        self.assertEqual(response.context['given_count'], 3)
        self.assertEqual(response.context['given_medal_count'], 2)
        self.assertEqual(response.context['holder_count'], 2)

        Award.objects.all().delete()
        response = self.client.get(reverse('medal_list'))
        self.assertContains(response, 'Zatím bez medaile.')
        self.assertNotContains(response, 'medal-counts')


class NewMedalsTests(MedalTestCase):
    def setUp(self):
        super().setUp()
        self.give(self.anna, 'attendance', 1)
        self.client.force_login(self.anna.user)

    def give(self, participant, medal_key, level):
        return Award.objects.create(
            participant=participant, medal_key=medal_key, level=level, awarded_on=self.day(level + 1),
        )

    def close(self, last_award_id):
        return self.client.post(reverse('medals_seen'), {'last_award_id': last_award_id})

    def test_shows_on_every_page_until_closed(self):
        for name in ['board', 'exercises', 'profile']:
            response = self.client.get(reverse(name))
            self.assertContains(response, 'Máš novou medaili!')
            self.assertContains(response, 'Docházka')
        response = self.close(response.context['new_medals']['last_award_id'])
        self.assertEqual(response.status_code, 204)
        self.assertNotContains(self.client.get(reverse('board')), 'id="new-medals"')

    def test_only_the_highest_new_level(self):
        self.give(self.anna, 'attendance', 2)
        self.give(self.anna, 'pusher', 1)
        response = self.client.get(reverse('board'))
        self.assertContains(response, 'Máš 2 nové medaile!')
        self.close(response.context['new_medals']['last_award_id'])
        self.assertEqual(unseen_awards(self.anna.user), [])

    def test_a_medal_given_meanwhile_still_shows(self):
        last_award_id = self.client.get(reverse('board')).context['new_medals']['last_award_id']
        later = self.give(self.anna, 'pusher', 1)
        self.close(last_award_id)
        self.assertEqual(unseen_awards(self.anna.user), [later])

    def test_own_page_counts_as_seen_and_others_do_not(self):
        award = self.give(self.boris, 'pusher', 1)
        self.assertContains(self.client.get(reverse('player', args=[self.boris.user.pk])), 'id="new-medals"')
        self.assertNotContains(self.client.get(reverse('player', args=[self.anna.user.pk])), 'id="new-medals"')
        self.assertEqual(unseen_awards(self.anna.user), [])
        self.close(award.pk)
        self.assertEqual(unseen_awards(self.boris.user), [award])

    def test_hidden_medals_do_not_show(self):
        mark_seen(self.anna.user)
        self.give(self.anna, 'chicken_leg', 1)
        Participant.objects.filter(pk=self.anna.pk).update(gets_potato_medals=False)
        award = self.give(self.anna, 'pusher', 1)
        Award.objects.filter(pk=award.pk).update(is_revoked=True)
        self.assertNotContains(self.client.get(reverse('board')), 'id="new-medals"')

    def test_closing_needs_a_post_with_an_award(self):
        self.assertEqual(self.client.get(reverse('medals_seen')).status_code, 405)
        self.assertEqual(self.close('x').status_code, 400)
        self.client.logout()
        self.assertEqual(self.close(1).status_code, 302)
