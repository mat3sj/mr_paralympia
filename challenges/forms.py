from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from challenges.models import Challenge, Entry, Exercise
from challenges.stats import CHALLENGE, WARMUP, exercise_identity


def exercise_field_name(exercise):
    return f'exercise-{exercise.id}'


class DayForm(forms.Form):
    """One amount per exercise for one day of one participant; an empty or zero amount deletes the entry."""

    def __init__(self, *args, standing, date, disabled, **kwargs):
        super().__init__(*args, **kwargs)
        self.standing = standing
        self.date = date
        self.exercises = list(standing.challenge.exercises.all())
        exercise_id_2_amount = {entry.exercise_id: entry.amount for entry in standing.date_2_entries.get(date, [])}
        for exercise in self.exercises:
            amount = exercise_id_2_amount.get(exercise.id, 0)
            self.fields[exercise_field_name(exercise)] = forms.DecimalField(
                min_value=0,
                max_value=99999,
                decimal_places=exercise.decimal_places,
                required=False,
                localize=True,
                disabled=disabled,
                initial=amount if exercise.decimal_places else int(amount),
                widget=forms.TextInput(attrs={
                    'inputmode': 'decimal',
                    'autocomplete': 'off',
                    # The page adds up the points itself while the autosave runs.
                    'data-points-per-unit': str(exercise.points_per_unit),
                    'data-whole-points': exercise.whole_points,  # False leaves the attribute out
                }),
            )

    def field_for(self, exercise):
        return self[exercise_field_name(exercise)]

    def save(self):
        for exercise in self.exercises:
            amount = self.cleaned_data[exercise_field_name(exercise)]
            if amount:
                Entry.objects.update_or_create(
                    participant=self.standing.participant,
                    exercise=exercise,
                    date=self.date,
                    defaults={'amount': amount},
                )
            else:
                Entry.objects \
                    .filter(participant=self.standing.participant, exercise=exercise, date=self.date) \
                    .delete()


class PlayerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, user):
        return user.display_name


class StatsFilterForm(forms.Form):
    """The stats page's filters, read from the address. A value that isn't valid is left out, as if not given."""

    player = PlayerChoiceField(
        queryset=get_user_model().objects.none(), required=False, empty_label=None, label=_('Player'),
    )
    challenge = forms.ModelChoiceField(
        queryset=Challenge.objects.all(), required=False, empty_label=_('All challenges'), label=_('Challenge'),
    )
    phase = forms.ChoiceField(
        choices=[('', _('Warm-up and challenge')), (CHALLENGE, _('Challenge only')), (WARMUP, _('Warm-up only'))],
        required=False,
        label=_('Days'),
    )
    exercise = forms.ChoiceField(required=False, label=_('Exercise'))
    since = forms.DateField(
        required=False, label=pgettext_lazy('date range', 'From'), widget=forms.DateInput(attrs={'type': 'date'}),
    )
    until = forms.DateField(
        required=False, label=pgettext_lazy('date range', 'To'), widget=forms.DateInput(attrs={'type': 'date'}),
    )

    def __init__(self, data, *, user):
        data = data.copy()
        data.setdefault('player', user.pk)
        super().__init__(data)
        # Everyone who ever played, and the user even before they do.
        self.fields['player'].queryset = get_user_model().objects \
            .filter(Q(participants__has_paid=True) | Q(pk=user.pk)) \
            .distinct()
        self.fields['exercise'].choices = [('', _('All exercises')), *exercise_choices()]
        self.is_valid()

    def value_of(self, name):
        return self.cleaned_data.get(name)


def exercise_choices():
    """Every exercise of every challenge, the same one once, named and ordered as in its latest challenge."""
    identity_2_exercise = {}
    for exercise in Exercise.objects.select_related('challenge').order_by('challenge__start_date', 'order', 'id'):
        identity_2_exercise[exercise_identity(exercise)] = exercise
    exercises = sorted(
        identity_2_exercise.values(),
        key=lambda exercise: (-exercise.challenge.start_date.toordinal(), exercise.order),
    )
    return [(exercise_identity(exercise), exercise.name) for exercise in exercises]
