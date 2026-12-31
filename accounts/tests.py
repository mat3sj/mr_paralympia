import datetime
import re
import smtplib
from unittest import mock

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.rich_text import clean_html, html_to_text
from challenges.models import Challenge, Entry, Participant


class ManageUsersTests(TestCase):
    def setUp(self):
        User = get_user_model()
        # The 2027 challenge from the migrations would be the current one; this one starts later still.
        self.challenge = Challenge.objects.create(
            name='Test',
            start_date=timezone.localdate() + datetime.timedelta(days=3650),
            entry_fee=50,
            bank_account='670100-2210457032/6210',
            rules_cs='-',
            rules_en='-',
        )
        self.admin = User.objects.create_superuser('admin@example.cz')
        self.anna = self.create_user('anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová')
        self.boris = self.create_user('boris@example.cz', is_approved=True)
        self.cyril = self.create_user('cyril@example.cz')
        self.spam = self.create_user('spam@example.cz', is_verified=False)
        self.gone = self.create_user('gone@example.cz', is_active=False)
        Participant.objects.create(challenge=self.challenge, user=self.anna, has_paid=True)
        Participant.objects.create(challenge=self.challenge, user=self.boris)
        self.client.force_login(self.admin)

    def create_user(self, email, is_verified=True, **fields):
        user = get_user_model().objects.create_user(email, **fields)
        EmailAddress.objects.create(user=user, email=email, verified=is_verified, primary=True)
        return user

    def get(self, **params):
        return self.client.get(reverse('manage_users'), params)

    def counts(self, response, options):
        return {option['value']: option['count'] for option in response.context[options]}

    def test_lists_everyone_with_status_and_play(self):
        response = self.get()

        rows = {user.email: (user.status, user.has_joined, user.has_paid) for user in response.context['users']}
        self.assertEqual(rows, {
            'admin@example.cz': ('admin', False, False),
            'anna@example.cz': ('approved', True, True),
            'boris@example.cz': ('approved', True, False),
            'cyril@example.cz': ('waiting', False, False),
            'spam@example.cz': ('unverified', False, False),
            'gone@example.cz': ('inactive', False, False),
        })
        self.assertEqual([email for email in rows][0], 'gone@example.cz')  # newest first
        self.assertEqual(self.counts(response, 'status_options'), {
            'approved': 2, 'waiting': 1, 'unverified': 1, 'inactive': 1, 'admin': 1,
        })

    def test_filters_by_status(self):
        users = self.get(status='unverified').context['users']
        self.assertEqual([user.email for user in users], ['spam@example.cz'])
        self.assertEqual(len(self.get(status='nonsense').context['users']), 6)

    def test_filters_users_without_any_challenge(self):
        old_challenge = Challenge.objects.exclude(id=self.challenge.id).first()
        Participant.objects.create(challenge=old_challenge, user=self.cyril)
        dana = self.create_user('dana@example.cz', is_approved=True)

        response = self.get(challenge='none')
        self.assertEqual(
            {user.email for user in response.context['users']},
            {'admin@example.cz', 'dana@example.cz', 'spam@example.cz', 'gone@example.cz'},
        )
        self.assertEqual(response.context['all_statuses']['count'], 4)
        self.assertEqual(self.counts(response, 'status_options')['approved'], 1)

        response = self.get(challenge='none', status='approved')
        self.assertEqual(response.context['users'], [dana])
        self.assertContains(response, 'href="?status=approved"')  # another click turns the filter off
        self.assertContains(response, 'href="?status=waiting&amp;challenge=none"', count=0)  # nobody left there
        self.assertContains(self.get(status='approved'), 'href="?status=approved&amp;challenge=none"')

    def test_filters_by_preferred_contact(self):
        get_user_model().objects.filter(id__in=[self.anna.id, self.cyril.id]).update(contact_method='whatsapp')
        get_user_model().objects.filter(id=self.boris.id).update(contact_method='email')

        response = self.get(contact='whatsapp')
        self.assertEqual({user.email for user in response.context['users']}, {'anna@example.cz', 'cyril@example.cz'})
        self.assertEqual(
            self.counts(response, 'contact_options'), {'whatsapp': 2, 'sms': 0, 'email': 1, 'none': 3},
        )
        self.assertEqual(self.get(contact='whatsapp', status='approved').context['users'], [self.anna])
        self.assertEqual(self.get(contact='email', challenge='none').context['users'], [])
        self.assertEqual(len(self.get(contact='none').context['users']), 3)

    def test_deletes_an_account_with_everything_it_logged(self):
        participant = Participant.objects.get(user=self.anna)
        exercise = self.challenge.exercises.create(name_cs='Kliky', name_en='Push-ups', points_per_unit=1)
        Entry.objects.create(participant=participant, exercise=exercise, date=timezone.localdate(), amount=10)

        response = self.client.post(reverse('manage_users') + '?status=approved', {'user': self.anna.id})

        self.assertRedirects(response, reverse('manage_users') + '?status=approved')
        self.assertFalse(get_user_model().objects.filter(email='anna@example.cz').exists())
        self.assertFalse(Entry.objects.exists())

    def test_admins_stay(self):
        other_admin = get_user_model().objects.create_superuser('other@example.cz')
        for user in [self.admin, other_admin]:
            response = self.client.post(reverse('manage_users'), {'user': user.id})
            self.assertEqual(response.status_code, 404)
        self.assertEqual(get_user_model().objects.filter(is_staff=True).count(), 2)

    def test_only_for_admins(self):
        self.client.force_login(self.anna)
        self.assertEqual(self.get().status_code, 302)
        self.assertEqual(self.client.post(reverse('manage_users'), {'user': self.spam.id}).status_code, 302)
        self.assertTrue(get_user_model().objects.filter(pk=self.spam.pk).exists())


def html_of(message):
    return next(body for body, mimetype in message.alternatives if mimetype == 'text/html')


class RichTextTests(SimpleTestCase):
    def test_keeps_only_plain_tags(self):
        for html, clean in [
            ('Ahoj<div>druhý</div><div><br></div>', '<p>Ahoj</p><p>druhý</p><p><br></p>'),
            ('<p style="color:red" onclick="x()">a <b>b</b><i>c</i></p>', '<p>a <strong>b</strong><em>c</em></p>'),
            ('<p>a<script>alert(1)</script><style>p{}</style><img src=x onerror=y>b</p>', '<p>ab</p>'),
            ('<p>1 &lt; 2 &amp; &lt;b&gt;</p>', '<p>1 &lt; 2 &amp; &lt;b&gt;</p>'),
            ('<a href="javascript:alert(1)">x</a>', '<p>x</p>'),
            ('<a href="https://a.cz/?a=1&amp;b=%22&quot;">x</a>', '<p><a href="https://a.cz/?a=1&amp;b=%22&quot;">x</a></p>'),
            ('<p>a<ul><li>b</li><li><div>c</div></li></ul></p>', '<p>a</p><ul><li>b</li><li>c</li></ul>'),
            ('<ul><li>a<ol><li>b</ol></ul>z', '<ul><li>a<ol><li>b</li></ol></li></ul><p>z</p>'),
            ('<li>a</li><h1>b<b>c', '<p>a</p><h2>b<strong>c</strong></h2>'),
            ('</p></b>', ''),
        ]:
            with self.subTest(html):
                self.assertEqual(clean_html(html), clean)
                self.assertEqual(clean_html(clean), clean)

    def test_text_version(self):
        self.assertEqual(
            html_to_text(
                '<h2>Ahoj</h2><p>a<br>b &amp; <a href="https://a.cz">web</a></p><ul><li>x</li><li>y</li></ul>'
                '<ol><li>1</li><li>2</li></ol><p><a href="https://a.cz">https://a.cz</a></p>'
            ),
            'Ahoj\n\na\nb & web (https://a.cz)\n\n- x\n- y\n\n1. 1\n2. 2\n\nhttps://a.cz',
        )


class EmailUsersTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser('admin@example.cz')
        self.anna = self.create_user('anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová')
        self.boris = self.create_user('boris@example.cz', is_approved=True, language='en')
        self.spam = self.create_user('spam@example.cz', is_verified=False)
        self.client.force_login(self.admin)

    create_user = ManageUsersTests.create_user

    def post(self, users, **data):
        return self.client.post(reverse('email_users'), {
            'user': [user.id for user in users], 'subject': 'Zítra začínáme',
            'body': '<p>Ahoj <b>všichni</b><script>x</script></p>', **data,
        })

    def test_users_page_offers_only_confirmed_addresses(self):
        response = self.client.get(reverse('manage_users'))
        self.assertContains(response, f'form="email-users" name="user" value="{self.anna.id}"')
        self.assertNotContains(response, f'form="email-users" name="user" value="{self.spam.id}"')

    def test_shows_who_was_picked(self):
        response = self.client.get(reverse('email_users'), {'user': [self.anna.id, self.spam.id, 'x']})
        self.assertEqual(response.context['users'], [self.anna])
        self.assertRedirects(self.client.get(reverse('email_users')), reverse('manage_users'))

    def test_sends_everyone_their_own_email_in_the_template(self):
        self.assertRedirects(self.post([self.anna, self.boris, self.spam]), reverse('manage_users'))

        self.assertCountEqual([message.to for message in mail.outbox], [['anna@example.cz'], ['boris@example.cz']])
        message = next(message for message in mail.outbox if message.to == ['anna@example.cz'])
        self.assertEqual((message.subject, message.reply_to), ('Zítra začínáme', ['admin@example.cz']))
        self.assertIn('Ahoj všichni', message.body)
        self.assertIn('<strong>všichni</strong>', html_of(message))
        self.assertIn('class="card"', html_of(message))
        self.assertNotIn('<script', html_of(message))

    def test_a_test_goes_only_to_the_admin_and_keeps_the_text(self):
        response = self.post([self.anna], test='1')
        self.assertEqual([message.to for message in mail.outbox], [['admin@example.cz']])
        self.assertContains(response, '<p>Ahoj <strong>všichni</strong></p>')
        self.assertEqual(response.context['users'], [self.anna])

    def test_an_empty_text_is_refused(self):
        response = self.post([self.anna], body='<p><br></p>')
        self.assertIn('body', response.context['form'].errors)
        self.assertEqual(mail.outbox, [])

    def test_whoever_was_refused_stays_picked(self):
        send = EmailMultiAlternatives.send

        def refuse_anna(message):
            if message.to == ['anna@example.cz']:
                raise smtplib.SMTPRecipientsRefused({})
            return send(message)

        with mock.patch.object(EmailMultiAlternatives, 'send', refuse_anna), self.assertLogs('accounts.emails'):
            response = self.post([self.anna, self.boris])
        self.assertEqual([message.to for message in mail.outbox], [['boris@example.cz']])
        self.assertEqual(response.context['users'], [self.anna])

    def test_a_lost_connection_leaves_the_rest_picked(self):
        # The newest account goes first.
        with mock.patch.object(EmailMultiAlternatives, 'send', side_effect=[1, smtplib.SMTPServerDisconnected()]), \
                self.assertLogs('accounts.emails'):
            response = self.post([self.anna, self.boris])
        self.assertEqual(response.context['users'], [self.anna])

    def test_only_for_admins(self):
        self.client.force_login(self.anna)
        self.assertEqual(self.post([self.boris]).status_code, 302)
        self.assertEqual(mail.outbox, [])


@override_settings(ADMINS=[('Admin', 'admin@example.cz')], SITE_URL='https://paralympia.example.cz')
class EmailTests(TestCase):
    """Every email has a text body and an HTML version, in the language of whoever reads it."""

    def test_signing_up_confirms_the_email_then_tells_the_admins_in_czech(self):
        password = 'a-long-enough-password'
        self.client.post(reverse('account_signup'), {'email': 'anna@example.cz', 'password1': password, 'password2': password})

        confirmation = mail.outbox[0]
        self.assertEqual((confirmation.to, confirmation.subject), (['anna@example.cz'], 'Potvrď svůj e-mail'))
        activate_url = re.search(r'http://testserver/accounts/confirm-email/[^/\s]+/', confirmation.body).group()
        self.assertIn(f'href="{activate_url}"', html_of(confirmation))

        self.client.get(activate_url)

        notification = mail.outbox[1]
        self.assertEqual(notification.to, ['admin@example.cz'])
        self.assertEqual(notification.subject, 'Nová registrace: anna@example.cz')
        self.assertIn('href="https://paralympia.example.cz/participants/"', html_of(notification))

    def test_approval_comes_in_the_users_language(self):
        User = get_user_model()
        anna = User.objects.create_user('anna@example.cz', language='en')
        EmailAddress.objects.create(user=anna, email=anna.email, verified=True, primary=True)
        self.client.force_login(User.objects.create_superuser('admin@example.cz'))

        self.client.post(reverse('manage_participants'), {'action': 'approve', 'user': anna.id})

        message = mail.outbox[0]
        self.assertEqual((message.to, message.subject), (['anna@example.cz'], 'Your account is approved'))
        self.assertIn('Go to the challenge: https://paralympia.example.cz/', message.body)
        self.assertIn('href="https://paralympia.example.cz/"', html_of(message))


class AdminLoginTests(TestCase):
    """Django admin signs in on the app's sign-in page, which has the Google button."""

    def test_sends_anonymous_visitors_to_the_apps_sign_in_page(self):
        response = self.client.get('/admin/')
        response = self.client.get(response.url)

        self.assertRedirects(response, '/accounts/login/?next=/admin/', fetch_redirect_response=False)

    def test_takes_admins_on_to_where_they_were_going(self):
        self.client.force_login(get_user_model().objects.create_superuser('admin@example.cz'))

        response = self.client.get('/admin/login/', {'next': '/admin/accounts/user/'})

        self.assertRedirects(response, '/admin/accounts/user/', fetch_redirect_response=False)

    def test_never_leaves_the_site(self):
        self.client.force_login(get_user_model().objects.create_superuser('admin@example.cz'))

        response = self.client.get('/admin/login/', {'next': 'https://evil.example.com/'})

        self.assertRedirects(response, '/admin/', fetch_redirect_response=False)

    def test_sends_users_who_are_not_admins_home(self):
        user = get_user_model().objects.create_user('anna@example.cz', is_approved=True)
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        self.client.force_login(user)

        response = self.client.get('/admin/login/', {'next': '/admin/'})

        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)


class ContactMethodTests(TestCase):
    """The profile asks how admins should reach the player; WhatsApp and SMS need a phone number."""

    def setUp(self):
        self.anna = get_user_model().objects.create_user(
            'anna@example.cz', is_approved=True, first_name='Anna', last_name='Nová', birth_year=1990, language='en',
        )
        EmailAddress.objects.create(user=self.anna, email=self.anna.email, verified=True, primary=True)
        self.client.force_login(self.anna)

    def save_profile(self, **fields):
        data = {'first_name': 'Anna', 'last_name': 'Nová', 'birth_year': 1990, 'language': 'en', **fields}
        return self.client.post(reverse('profile'), data)

    def test_a_profile_without_it_is_not_complete(self):
        response = self.client.get(reverse('home'))

        self.assertRedirects(response, reverse('profile'), fetch_redirect_response=False)

    def test_is_required(self):
        response = self.save_profile()

        self.assertEqual(list(response.context['form'].errors), ['contact_method'])

    def test_whatsapp_and_sms_need_a_phone_number(self):
        for method in ['whatsapp', 'sms']:
            with self.subTest(method=method):
                response = self.save_profile(contact_method=method)
                self.assertFormError(response.context['form'], 'phone', 'WhatsApp and SMS need a phone number.')

    def test_email_needs_no_phone_number(self):
        self.save_profile(contact_method='email')

        self.anna.refresh_from_db()
        self.assertEqual((self.anna.contact_method, self.anna.phone), ('email', ''))
        self.assertTrue(self.anna.has_app_access)

    def test_keeps_the_phone_number_without_spaces(self):
        self.save_profile(contact_method='whatsapp', phone='+420 777 123-456')

        self.anna.refresh_from_db()
        self.assertEqual((self.anna.contact_method, self.anna.phone), ('whatsapp', '+420777123456'))

    def test_refuses_what_is_not_a_phone_number(self):
        response = self.save_profile(contact_method='sms', phone='call me')

        self.assertFormError(response.context['form'], 'phone', 'Enter a phone number, e.g. +420 777 123 456.')

    def test_admins_see_it_in_the_users_list(self):
        self.save_profile(contact_method='whatsapp', phone='+420777123456')
        self.client.force_login(get_user_model().objects.create_superuser('admin@example.cz'))

        self.assertContains(self.client.get(reverse('manage_users')), 'WhatsApp +420777123456')


class FaviconTests(TestCase):
    def test_pages_link_the_icon(self):
        response = self.client.get(reverse('account_login'))

        self.assertContains(response, 'rel="icon" href="/static/icons/favicon.ico"')
        self.assertContains(response, 'rel="icon" href="/static/icons/favicon.svg" type="image/svg+xml"')

    def test_favicon_ico_leads_to_the_icon_for_signed_in_users_too(self):
        self.client.force_login(get_user_model().objects.create_user('anna@example.cz'))

        response = self.client.get('/favicon.ico')

        self.assertRedirects(response, '/static/icons/favicon.ico', fetch_redirect_response=False)


@override_settings(SITE_URL='https://paralympia.example.cz')
class LinkPreviewTests(TestCase):
    def test_signed_out_pages_describe_the_link(self):
        response = self.client.get(reverse('account_login'))

        self.assertContains(response, '<meta property="og:title" content="Mr. Paralympia">')
        self.assertContains(response, '<meta property="og:image" content="https://paralympia.example.cz/static/og.jpg">')
        self.assertContains(response, '<meta property="og:url" content="https://paralympia.example.cz/">')
