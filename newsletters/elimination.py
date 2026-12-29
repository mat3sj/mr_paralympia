"""The email for a player who dropped out: what they reached in the challenge, medals included.

It goes once, on the morning after the day of the last strike locks: until then the strike can still be repaired. The
award_medals command sends it right after giving the medals, so those for dropping out are in it, and no other email
about them goes.
"""
import datetime
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.utils import timezone, translation
from django.utils.dateformat import format as format_date
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from challenges.models import Challenge
from challenges.standings import build_scoreboard, date_range
from challenges.stats import CHALLENGE, Filters, Stats, days_text, number
from medals.models import best_awards
from newsletters.emails import (
    CATCH_UP_DAYS, CHALLENGE_COLOR, SEND_HOUR, WARMUP_COLOR, chart_context, points_text, url,
)

logger = logging.getLogger(__name__)


def is_due(standing, today):
    participant = standing.participant
    if standing.status != 'out' or participant.elimination_emailed_at or not participant.user.is_active:
        return False
    locked_on = standing.challenge.last_edit_date(standing.third_strike_on)
    return today <= locked_on + datetime.timedelta(days=CATCH_UP_DAYS)


def tiles(standing, stats):
    challenge = standing.challenge
    days_with_minimum = sum(
        standing.has_minimum_on(date) for date in date_range(challenge.start_date, standing.third_strike_on)
    )
    return [
        {
            'value': number(stats.points),
            'label': ngettext('point in the challenge', 'points in the challenge', int(stats.points)),
        },
        {
            'value': number(days_with_minimum),
            'label': ngettext(
                'day with the minimum done, of %(total)s', 'days with the minimum done, of %(total)s',
                days_with_minimum,
            ) % {'total': standing.third_strike_day_number},
        },
        {
            'value': number(stats.best_day['points']),
            'label': _('best day, %(date)s') % {'date': format_date(stats.best_day['date'], 'l j. n.')},
        },
        {'value': days_text(stats.longest_streak[0]), 'label': _('longest streak')},
    ]


def subject(stats, awards):
    results = [] if stats.is_empty else [points_text(stats.points)]
    if awards:
        results.append(ngettext('%(count)s medal', '%(count)s medals', len(awards)) % {'count': len(awards)})
    text = _('You are out of the challenge')
    return f'{text}: {", ".join(results)}' if results else text


def context(scoreboard, standing):
    """Everything the email shows, in the active language."""
    challenge = scoreboard.challenge
    participant = standing.participant
    # Everything logged in the challenge, as the board counts it, so also the days logged after the last strike.
    last_date = max([standing.third_strike_on, *standing.date_2_entries])
    filters = Filters(challenge=challenge, phase=CHALLENGE, first_date=challenge.start_date, last_date=last_date)
    stats = Stats(participant.user, filters, scoreboard.today)
    awards = best_awards([participant]).get(participant.id, [])
    return {
        'subject': subject(stats, awards),
        'standing': standing,
        'is_empty': stats.is_empty,
        'tiles': [] if stats.is_empty else tiles(standing, stats),
        'chart': chart_context(stats),
        'challenge_color': CHALLENGE_COLOR,
        'warmup_color': WARMUP_COLOR,
        'exercises': [
            {'name': row['name'], 'amount': row['amount'], 'points': number(row['points'])}
            for row in stats.exercises
        ],
        'position': scoreboard.standings.index(standing) + 1,
        'player_count': len(scoreboard.standings),
        'playing_count': sum(other.status != 'out' for other in scoreboard.standings),
        'winners': [winner.participant.user.display_name for winner in scoreboard.winners],
        'awards': [
            {
                'award': award,
                'icon_url': settings.SITE_URL + static(award.icon),
                'is_new': award.awarded_on == scoreboard.today,
            }
            for award in awards
        ],
        'stats_url': url('stats', player=participant.user.pk, challenge=challenge.pk),
        'player_url': url('player', participant.user.pk),
    }


def render(scoreboard, standing):
    """(subject, text, html) in the player's language."""
    with translation.override(standing.participant.user.language):
        email_context = context(scoreboard, standing)
        return (
            email_context['subject'],
            render_to_string('newsletters/elimination.txt', email_context).strip(),
            render_to_string('newsletters/elimination.html', email_context),
        )


def send_elimination_email(scoreboard, standing):
    subject_line, text, html = render(scoreboard, standing)
    message = EmailMultiAlternatives(subject_line, text, to=[standing.participant.user.email])
    message.attach_alternative(html, 'text/html')
    message.send()


def send_elimination_emails(now=None):
    """Sends the email to everyone who dropped out in the last week and didn't get it. One that fails is tried again in
    an hour. Returns the emails of those it went to."""
    now = timezone.localtime(now)
    challenge = Challenge.current()
    if challenge is None or now.hour < SEND_HOUR:
        return []
    scoreboard = build_scoreboard(challenge, now.date())
    sent = []
    for standing in scoreboard.standings:
        if not is_due(standing, scoreboard.today):
            continue
        participant = standing.participant
        try:
            send_elimination_email(scoreboard, standing)
        except Exception:
            logger.exception('Sending the elimination email to %s failed', participant.user.email)
            continue
        participant.elimination_emailed_at = now
        participant.save(update_fields=['elimination_emailed_at'])
        participant.awards.filter(emailed_at=None).update(emailed_at=now)  # they were all in it
        sent.append(participant.user.email)
    return sent
