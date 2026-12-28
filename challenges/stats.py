"""A player's statistics across every challenge they played, warm-ups included: the stats page and the newsletter.

Like the standings, nothing here is stored: it is all computed from the entries whenever it is shown.
"""
import calendar
import collections
import dataclasses
import datetime
import math
from decimal import Decimal

from django.utils import formats
from django.utils.dateformat import format as format_date
from django.utils.translation import ngettext

from challenges.models import Entry
from challenges.standings import ONE_DAY, build_scoreboard, date_range, sum_points

CHALLENGE = 'challenge'
WARMUP = 'warmup'

MONTH = 'month'
QUARTER = 'quarter'
YEAR = 'year'

DAY = 'day'
WEEK = 'week'
# The longest span the chart shows day by day, and week by week; anything longer goes by month.
MAX_DAYS_BY_DAY = 45
MAX_DAYS_BY_WEEK = 190
# About this many labels fit under the chart, even on a phone.
MAX_AXIS_LABELS = 6


def period_bounds(kind, date):
    """The first and last day of the month, quarter or year the date is in."""
    if kind == MONTH:
        first_month = last_month = date.month
    elif kind == QUARTER:
        first_month = 3 * ((date.month - 1) // 3) + 1
        last_month = first_month + 2
    else:
        first_month, last_month = 1, 12
    last_day = calendar.monthrange(date.year, last_month)[1]
    return date.replace(month=first_month, day=1), date.replace(month=last_month, day=last_day)


def previous_bounds(kind, date):
    """The month, quarter or year before the one the date is in."""
    return period_bounds(kind, period_bounds(kind, date)[0] - ONE_DAY)


def phase_of(entry):
    """Whether the entry is from its challenge's warm-up or from the challenge itself."""
    return WARMUP if entry.participant.challenge.is_warmup(entry.date) else CHALLENGE


def exercise_identity(exercise):
    """Exercises belong to a challenge; the same one in another challenge has the same key, or else the same name."""
    return exercise.key or exercise.name_cs


def number(value, decimal_places=None):
    """1 234 or 12,5 in the active language: whole numbers without decimals, others to one decimal place."""
    value = Decimal(value)
    if decimal_places is None:
        decimal_places = 0 if value == value.to_integral_value() else 1
    return formats.number_format(value, decimal_places, force_grouping=True)


def days_text(count):
    return ngettext('%(count)s day', '%(count)s days', count) % {'count': number(count)}


def format_amount(amount, unit):
    """How much of an exercise: 1 234×, 42,2 km, 1 500 m, or 1 h 5 min."""
    if unit == 's':
        hours, seconds = divmod(int(amount), 3600)
        minutes, seconds = divmod(seconds, 60)
        if hours:
            return f'{hours} h {minutes} min'
        if minutes:
            return f'{minutes} min {seconds} s' if seconds else f'{minutes} min'
        return f'{seconds} s'
    if unit == 'min':
        hours, minutes = divmod(int(amount), 60)
        if hours:
            return f'{hours} h {minutes} min' if minutes else f'{hours} h'
        return f'{minutes} min'
    if unit == 'km':
        return f'{number(amount)} km'
    if unit == 'm':
        return f'{number(amount, 0)} m'
    return f'{number(amount, 0)}×'


@dataclasses.dataclass
class Filters:
    """Which entries count: of one challenge, of the warm-ups or the challenges only, of one exercise, and between
    two days. Empty means all."""

    challenge: object = None
    phase: str = ''
    exercise: str = ''
    first_date: datetime.date | None = None
    last_date: datetime.date | None = None

    def entries(self, user=None):
        entries = Entry.objects.select_related('exercise', 'participant__challenge', 'participant__user')
        if user is not None:
            entries = entries.filter(participant__user=user)
        if self.challenge is not None:
            entries = entries.filter(participant__challenge=self.challenge)
        if self.first_date:
            entries = entries.filter(date__gte=self.first_date)
        if self.last_date:
            entries = entries.filter(date__lte=self.last_date)
        return [
            entry
            for entry in entries
            if self.phase in ('', phase_of(entry)) and self.exercise in ('', exercise_identity(entry.exercise))
        ]


def longest_run(dates):
    """(length, first date, last date) of the longest run of consecutive days, or None."""
    best = None
    run_start = previous = None
    for date in sorted(dates):
        if previous is None or date - previous != ONE_DAY:
            run_start = date
        previous = date
        length = (date - run_start).days + 1
        if best is None or length > best[0]:
            best = (length, run_start, date)
    return best


def nice_ceiling(value):
    """The chart's top: the value rounded up to 1, 2, 4 or 5 times a power of ten, so half of it is round too."""
    if value <= 10:
        return Decimal(10)
    magnitude = Decimal(10) ** math.floor(math.log10(value))
    return next(step * magnitude for step in (1, 2, 4, 5, 10) if value <= step * magnitude)


class Stats:
    """The statistics of one player's entries that match the filters, as of today."""

    def __init__(self, user, filters, today):
        self.user = user
        self.filters = filters
        self.today = today
        self.entries = filters.entries(user)
        self.date_2_entries = collections.defaultdict(list)
        for entry in self.entries:
            self.date_2_entries[entry.date].append(entry)

    @property
    def is_empty(self):
        return not self.entries

    @property
    def points(self):
        return sum_points(self.entries)

    @property
    def challenge_points(self):
        return sum_points(entry for entry in self.entries if phase_of(entry) == CHALLENGE)

    @property
    def warmup_points(self):
        return sum_points(entry for entry in self.entries if phase_of(entry) == WARMUP)

    @property
    def days(self):
        """The days with a record, in order."""
        return sorted(self.date_2_entries)

    @property
    def average(self):
        """The points of an average day with a record."""
        return self.points / len(self.days) if self.days else Decimal(0)

    @property
    def best_day(self):
        """{'date', 'points'} of the day with the most points (the first of them), or None."""
        if not self.date_2_entries:
            return None
        date = max(self.days, key=lambda day: (sum_points(self.date_2_entries[day]), -day.toordinal()))
        return {'date': date, 'points': sum_points(self.date_2_entries[date])}

    @property
    def longest_streak(self):
        """(length, first date, last date) of the longest run of days with a record, or None."""
        return longest_run(self.date_2_entries)

    @property
    def exercises(self):
        """Every exercise logged, the most points first: its total, points, days and best day."""
        identity_2_entries = collections.defaultdict(list)
        for entry in self.entries:
            identity_2_entries[exercise_identity(entry.exercise)].append(entry)
        rows = []
        for identity, entries in identity_2_entries.items():
            # The latest challenge's exercise names it, as the challenge's pages do.
            exercise = max(entries, key=lambda entry: entry.participant.challenge.start_date).exercise
            best = max(entries, key=lambda entry: (entry.amount, -entry.date.toordinal()))
            rows.append({
                'identity': identity,
                'name': exercise.name,
                'unit': exercise.unit,
                'amount': format_amount(sum(entry.amount for entry in entries), exercise.unit),
                'points': sum_points(entries),
                'days': len({entry.date for entry in entries}),
                'best_amount': format_amount(best.amount, exercise.unit),
                'best_date': best.date,
            })
        return sorted(rows, key=lambda row: -row['points'])

    @property
    def challenges(self):
        """The challenges with entries that match, the latest first: their points, and how the player did."""
        participant_2_entries = collections.defaultdict(list)
        for entry in self.entries:
            participant_2_entries[entry.participant].append(entry)
        rows = []
        by_start = sorted(participant_2_entries.items(), key=lambda item: item[0].challenge.start_date, reverse=True)
        for participant, entries in by_start:
            challenge = participant.challenge
            scoreboard = build_scoreboard(challenge, self.today)
            standing = next(
                (standing for standing in scoreboard.standings if standing.participant == participant),
                None,
            )
            rows.append({
                'challenge': challenge,
                'scoreboard': scoreboard,
                'standing': standing,
                'position': scoreboard.standings.index(standing) + 1 if standing else None,
                'players': len(scoreboard.standings),
                'challenge_points': sum_points(entry for entry in entries if phase_of(entry) == CHALLENGE),
                'warmup_points': sum_points(entry for entry in entries if phase_of(entry) == WARMUP),
                'days': len({entry.date for entry in entries}),
            })
        return rows

    def chart_bounds(self):
        """The days the chart covers: the filter's, or from the first entry, and never past today."""
        last_date = min(self.filters.last_date or self.today, self.today)
        first_date = self.filters.first_date or (self.days[0] if self.days else last_date)
        return first_date, last_date

    @property
    def chart(self):
        """Points over time, by day, week or month (whichever fits), split into the challenge and the warm-up."""
        first_date, last_date = self.chart_bounds()
        if self.is_empty or first_date > last_date:
            return None
        span = (last_date - first_date).days + 1
        step = DAY if span <= MAX_DAYS_BY_DAY else WEEK if span <= MAX_DAYS_BY_WEEK else MONTH
        buckets = []
        for bucket_first, bucket_last in bucket_bounds(step, first_date, last_date):
            entries = [
                entry
                for date in date_range(max(bucket_first, first_date), min(bucket_last, last_date))
                for entry in self.date_2_entries.get(date, [])
            ]
            buckets.append({
                'first_date': bucket_first,
                'last_date': bucket_last,
                'challenge': sum_points(entry for entry in entries if phase_of(entry) == CHALLENGE),
                'warmup': sum_points(entry for entry in entries if phase_of(entry) == WARMUP),
                'label': bucket_label(step, bucket_first, first_date.year != last_date.year),
                'title': bucket_title(step, bucket_first, bucket_last),
            })
        top = nice_ceiling(max(bucket['challenge'] + bucket['warmup'] for bucket in buckets))
        label_every = math.ceil(len(buckets) / MAX_AXIS_LABELS)
        for index, bucket in enumerate(buckets):
            bucket['total'] = bucket['challenge'] + bucket['warmup']
            bucket['challenge_height'] = float(bucket['challenge'] * 100 / top)
            bucket['warmup_height'] = float(bucket['warmup'] * 100 / top)
            bucket['is_labeled'] = index % label_every == 0
        return {
            'step': step,
            'buckets': buckets,
            'ticks': [top, top / 2, Decimal(0)],
            'has_warmup': any(bucket['warmup'] for bucket in buckets),
            'has_challenge': any(bucket['challenge'] for bucket in buckets),
        }


def bucket_bounds(step, first_date, last_date):
    """(first, last) of every day, week (from Monday) or month that the days touch."""
    if step == DAY:
        return [(date, date) for date in date_range(first_date, last_date)]
    bounds = []
    date = first_date
    while date <= last_date:
        if step == WEEK:
            monday = date - datetime.timedelta(days=date.weekday())
            bucket = (monday, monday + datetime.timedelta(days=6))
        else:
            bucket = period_bounds(MONTH, date)
        bounds.append(bucket)
        date = bucket[1] + ONE_DAY
    return bounds


def bucket_label(step, first_date, spans_years):
    """Short enough to fit under a column: a month by its abbreviation, January by its year when there are more."""
    if step == MONTH:
        return str(first_date.year) if spans_years and first_date.month == 1 else format_date(first_date, 'M')
    return format_date(first_date, 'j. n.')


def bucket_title(step, first_date, last_date):
    if step == DAY:
        return format_date(first_date, 'l j. n. Y')
    if step == WEEK:
        return f'{format_date(first_date, "j. n.")}–{format_date(last_date, "j. n. Y")}'
    return format_date(first_date, 'F Y')


def ranking(filters):
    """Every player with entries that match, the most points first: [{'user', 'points', 'days'}]."""
    user_2_entries = collections.defaultdict(list)
    for entry in filters.entries():
        user_2_entries[entry.participant.user].append(entry)
    rows = [
        {'user': user, 'points': sum_points(entries), 'days': len({entry.date for entry in entries})}
        for user, entries in user_2_entries.items()
    ]
    return sorted(rows, key=lambda row: (-row['points'], row['user'].display_name))
