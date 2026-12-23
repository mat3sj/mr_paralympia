import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from challenges.stats import MONTH, previous_bounds
from newsletters.emails import KINDS, Newsletter, send_due_newsletters, send_newsletter


class Command(BaseCommand):
    help = ('Sends the newsletters that are due (cron runs it every hour). With --user, sends one newsletter to look '
            'at, whatever the user set and whether it went already.')

    def add_arguments(self, parser):
        parser.add_argument('--user', help='Email of the user whose newsletter to send.')
        parser.add_argument('--kind', choices=KINDS, default=MONTH)
        parser.add_argument('--date', help='A day in the period, YYYY-MM-DD; the last one by default.')
        parser.add_argument('--to', help='Send it here instead of to the user.')

    def handle(self, *args, user=None, kind=MONTH, date=None, to=None, **options):
        if user is None:
            # Quiet when nothing was due, so cron's log holds only what went out (failures go to stderr).
            now = timezone.localtime()
            for email, sent_kind, first_date in send_due_newsletters(now):
                self.stdout.write(f'{now:%Y-%m-%d %H:%M} sent the {sent_kind} newsletter from {first_date} to {email}')
            return
        found = get_user_model().objects.filter(email__iexact=user).first()
        if found is None:
            raise CommandError(f'No user {user}.')
        day = datetime.date.fromisoformat(date) if date else previous_bounds(kind, timezone.localdate())[0]
        newsletter = Newsletter(found, kind, day)
        if newsletter.is_empty:
            raise CommandError(f'{found.email} logged nothing from {newsletter.first_date} to {newsletter.last_date}.')
        send_newsletter(newsletter, to=to)
        self.stdout.write(f'Sent the {kind} newsletter from {newsletter.first_date} to {to or found.email}.')
