"""The newsletter: a player's stats of a month, quarter or year by email, and sending the ones that are due, each once.

Cron runs send_newsletters every hour (see README). A newsletter is due from SEND_HOUR on the first day after its
month, quarter or year, and for a week after it, so an hour or a day that was missed catches up.
"""
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.db.models import Min, Q
from django.template.defaultfilters import capfirst
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.dateformat import format as format_date
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from challenges.models import Entry
from challenges.stats import (
    MONTH, QUARTER, YEAR, Filters, Stats, days_text, number, period_bounds, previous_bounds,
)
from newsletters.models import SentNewsletter

logger = logging.getLogger(__name__)

# The biggest first: when more are due on one day (New Year's Day), only the biggest one goes.
KINDS = [YEAR, QUARTER, MONTH]
SEND_HOUR = 7
CATCH_UP_DAYS = 7
MEDALS = 'medals'  # not a newsletter, but its emails (the medals app) stop the same way
KIND_2_FIELD = {
    MONTH: 'gets_monthly_newsletter',
    QUARTER: 'gets_quarterly_newsletter',
    YEAR: 'gets_yearly_newsletter',
    MEDALS: 'gets_medal_emails',
}
UNSUBSCRIBE_SALT = 'newsletters.unsubscribe'
# The chart's series, as on the stats page (light mode: email clients keep the colours of a bar).
CHALLENGE_COLOR = '#007a5a'
WARMUP_COLOR = '#1264a3'
CHART_HEIGHT = 90


class Newsletter:
    """A user's stats of the month, quarter or year the date is in, against the one before.

    A player who started during the period counts from their first record, so the first year isn't 365 days of
    mostly nothing. The challenges are as they stood on the period's last day, as the board showed them then.
    """

    def __init__(self, user, kind, date, today=None):
        self.user = user
        self.kind = kind
        self.first_date, self.last_date = period_bounds(kind, date)
        as_of = min(today or timezone.localdate(), self.last_date)
        first_record = Entry.objects.filter(participant__user=user).aggregate(date=Min('date'))['date']
        self.counted_from = max(self.first_date, first_record) if first_record else self.first_date
        self.stats = Stats(user, Filters(first_date=self.counted_from, last_date=self.last_date), as_of)
        previous_first, previous_last = previous_bounds(kind, date)
        self.previous = Stats(user, Filters(first_date=previous_first, last_date=previous_last), as_of)

    @property
    def is_empty(self):
        return self.stats.is_empty

    @property
    def percent_change(self):
        """The points against the period before, in whole percent, or None when it had none."""
        if self.previous.is_empty or not self.previous.points:
            return None
        return int((self.stats.points - self.previous.points) * 100 / self.previous.points)


def unsubscribe_token(user, kind):
    return signing.dumps([user.pk, kind], salt=UNSUBSCRIBE_SALT)


def read_unsubscribe_token(token):
    """(user, kind), or None for a token that isn't ours."""
    try:
        user_id, kind = signing.loads(token, salt=UNSUBSCRIBE_SALT)
    except (signing.BadSignature, ValueError, TypeError):
        return None
    user = get_user_model().objects.filter(pk=user_id).first()
    return (user, kind) if user and kind in KIND_2_FIELD else None


def url(name, *args, **query):
    return settings.SITE_URL + reverse(name, args=args) + (f'?{urlencode(query)}' if query else '')


def period_label(newsletter):
    if newsletter.kind == MONTH:
        return capfirst(format_date(newsletter.first_date, 'F Y'))
    if newsletter.kind == QUARTER:
        return _('Q%(number)s %(year)s') % {
            'number': (newsletter.first_date.month + 2) // 3, 'year': newsletter.first_date.year,
        }
    return str(newsletter.first_date.year)


def points_text(points):
    return ngettext('%(count)s point', '%(count)s points', int(points)) % {'count': number(points)}


def subject(newsletter, period):
    points = points_text(newsletter.stats.points)
    if newsletter.kind == YEAR:
        return _('Your %(period)s in Mr. Paralympia: %(points)s') % {'period': period, 'points': points}
    return _('%(period)s in Mr. Paralympia: %(points)s') % {'period': period, 'points': points}


def comparison(newsletter):
    """▲ 12 % compared with last month, or None."""
    percent = newsletter.percent_change
    if percent is None:
        return None
    if percent == 0:
        return {MONTH: _('The same as last month.'), QUARTER: _('The same as last quarter.'),
                YEAR: _('The same as last year.')}[newsletter.kind]
    against = {MONTH: _('compared with last month'), QUARTER: _('compared with last quarter'),
               YEAR: _('compared with last year')}[newsletter.kind]
    return f'{"▲" if percent > 0 else "▼"} {abs(percent)} % {against}'


def tiles(newsletter):
    stats = newsletter.stats
    period_days = (newsletter.last_date - newsletter.counted_from).days + 1
    result = [{
        'value': number(len(stats.days)),
        'label': ngettext('day with a record of %(total)s', 'days with a record of %(total)s', len(stats.days)) % {
            'total': period_days,
        },
    }]
    best_day = stats.best_day
    result.append({
        'value': number(best_day['points']),
        'label': _('best day, %(date)s') % {'date': format_date(best_day['date'], 'l j. n.')},
    })
    streak = stats.longest_streak
    result.append({'value': days_text(streak[0]), 'label': _('longest streak')})
    result.append({'value': number(round(stats.average)), 'label': _('points a day with a record')})
    return result


def chart_context(stats):
    """The stats page's chart as table cells an email client draws: a column per day, week or month."""
    chart = stats.chart
    if chart is None:
        return None
    return {
        'columns': [
            {
                'challenge': round(bucket['challenge_height'] * CHART_HEIGHT / 100),
                'warmup': round(bucket['warmup_height'] * CHART_HEIGHT / 100),
                'label': bucket['label'] if bucket['is_labeled'] else '',
                'title': f'{bucket["title"]}: {number(bucket["total"])}',
            }
            for bucket in chart['buckets']
        ],
        'top': number(chart['ticks'][0]),
        'has_warmup': chart['has_warmup'],
        'has_challenge': chart['has_challenge'],
        'height': CHART_HEIGHT,
        'step': chart['step'],
    }


def challenge_texts(stats):
    """How the user stands in the challenges of the period, as of today."""
    texts = []
    for row in stats.challenges:
        standing = row['standing']
        if standing is None:
            continue
        if standing.status == 'winner':
            status = _('you won!')
        elif standing.status == 'out':
            status = _('out on day %(number)s') % {'number': standing.third_strike_day_number}
        elif row['scoreboard'].today < row['challenge'].start_date:
            status = _('warm-up, it starts on %(date)s') % {'date': format_date(row['challenge'].start_date, 'j. n. Y')}
        else:
            status = ngettext('still in, %(count)s strike', 'still in, %(count)s strikes', standing.strikes) % {
                'count': standing.strikes,
            }
        position = None
        if standing.status != 'winner':
            position = _('%(position)s. of %(players)s on the board') % {
                'position': row['position'], 'players': row['players'],
            }
        texts.append({'name': row['challenge'].name, 'status': status, 'position': position})
    return texts


def context(newsletter):
    """Everything a newsletter shows, in the active language."""
    stats = newsletter.stats
    period = period_label(newsletter)
    warmup_note = None
    if stats.warmup_points and stats.challenge_points:
        warmup_note = _('%(challenge)s in the challenge, %(warmup)s in the warm-up') % {
            'challenge': number(stats.challenge_points), 'warmup': number(stats.warmup_points),
        }
    elif stats.warmup_points:
        warmup_note = _('All of them in the warm-up.')
    return {
        'newsletter': newsletter,
        'kind': newsletter.kind,
        'period': period,
        'subject': subject(newsletter, period),
        'eyebrow': {
            MONTH: _('Monthly stats'), QUARTER: _('Quarterly stats'), YEAR: _('Yearly stats'),
        }[newsletter.kind],
        'heading': _('%(period)s: %(points)s') % {'period': period, 'points': points_text(stats.points)},
        'comparison': comparison(newsletter),
        'warmup_note': warmup_note,
        'tiles': tiles(newsletter),
        'chart': chart_context(stats),
        'challenge_color': CHALLENGE_COLOR,
        'warmup_color': WARMUP_COLOR,
        'exercises': [
            {'name': row['name'], 'amount': row['amount'], 'points': number(row['points'])}
            for row in stats.exercises
        ],
        'challenges': challenge_texts(stats),
        'stats_url': url(
            'stats',
            player=newsletter.user.pk,
            since=newsletter.first_date.isoformat(),
            until=newsletter.last_date.isoformat(),
        ),
        'profile_url': url('profile'),
        'unsubscribe_url': url('newsletter_unsubscribe', unsubscribe_token(newsletter.user, newsletter.kind)),
        'schedule': {
            MONTH: _('The monthly stats come on the first day of a month.'),
            QUARTER: _('The quarterly stats come on the first day of January, April, July and October.'),
            YEAR: _('The yearly stats come on the first of January.'),
        }[newsletter.kind],
    }


def render(newsletter):
    """(subject, text, html, unsubscribe url) in the user's language."""
    with translation.override(newsletter.user.language):
        email_context = context(newsletter)
        text = render_to_string('newsletters/newsletter.txt', email_context).strip()
        html = render_to_string('newsletters/newsletter.html', email_context)
        return email_context['subject'], text, html, email_context['unsubscribe_url']


def send_newsletter(newsletter, to=None):
    subject_line, text, html, unsubscribe_url = render(newsletter)
    message = EmailMultiAlternatives(subject_line, text, to=[to or newsletter.user.email], headers={
        'List-Unsubscribe': f'<{unsubscribe_url}>',
        'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
    })
    message.attach_alternative(html, 'text/html')
    message.send()


def due_periods(today):
    """[(kind, first date, last date)] of the months, quarters and years that ended at most a week ago, the biggest
    first."""
    due = []
    for kind in KINDS:
        first_date, last_date = previous_bounds(kind, today)
        if (today - last_date).days <= CATCH_UP_DAYS:
            due.append((kind, first_date, last_date))
    return due


def send_due_newsletters(now=None):
    """Sends every user the newsletters they want that are due and not sent yet. Of those covering the same days (all
    three on New Year's Day) only the biggest goes. A newsletter with nothing logged is skipped.
    Returns [(email, kind, first date)] of those sent."""
    sent = []
    now = timezone.localtime(now)
    if now.hour < SEND_HOUR:
        return sent
    today = now.date()
    due = due_periods(today)
    if not due:
        return sent
    users = get_user_model().objects.filter(Q(is_approved=True) | Q(is_staff=True), is_active=True)
    for user in users:
        handled = set(user.sent_newsletters.values_list('kind', 'first_date'))
        sent_last_date = None
        for kind, first_date, last_date in due:
            if not getattr(user, KIND_2_FIELD[kind]) or (kind, first_date) in handled:
                continue
            if sent_last_date == last_date:
                SentNewsletter.objects.create(user=user, kind=kind, first_date=first_date, is_skipped=True)
                continue
            try:
                newsletter = Newsletter(user, kind, first_date, today)
                if newsletter.is_empty:
                    SentNewsletter.objects.create(user=user, kind=kind, first_date=first_date, is_skipped=True)
                    continue
                send_newsletter(newsletter)
            except Exception:
                # Tried again in an hour; the others still go.
                logger.exception('Sending the %s newsletter to %s failed', kind, user.email)
                continue
            SentNewsletter.objects.create(user=user, kind=kind, first_date=first_date)
            sent_last_date = last_date
            sent.append((user.email, kind, first_date))
    return sent
