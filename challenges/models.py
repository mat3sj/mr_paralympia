import datetime
from decimal import ROUND_FLOOR, Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import formats
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


class Challenge(models.Model):
    name = models.CharField(_('name'), max_length=100)
    start_date = models.DateField(_('start date'))
    first_day_minimum = models.PositiveIntegerField(
        _('minimum on the first day'),
        default=10,
        validators=[MinValueValidator(1)],
    )
    minimum_increment = models.PositiveIntegerField(_('daily increase of the minimum'), default=5)
    adaptation_days = models.PositiveIntegerField(_('adaptation days without strikes'), default=10)
    edit_days = models.PositiveIntegerField(_('days a record stays editable'), default=5)
    strikes_to_eliminate = models.PositiveIntegerField(
        _('strikes that eliminate a participant'),
        default=3,
        validators=[MinValueValidator(1)],
    )
    strikes_healed_per_month = models.PositiveIntegerField(_('strikes healed when a new month starts'), default=2)
    entry_fee = models.PositiveIntegerField(_('entry fee (CZK)'))
    bank_account = models.CharField(
        _('bank account'),
        max_length=30,
        help_text='Czech format, e.g. 670100-2210457032/6210',
        validators=[RegexValidator(r'^(\d{1,6}-)?\d{2,10}/\d{4}$', 'Use the Czech format, e.g. 670100-2210457032/6210.')],
    )
    rules_cs = models.TextField(_('rules in Czech'))
    rules_en = models.TextField(_('rules in English'))
    whatsapp_group_url = models.URLField(
        _('link to the WhatsApp group'),
        blank=True,
        help_text='The invite link of the group. Everyone who joined the challenge sees it on the rules page.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return self.name

    @classmethod
    def current(cls):
        return cls.objects.first()

    def day_number(self, date):
        return (date - self.start_date).days + 1

    def date_of_day(self, day_number):
        return self.start_date + datetime.timedelta(days=day_number - 1)

    def minimum_points(self, date):
        """Grows every day from the start; in the warm-up before it, it stays at the first day's minimum."""
        return self.first_day_minimum + self.minimum_increment * max(self.day_number(date) - 1, 0)

    def is_warmup(self, date):
        """Days before the start can be logged too, without strikes."""
        return date < self.start_date

    @property
    def first_strike_date(self):
        return self.date_of_day(self.adaptation_days + 1)

    @property
    def last_join_date(self):
        """Late participants can still back-fill the first day that counts for strikes."""
        return self.date_of_day(self.adaptation_days + self.edit_days)

    def last_edit_date(self, date):
        return date + datetime.timedelta(days=self.edit_days)

    def is_locked(self, date, today):
        return today > self.last_edit_date(date)

    def participant_for(self, user):
        return self.participants \
            .filter(user=user) \
            .first()

    def paid_participant_for(self, user):
        return self.participants \
            .filter(user=user, has_paid=True) \
            .first()

    @property
    def iban(self):
        account, bank_code = self.bank_account.split('/')
        prefix, _separator, number = account.rpartition('-')
        bban = bank_code + prefix.zfill(6) + number.zfill(10)
        check_digits = 98 - int(bban + '123500') % 97  # 'CZ00' moved to the end, letters as numbers
        return f'CZ{check_digits:02d}{bban}'

    @property
    def rules(self):
        return self.rules_en if get_language() == 'en' else self.rules_cs


def format_points(points):
    """4 or 0,2 in the active language: floatformat would show 0.20 as 0,20."""
    plain = points.quantize(Decimal(1)) if points == points.to_integral_value() else points.normalize()
    return formats.number_format(plain)


def lines(text):
    """The non-empty lines of a text typed in the admin."""
    return [line.strip() for line in text.splitlines() if line.strip()]


class Exercise(models.Model):
    UNIT_CHOICES = [
        ('reps', _('repetitions')),
        ('km', _('kilometres')),
        ('m', _('metres')),
        ('s', _('seconds')),
        ('min', _('minutes')),
    ]
    # How much the − and + buttons of a day change the amount by.
    UNIT_2_STEP = {
        'reps': Decimal(5), 'km': Decimal('0.5'), 'm': Decimal(50), 's': Decimal(15), 'min': Decimal(5),
    }

    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='exercises')
    name_cs = models.CharField(_('name in Czech'), max_length=50)
    name_en = models.CharField(_('name in English'), max_length=50)
    key = models.SlugField(_('key'), max_length=20, blank=True, help_text='Stable name for other apps, e.g. pushups')
    points_per_unit = models.DecimalField(_('points per unit'), max_digits=6, decimal_places=2)
    unit = models.CharField(_('unit'), max_length=4, choices=UNIT_CHOICES, default='reps')
    whole_points = models.BooleanField(
        _('whole points only'),
        default=False,
        help_text='A day\'s points for the exercise are rounded down, e.g. 3 reps at 0.5 make 1 point.',
    )
    order = models.PositiveSmallIntegerField(_('order'), default=0)
    # The exercise guide; one item per line.
    technique_cs = models.TextField(_('technique in Czech'), blank=True, help_text='One step per line.')
    technique_en = models.TextField(_('technique in English'), blank=True, help_text='One step per line.')
    tips_cs = models.TextField(_('beginner tips in Czech'), blank=True, help_text='One tip per line.')
    tips_en = models.TextField(_('beginner tips in English'), blank=True, help_text='One tip per line.')
    easier_cs = models.TextField(
        _('easier variants in Czech'),
        blank=True,
        help_text='One per line. They are logged as the exercise itself.',
    )
    easier_en = models.TextField(
        _('easier variants in English'),
        blank=True,
        help_text='One per line. They are logged as the exercise itself.',
    )
    stretches_cs = models.TextField(
        _('stretches afterwards in Czech'), blank=True, help_text='One stretch per line.',
    )
    stretches_en = models.TextField(
        _('stretches afterwards in English'), blank=True, help_text='One stretch per line.',
    )

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name

    @property
    def name(self):
        return self.name_en if get_language() == 'en' else self.name_cs

    @property
    def technique(self):
        return lines(self.technique_en if get_language() == 'en' else self.technique_cs)

    @property
    def tips(self):
        return lines(self.tips_en if get_language() == 'en' else self.tips_cs)

    @property
    def easier_variants(self):
        return lines(self.easier_en if get_language() == 'en' else self.easier_cs)

    @property
    def stretches(self):
        return lines(self.stretches_en if get_language() == 'en' else self.stretches_cs)

    @property
    def has_guide(self):
        """Whether the exercise gallery says how to do it."""
        return bool(self.technique or self.tips or self.easier_variants or self.stretches)

    @property
    def points_per_unit_text(self):
        return format_points(self.points_per_unit)

    @property
    def points_per_100_units_text(self):
        """For metres, whose single point a metre would read 0,1."""
        return format_points(self.points_per_unit * 100)

    @property
    def step(self):
        return self.UNIT_2_STEP[self.unit]

    @property
    def decimal_places(self):
        """Kilometres to one decimal place, the other units whole."""
        return 1 if self.unit == 'km' else 0


class Participant(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='participants')
    has_paid = models.BooleanField(_('paid'), default=False)
    paid_at = models.DateTimeField(_('paid at'), null=True, blank=True)
    gets_potato_medals = models.BooleanField(
        _('gets potato medals'),
        default=True,
        help_text='Switch off for a player who is ill or injured: no ironic medals, and those given are hidden.',
    )
    elimination_emailed_at = models.DateTimeField(
        _('elimination emailed at'),
        null=True,
        blank=True,
        help_text='When the email about dropping out went, with the stats and medals. Each player gets it once.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name']
        constraints = [
            models.UniqueConstraint(fields=['challenge', 'user'], name='unique_participant'),
        ]

    def __str__(self):
        return f'{self.user} – {self.challenge}'


class Entry(models.Model):
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='entries')
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name='entries')
    date = models.DateField(_('date'))
    amount = models.DecimalField(_('amount'), max_digits=7, decimal_places=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'entries'
        ordering = ['date', 'exercise__order']
        constraints = [
            models.UniqueConstraint(fields=['participant', 'exercise', 'date'], name='unique_entry'),
        ]

    def __str__(self):
        return f'{self.participant.user} {self.date} {self.exercise}: {self.amount}'

    @property
    def points(self):
        points = self.amount * self.exercise.points_per_unit
        return points.to_integral_value(rounding=ROUND_FLOOR) if self.exercise.whole_points else points
