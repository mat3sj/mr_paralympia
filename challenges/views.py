import datetime

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template import TemplateDoesNotExist
from django.template.loader import get_template
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.emails import send_approval_email
from challenges.forms import DayForm, StatsFilterForm
from challenges.models import Challenge, Participant
from challenges.payments import payment_message, payment_qr_svg
from challenges.standings import build_scoreboard, date_range
from challenges.stats import MONTH, YEAR, Filters, Stats, period_bounds, previous_bounds, ranking
from medals.models import best_awards, mark_seen


@login_required
def home(request):
    challenge = Challenge.current()
    if challenge and challenge.paid_participant_for(request.user):
        return redirect('day')
    return redirect('join')


def requested_date(date_text, scoreboard):
    """The day asked for, within the days shown. A day before them stays locked, so a save that comes after midnight
    can't land on the next day, which may still be open."""
    if not date_text:
        return scoreboard.last_date
    try:
        date = datetime.date.fromisoformat(date_text)
    except ValueError:
        raise Http404
    last_locked_date = scoreboard.today - datetime.timedelta(days=scoreboard.challenge.edit_days + 1)
    return min(max(date, min(scoreboard.first_date, last_locked_date)), scoreboard.last_date)


def day_context(scoreboard, form):
    challenge = scoreboard.challenge
    standing = form.standing
    date = form.date
    points = standing.points_on(date)
    minimum = challenge.minimum_points(date)
    exercise_id_2_points = {entry.exercise_id: entry.points for entry in standing.date_2_entries.get(date, [])}
    first_chip_date = max(scoreboard.first_date, scoreboard.today - datetime.timedelta(days=challenge.edit_days + 1))
    return {
        'challenge': challenge,
        'scoreboard': scoreboard,
        'standing': standing,
        'date': date,
        'day_number': challenge.day_number(date),
        'is_warmup': challenge.is_warmup(date),
        'today': scoreboard.today,
        'is_editable': scoreboard.is_editable(date),
        'last_edit_date': challenge.last_edit_date(date),
        'form': form,
        'rows': [
            {
                'exercise': exercise,
                'field': form.field_for(exercise),
                'points': exercise_id_2_points.get(exercise.id, 0),
            }
            for exercise in form.exercises
        ],
        'chips': [
            {
                'date': chip_date,
                'is_locked': challenge.is_locked(chip_date, scoreboard.today),
                'is_done': standing.has_minimum_on(chip_date),
            }
            for chip_date in date_range(first_chip_date, scoreboard.last_date)
        ],
        'points': points,
        'minimum': minimum,
        'missing': max(minimum - points, 0),
        'surplus': max(points - minimum, 0),
        'progress': min(int(points * 100 / minimum), 100),
        'can_invite': scoreboard.today <= challenge.last_join_date,
    }


@login_required
def day(request, date_text=''):
    challenge = Challenge.current()
    participant = challenge.paid_participant_for(request.user) if challenge else None
    if participant is None:
        return redirect('join')
    today = timezone.localdate()
    scoreboard = build_scoreboard(challenge, today)
    date = requested_date(date_text, scoreboard)
    is_editable = scoreboard.is_editable(date)
    # The autosave on "my day" asks for the panel back instead of a redirect.
    is_autosave = request.headers.get('X-Autosave') == '1'
    form = DayForm(request.POST or None, standing=scoreboard.standing_of(participant), date=date, disabled=not is_editable)
    if request.method == 'POST' and is_editable and form.is_valid():
        form.save()
        if not is_autosave:
            return redirect('day', date_text=date.isoformat())
        scoreboard = build_scoreboard(challenge, today)
        form = DayForm(standing=scoreboard.standing_of(participant), date=date, disabled=False)

    template = 'challenges/_day_panel.html' if is_autosave else 'challenges/day.html'
    return render(request, template, day_context(scoreboard, form))


@login_required
def board(request):
    challenge = Challenge.current()
    if challenge is None:
        return redirect('join')
    scoreboard = build_scoreboard(challenge, timezone.localdate())
    columns = [
        {
            'date': date,
            'day_number': challenge.day_number(date),
            'is_warmup': challenge.is_warmup(date),
            'minimum': challenge.minimum_points(date),
            'is_locked': challenge.is_locked(date, scoreboard.today),
            'last_edit_date': challenge.last_edit_date(date),
        }
        for date in date_range(scoreboard.first_date, scoreboard.last_date)
    ]
    awards = best_awards([standing.participant for standing in scoreboard.standings])
    rows = [
        {
            'standing': standing,
            'awards': awards.get(standing.participant.id, []),
            'cells': [
                {
                    'column': column,
                    'state': standing.day_state(column['date']),
                    'healed_on': standing.strike_date_2_healed_on.get(column['date']),
                    'points': standing.points_on(column['date']),
                    'entries': standing.date_2_entries.get(column['date'], []),
                }
                for column in columns
            ],
        }
        for standing in scoreboard.standings
    ]
    return render(request, 'challenges/board.html', {
        'challenge': challenge,
        'scoreboard': scoreboard,
        'columns': columns,
        'rows': rows,
    })


@login_required
def player(request, user_id):
    """A player's profile as the others see it: who they are, how they stand and their medals."""
    user = get_object_or_404(get_user_model(), pk=user_id)
    participants = user.participants \
        .filter(has_paid=True) \
        .select_related('challenge') \
        .order_by('-challenge__start_date')
    if not participants and user != request.user:
        raise Http404
    if user == request.user:
        mark_seen(user)  # all the medals are here, so the window with the new ones doesn't open over them
    today = timezone.localdate()
    awards = best_awards(participants)
    context = {
        'player': user,
        'medals_by_challenge': [
            {
                'challenge': participant.challenge,
                'is_warmup': participant.challenge.is_warmup(today),
                'awards': awards.get(participant.id, []),
            }
            for participant in participants
        ],
    }
    challenge = Challenge.current()
    if participants and participants[0].challenge == challenge:
        scoreboard = build_scoreboard(challenge, today)
        standing = scoreboard.standing_of(participants[0])
        context.update({
            'standing': standing,
            'position': scoreboard.standings.index(standing) + 1,
            'player_count': len(scoreboard.standings),
            'is_warmup': challenge.is_warmup(today),
        })
    return render(request, 'challenges/player.html', context)


@login_required
def join(request):
    challenge = Challenge.current()
    if challenge is None:
        return render(request, 'challenges/join.html', {'challenge': None})
    participant = challenge.participant_for(request.user)
    can_join = participant is None and timezone.localdate() <= challenge.last_join_date
    if request.method == 'POST' and can_join:
        _participant, is_created = Participant.objects.get_or_create(challenge=challenge, user=request.user)
        if is_created:
            messages.success(request, _('You joined. Pay the entry fee; you can log exercise once an admin confirms it.'))
        return redirect('join')
    needs_payment = participant is not None and not participant.has_paid
    context = {
        'challenge': challenge,
        'participant': participant,
        'can_join': can_join,
        'needs_payment': needs_payment,
        'is_closed': participant is None and not can_join,
        'can_invite': timezone.localdate() <= challenge.last_join_date,
        'is_warmup': challenge.is_warmup(timezone.localdate()),
        'exercises': challenge.exercises.all(),
    }
    if needs_payment:  # people who saw the QR code before joining paid and never joined
        context['qr_svg'] = payment_qr_svg(challenge, request.user)
        context['payment_message'] = payment_message(challenge, request.user)
    return render(request, 'challenges/join.html', context)


def figure_template(exercise):
    """The drawing of an exercise, if one was drawn for its key."""
    if not exercise.key:
        return None
    name = f'challenges/figures/{exercise.key}.svg'
    try:
        get_template(name)
    except TemplateDoesNotExist:
        return None
    return name


@login_required
def exercises(request):
    challenge = Challenge.current()
    if challenge is None:
        return redirect('join')
    return render(request, 'challenges/exercises.html', {
        'challenge': challenge,
        'cards': [
            {'exercise': exercise, 'figure': figure_template(exercise)}
            for exercise in challenge.exercises.all()
        ],
    })


def with_query(query, **changes):
    """The address of this page with some of its filters changed; None removes one."""
    query = query.copy()
    for name, value in changes.items():
        query.pop(name, None)
        if value is not None:
            query[name] = value
    return f'?{query.urlencode()}'


def period_presets(query, filters, today):
    """Links to the usual periods, keeping the other filters."""
    periods = [
        (_('All time'), (None, None)),
        (_('This month'), period_bounds(MONTH, today)),
        (_('Last month'), previous_bounds(MONTH, today)),
        (_('This year'), period_bounds(YEAR, today)),
        (_('Last year'), previous_bounds(YEAR, today)),
    ]
    return [
        {
            'label': label,
            'url': with_query(
                query,
                since=first_date.isoformat() if first_date else None,
                until=last_date.isoformat() if last_date else None,
            ),
            'is_on': (filters.first_date, filters.last_date) == (first_date, last_date),
        }
        for label, (first_date, last_date) in periods
    ]


@login_required
def stats(request):
    """Anyone's statistics across all challenges, the warm-ups included, which the board leaves out from the start."""
    form = StatsFilterForm(request.GET, user=request.user)
    player = form.value_of('player') or request.user
    filters = Filters(
        challenge=form.value_of('challenge'),
        phase=form.value_of('phase') or '',
        exercise=form.value_of('exercise') or '',
        first_date=form.value_of('since'),
        last_date=form.value_of('until'),
    )
    today = timezone.localdate()
    player_stats = Stats(player, filters, today)
    rows = ranking(filters)
    for row in rows:
        row['url'] = with_query(request.GET, player=str(row['user'].pk))
    return render(request, 'challenges/stats.html', {
        'form': form,
        'player': player,
        'stats': player_stats,
        'chart': player_stats.chart,
        'exercises': player_stats.exercises,
        'challenges': player_stats.challenges,
        'ranking': rows,
        'presets': period_presets(request.GET, filters, today),
    })


@staff_member_required
def manage_participants(request):
    challenge = Challenge.current()
    if request.method == 'POST':
        action = request.POST['action']
        if action == 'approve':
            user = get_object_or_404(get_user_model().objects.waiting_for_approval(), id=request.POST['user'])
            user.is_approved = True
            user.save(update_fields=['is_approved'])
            send_approval_email(user)
            messages.success(request, _('%(user)s approved.') % {'user': user})
        elif action == 'reject':
            user = get_object_or_404(get_user_model().objects.waiting_for_approval(), id=request.POST['user'])
            user.delete()
            messages.success(request, _('Registration %(email)s deleted.') % {'email': user.email})
        elif action == 'toggle_paid':
            participant = get_object_or_404(Participant, id=request.POST['participant'], challenge=challenge)
            participant.has_paid = not participant.has_paid
            participant.paid_at = timezone.now() if participant.has_paid else None
            participant.save(update_fields=['has_paid', 'paid_at'])
        return redirect('manage_participants')

    participants = []
    if challenge:
        participants = challenge.participants \
            .select_related('user') \
            .order_by('-has_paid', 'created_at')
    paid_count = sum(participant.has_paid for participant in participants)
    return render(request, 'challenges/manage_participants.html', {
        'challenge': challenge,
        'users_waiting_for_approval': get_user_model().objects.waiting_for_approval(),
        'participants': participants,
        'paid_count': paid_count,
        'collected': paid_count * challenge.entry_fee if challenge else 0,
    })
