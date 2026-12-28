from django import forms
from django.contrib import admin
from django.utils import timezone

from challenges.models import Challenge, Entry, Exercise, Participant
from challenges.standings import build_scoreboard


def can_be_replaced(challenge, today):
    """A challenge is over once it has winners, or when joining has closed with fewer than two paid participants."""
    scoreboard = build_scoreboard(challenge, today)
    can_never_finish = len(scoreboard.standings) < 2 and today > challenge.last_join_date
    return scoreboard.finished_on is not None or can_never_finish


class ChallengeForm(forms.ModelForm):
    class Meta:
        model = Challenge
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        current = Challenge.current()
        if self.instance.pk is None and current and not can_be_replaced(current, timezone.localdate()):
            raise forms.ValidationError(f'{current} is still running. Only one challenge can run at a time.')
        return cleaned_data


class ExerciseInline(admin.TabularInline):
    """The guide texts are too long for a table row; they are edited on the exercise's own page."""
    model = Exercise
    fields = ['name_cs', 'name_en', 'key', 'points_per_unit', 'unit', 'whole_points', 'order']
    extra = 0
    show_change_link = True


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ['name_cs', 'challenge', 'key', 'points_per_unit', 'unit']
    list_filter = ['challenge']
    fieldsets = [
        (None, {'fields': [
            'challenge', 'name_cs', 'name_en', 'key', 'points_per_unit', 'unit', 'whole_points', 'order',
        ]}),
        ('Guide', {'fields': [
            'technique_cs', 'technique_en', 'tips_cs', 'tips_en', 'easier_cs', 'easier_en', 'stretches_cs', 'stretches_en',
        ]}),
    ]


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    form = ChallengeForm
    list_display = ['name', 'start_date', 'entry_fee']
    inlines = [ExerciseInline]


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    list_display = ['user', 'challenge', 'has_paid', 'paid_at', 'gets_potato_medals', 'created_at']
    list_filter = ['challenge', 'has_paid']
    list_select_related = ['user', 'challenge']
    actions = ['mark_paid']

    @admin.action(description='Mark selected participants as paid')
    def mark_paid(self, request, queryset):
        """Participants who already paid keep their paid_at: strikes are counted from it."""
        count = queryset.filter(has_paid=False).update(has_paid=True, paid_at=timezone.now())
        self.message_user(request, f'Participants marked as paid: {count}.')


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ['date', 'participant', 'exercise', 'amount']
    list_filter = ['participant__challenge', 'exercise']
    list_select_related = ['participant__user', 'exercise']
    date_hierarchy = 'date'
