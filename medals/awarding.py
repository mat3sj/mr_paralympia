"""Giving the medals. Cron runs award_medals every hour (see README); from AWARD_HOUR on, every participant gets once
a day what they have newly reached. It all follows from the records, so a missed hour or day catches up."""
import collections

from django.utils import timezone

from challenges.models import Challenge
from challenges.standings import build_scoreboard
from medals.catalog import KEY_2_MEDAL, POTATO
from medals.models import Award
from medals.rules import levels_of

AWARD_HOUR = 7


def award_medals(now=None):
    """Gives the current challenge's participants the levels they have reached and not been given. When several levels
    of a medal come at once, only the highest is given. Returns the new awards."""
    now = timezone.localtime(now)
    challenge = Challenge.current()
    if challenge is None or now.hour < AWARD_HOUR:
        return []
    today = now.date()
    scoreboard = build_scoreboard(challenge, today)
    given_levels = collections.defaultdict(int)
    awarded_today = set()
    for award in Award.objects.filter(participant__challenge=challenge):
        key = award.participant_id, award.medal_key
        given_levels[key] = max(given_levels[key], award.level)
        if award.awarded_on == today:
            awarded_today.add(award.participant_id)

    awards = []
    for standing in scoreboard.standings:
        participant = standing.participant
        if participant.id in awarded_today:
            continue
        for medal_key, level in levels_of(standing, scoreboard).items():
            is_refused = KEY_2_MEDAL[medal_key].line == POTATO and not participant.gets_potato_medals
            if level > given_levels[participant.id, medal_key] and not is_refused:
                awards.append(Award(participant=participant, medal_key=medal_key, level=level, awarded_on=today))
    return Award.objects.bulk_create(awards)
