"""The email about new medals. Low levels alone don't make an email, so nobody gets one every other day; the next email
mentions them."""
import datetime
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from medals.catalog import AWARDED_POTATO_LEVELS, FINAL, METAL, POTATO, STAMP
from medals.models import Award
from newsletters.emails import MEDALS, unsubscribe_token, url

logger = logging.getLogger(__name__)

EMAILED_FROM_LEVEL = 3
CATCH_UP_DAYS = 7


def is_worth_an_email(award):
    return award.medal.line in (STAMP, FINAL) or award.level >= EMAILED_FROM_LEVEL


def subject(awards):
    best, *others = awards
    if best.medal.line == POTATO:
        text = _('The challenge awards you %(potato)s') % {'potato': AWARDED_POTATO_LEVELS[best.level - 1]}
    else:
        level_name = best.level_name
        text = f'{level_name[0].upper()}{level_name[1:]}: {best.medal.name}'
    if others:
        text += ' ' + ngettext('and %(count)s more', 'and %(count)s more', len(others)) % {'count': len(others)}
    return text


def render(participant, awards):
    """(subject, text, html, unsubscribe url) in the user's language."""
    user = participant.user
    with translation.override(user.language):
        # Metal beats potatoes only on the same level: seven days without legs are bigger news than a silver medal.
        awards = sorted(awards, key=lambda award: (award.medal.line != FINAL, -award.level, award.sort_key))
        best = awards[0]
        context = {
            'best': best,
            'others': [{'award': award, 'icon_url': settings.SITE_URL + static(award.icon)} for award in awards[1:]],
            'icon_url': settings.SITE_URL + static(best.icon),
            'is_potato': best.medal.line == POTATO,
            'may_have_higher_level': best.medal.line == METAL and best.level < best.medal.levels[-1],
            'player_url': url('player', user.pk),
            'profile_url': url('profile'),
            'unsubscribe_url': url('newsletter_unsubscribe', unsubscribe_token(user, MEDALS)),
        }
        return (
            subject(awards),
            render_to_string('medals/email.txt', context).strip(),
            render_to_string('medals/email.html', context),
            context['unsubscribe_url'],
        )


def send_award_email(participant, awards):
    subject_line, text, html, unsubscribe_url = render(participant, awards)
    message = EmailMultiAlternatives(subject_line, text, to=[participant.user.email], headers={
        'List-Unsubscribe': f'<{unsubscribe_url}>',
        'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
    })
    message.attach_alternative(html, 'text/html')
    message.send()


def send_award_emails(now=None):
    """One email to every participant with new medals worth it, or with their first. An email that fails is tried again
    in an hour. Returns [(email, awards)] of those sent."""
    now = timezone.localtime(now)
    waiting = Award.objects \
        .filter(
            emailed_at=None,
            awarded_on__gt=now.date() - datetime.timedelta(days=CATCH_UP_DAYS),
            participant__user__is_active=True,
            participant__user__gets_medal_emails=True,
        ) \
        .select_related('participant__user', 'participant__challenge')
    participant_2_awards = {}
    for award in waiting:
        if award.is_shown:
            participant_2_awards.setdefault(award.participant, []).append(award)

    sent = []
    for participant, awards in participant_2_awards.items():
        is_first = not participant.awards.exclude(emailed_at=None).exists()
        if not is_first and not any(is_worth_an_email(award) for award in awards):
            continue
        try:
            send_award_email(participant, awards)
        except Exception:
            logger.exception('Sending medals to %s failed', participant.user.email)
            continue
        Award.objects.filter(pk__in=[award.pk for award in awards]).update(emailed_at=now)
        sent.append((participant.user.email, awards))
    return sent
