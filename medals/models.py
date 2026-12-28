"""Medals the players were given. Unlike strikes they are stored: later changes of the records take none back."""
import collections

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from challenges.models import Participant
from medals.catalog import FINAL, KEY_2_MEDAL, METAL, POTATO, STAMP

LINES_IN_ORDER = [FINAL, METAL, POTATO, STAMP]


class Award(models.Model):
    """One level of a medal of the catalog, given to a participant."""

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='awards')
    medal_key = models.CharField(_('medal'), max_length=20)
    level = models.PositiveSmallIntegerField(_('level'))
    awarded_on = models.DateField(_('awarded on'))
    emailed_at = models.DateTimeField(_('emailed at'), null=True, blank=True)
    seen_at = models.DateTimeField(
        _('seen at'),
        null=True,
        blank=True,
        help_text='When the player closed the window with their new medals or opened their own page.',
    )
    is_revoked = models.BooleanField(
        _('taken away'),
        default=False,
        help_text='Hidden from everyone and not given again. A deleted award comes back the next morning.',
    )

    class Meta:
        ordering = ['-awarded_on', 'participant', 'medal_key']
        constraints = [
            models.UniqueConstraint(fields=['participant', 'medal_key', 'level'], name='unique_award'),
        ]

    def __str__(self):
        return f'{self.participant.user}: {self.title if self.medal else self.medal_key}'

    @property
    def medal(self):
        """None for a medal that is no longer in the catalog."""
        return KEY_2_MEDAL.get(self.medal_key)

    @property
    def is_shown(self):
        is_potato_refused = self.medal and self.medal.line == POTATO and not self.participant.gets_potato_medals
        return bool(self.medal) and not self.is_revoked and not is_potato_refused

    @property
    def level_name(self):
        return self.medal.level_name(self.level)

    @property
    def title(self):
        """Klikař, zlatá medaile"""
        return f'{self.medal.name}, {self.level_name}'

    @property
    def reason(self):
        return self.medal.reason_for(self.level, self.participant.challenge)

    @property
    def joke(self):
        return self.medal.joke_for(self.level, self.participant.challenge)

    @property
    def icon(self):
        return self.medal.icon(self.level)

    @property
    def sort_key(self):
        """The best first: by line, by level and then as the catalog has them."""
        return LINES_IN_ORDER.index(self.medal.line), -self.level, list(KEY_2_MEDAL).index(self.medal_key)


def best_awards(participants):
    """{participant id: awards to show}: the highest level of every medal, the best first."""
    return _best_by_participant(Award.objects.filter(participant__in=participants))


def unseen_awards(user):
    """The user's awards to show that they haven't seen on the site yet, the best first."""
    awards = _best_by_participant(Award.objects.filter(participant__user=user, seen_at=None))
    return [award for participant_awards in awards.values() for award in participant_awards]


def mark_seen(user, last_award_id=None):
    """Marks the user's awards as seen, lower levels and hidden ones included. With last_award_id only those up to it,
    so a medal given after the page was opened still shows."""
    awards = Award.objects.filter(participant__user=user, seen_at=None)
    if last_award_id is not None:
        awards = awards.filter(pk__lte=last_award_id)
    awards.update(seen_at=timezone.now())


def _best_by_participant(awards):
    participant_id_2_medal_key_2_award = collections.defaultdict(dict)
    for award in awards.select_related('participant__challenge').order_by('level'):
        if award.is_shown:
            participant_id_2_medal_key_2_award[award.participant_id][award.medal_key] = award
    return {
        participant_id: sorted(medal_key_2_award.values(), key=lambda award: award.sort_key)
        for participant_id, medal_key_2_award in participant_id_2_medal_key_2_award.items()
    }
