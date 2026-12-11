from django import forms

from challenges.models import Entry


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
