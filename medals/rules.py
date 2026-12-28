"""How each medal of the catalog is measured: one function per medal, from a participant's standing to a number that the
medal's thresholds turn into a level.

Only the challenge counts, not the warm-up, and only until the participant is eliminated. Metal medals count every day
that is over. Potatoes, eliminations and Lazarus wait until a day is locked, because until then a strike can still be
fixed.
"""
import collections

from django.utils import timezone

from challenges.standings import ONE_DAY, date_range
from medals.catalog import KEY_2_MEDAL, TRIATHLONS

LEG_EXERCISES = {'squats', 'bulgariansquats', 'calfraises', 'burpees', 'running', 'cycling'}


class Record:
    """What the medals of one participant are measured from."""

    def __init__(self, standing, scoreboard):
        self.standing = standing
        self.scoreboard = scoreboard
        self.challenge = standing.challenge
        self.eliminated_on = standing.third_strike_on if standing.is_out else None
        last_date = min(scoreboard.today - ONE_DAY, scoreboard.last_date)
        self.dates = list(date_range(self.challenge.start_date, min(last_date, self.eliminated_on or last_date)))
        self.locked_dates = [date for date in self.dates if self.challenge.is_locked(date, scoreboard.today)]
        self.strike_dates = set(standing.strike_dates)

    def entries(self, date):
        return self.standing.date_2_entries.get(date, [])

    def exercises(self, date):
        return {entry.exercise.key or entry.exercise_id for entry in self.entries(date)}

    def amount(self, key, date):
        return sum(entry.amount for entry in self.entries(date) if entry.exercise.key == key)

    def total(self, key):
        return sum(self.amount(key, date) for date in self.dates)

    def best(self, key):
        return max((self.amount(key, date) for date in self.dates), default=0)

    def has_logged(self):
        return any(self.entries(date) for date in self.dates)

    def has_minimum_on(self, date):
        return self.standing.has_minimum_on(date)

    def has_double_minimum_on(self, date):
        return self.standing.points_on(date) >= 2 * self.challenge.minimum_points(date)

    def with_strikes(self, dates):
        """Those of the days that can end in a strike."""
        return [date for date in dates if date >= self.standing.first_strike_date]

    def saved_at(self, date):
        """When the day was last saved, or None for a day with nothing logged."""
        updated_ats = [entry.updated_at for entry in self.entries(date)]
        return timezone.localtime(max(updated_ats)) if updated_ats else None


def longest_run(flags):
    longest = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        longest = max(longest, run)
    return longest


def attendance(record):
    return sum(bool(record.entries(date)) for date in record.dates)


def smorgasbord(record):
    return max((sum(entry.points >= 5 for entry in record.entries(date)) for date in record.dates), default=0)


def pusher(record):
    return longest_run(record.amount('pushups', date) >= 20 for date in record.dates)


def hanging(record):
    return record.total('pullups')


def marathon(record):
    return record.total('running')


def seaside(record):
    return record.total('cycling')


def carp(record):
    return record.total('swimming')


def tin_man(record):
    return max((
        sum(
            record.amount('swimming', date) >= swimming and
            record.amount('cycling', date) >= cycling and
            record.amount('running', date) >= running
            for swimming, cycling, running in TRIATHLONS
        )
        for date in record.dates
    ), default=0)


def patient(record):
    return record.best('burpees')


def carpenter(record):
    return record.best('plank')


def hundred(record):
    return max((
        entry.amount
        for date in record.dates
        for entry in record.entries(date)
        if entry.exercise.unit == 'reps' and entry.exercise.key != 'calfraises'
    ), default=0)


def rubber(record):
    return sum(record.amount('stretching', date) >= 5 for date in record.dates)


def overtime(record):
    return sum(record.has_double_minimum_on(date) for date in record.with_strikes(record.dates))


def clean_record(record):
    return longest_run(date not in record.strike_dates for date in record.with_strikes(record.dates))


def lazarus(record):
    healed_on_2_count = collections.Counter(record.standing.strike_date_2_healed_on.values())
    return sum(
        count >= 2
        for healed_on, count in healed_on_2_count.items()
        if healed_on - ONE_DAY in record.locked_dates
    )


def chicken_leg(record):
    return longest_run(
        bool(record.entries(date)) and not record.exercises(date) & LEG_EXERCISES
        for date in record.locked_dates
    )


def accounting(record):
    saved_dates = collections.Counter()
    for date in record.dates:
        saved_at = record.saved_at(date)
        if saved_at and saved_at.date() > date:
            saved_dates[saved_at.date()] += 1
    return sum(count >= 3 for count in saved_dates.values())


def rest_day(record):
    rest_days = run = 0
    for date in record.with_strikes(record.locked_dates):
        rest_days += run == 2 and record.has_minimum_on(date)
        run = 0 if record.entries(date) else run + 1
    return rest_days


def couch(record):
    return sum(
        record.has_double_minimum_on(date - ONE_DAY)
        for date in record.with_strikes(record.locked_dates)
        if date in record.strike_dates
    )


def exactly(record):
    return sum(
        0 <= record.standing.points_on(date) - record.challenge.minimum_points(date) <= 2
        for date in record.locked_dates
    )


def broken_record(record):
    longest = run = 0
    exercises_before = None
    for date in record.locked_dates:
        exercises = record.exercises(date)
        if len(exercises) == 1:
            run = run + 1 if exercises == exercises_before else 1
        else:
            run = 0
        exercises_before = exercises
        longest = max(longest, run)
    return longest


def cinderella(record):
    saved_ats = [(date, record.saved_at(date)) for date in record.dates]
    return sum(saved_at.date() == date and saved_at.hour == 23 for date, saved_at in saved_ats if saved_at)


def round_numbers(record):
    def is_round(date):
        repetitions = [entry.amount for entry in record.entries(date) if entry.exercise.unit == 'reps']
        return bool(repetitions) and all(amount % 10 == 0 for amount in repetitions)

    return longest_run(is_round(date) for date in record.locked_dates)


def cat(record):
    return sum(
        sum(entry.points for entry in record.entries(date) if entry.exercise.key == 'stretching') >=
        record.challenge.minimum_points(date)
        for date in record.with_strikes(record.locked_dates)
    )


def sixth_sense(record):
    if record.eliminated_on is None:
        return 0
    return sum(bool(entries) and date > record.eliminated_on for date, entries in record.standing.date_2_entries.items())


def monday(record):
    return sum(
        date.weekday() == 0 and date - ONE_DAY in record.strike_dates and record.has_minimum_on(date)
        for date in record.locked_dates
    )


def sponsor(record):
    return record.eliminated_on is not None and not record.has_logged()


def first_out(record):
    others = [Record(standing, record.scoreboard) for standing in record.scoreboard.standings if standing.is_out]
    first_date = min((other.eliminated_on for other in others if other.has_logged()), default=None)
    return record.eliminated_on is not None and record.has_logged() and record.eliminated_on == first_date


def resolution(record):
    return record.eliminated_on is not None and record.has_logged() and record.eliminated_on.month == 1


def day_of(key, record):
    return KEY_2_MEDAL[key].date_in(record.challenge)


def hangover(record):
    date = day_of('hangover', record)
    return date in record.dates and bool(record.entries(date))


def answer(record):
    return any(record.standing.points_on(date) == 42 for date in record.dates)


def valentine(record):
    date = day_of('valentine', record)
    return date in record.dates and record.has_minimum_on(date)


def easter(record):
    date = day_of('easter', record)
    return date in record.dates and record.has_minimum_on(date)


def april(record):
    date = day_of('april', record)
    return date in record.locked_dates and date != record.eliminated_on


def fourth(record):
    if record.scoreboard.finished_on is None:
        return False
    losers = sorted(
        (standing for standing in record.scoreboard.standings if not standing.is_winner),
        key=lambda standing: (standing.third_strike_on, standing.total_points),
        reverse=True,
    )
    index = 3 - len(record.scoreboard.winners)
    return index >= 0 and record.standing in losers[index:index + 1]


def champion(record):
    return record.standing.is_winner


KEY_2_RULE = {
    rule.__name__: rule
    for rule in [
        attendance, smorgasbord, pusher, hanging, marathon, seaside, carp, tin_man, patient, carpenter, hundred, rubber,
        overtime, clean_record, lazarus,
        chicken_leg, accounting, rest_day, couch, exactly, broken_record, cinderella, round_numbers, cat, sixth_sense,
        monday,
        sponsor, first_out, resolution, hangover, answer, valentine, easter, april,
        fourth, champion,
    ]
}


def levels_of(standing, scoreboard):
    """{medal key: level} of what the participant has reached so far."""
    record = Record(standing, scoreboard)
    levels = {key: medal.level_for(KEY_2_RULE[key](record)) for key, medal in KEY_2_MEDAL.items()}
    return {key: level for key, level in levels.items() if level}
