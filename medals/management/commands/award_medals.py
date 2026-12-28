from django.core.management.base import BaseCommand
from django.utils import timezone

from medals.awarding import award_medals
from medals.emails import send_award_emails


class Command(BaseCommand):
    help = 'Gives the medals the players have reached and sends the emails about them (cron runs it every hour).'

    def handle(self, *args, **options):
        # Quiet when there was nothing to give, so cron's log holds only what happened (failures go to stderr).
        now = timezone.localtime()
        for award in award_medals(now):
            self.stdout.write(f'{now:%Y-%m-%d %H:%M} awarded {award.medal_key} {award.level} to {award.participant.user.email}')
        for email, awards in send_award_emails(now):
            self.stdout.write(f'{now:%Y-%m-%d %H:%M} sent {len(awards)} medals to {email}')
