"""Sync API for Čárky, which reads and writes the exercise entries of paid participants every minute."""
import datetime
import json
import secrets
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.http import Http404, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from challenges.models import Challenge, Entry
from challenges.standings import build_scoreboard, date_range

MAX_AMOUNT = 99999
ONE_DECIMAL = Decimal('0.1')


def is_authorized(request):
    authorization = request.headers.get('Authorization', '')
    return secrets.compare_digest(authorization.encode(), f'Bearer {settings.SYNC_TOKEN}'.encode())


def parse_date(value):
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def parse_amount(value):
    """A number from 0 to 99999 with at most one decimal place, given as a string or a number, or None."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or not 0 <= amount <= MAX_AMOUNT or amount != amount.quantize(ONE_DECIMAL):
        return None
    return amount


def format_amount(amount):
    """40.0 → '40', 5.5 → '5.5'."""
    return f'{amount.normalize():f}'


def first_open_date(scoreboard):
    """The first day that still takes changes, or None before the start and once every day is locked."""
    challenge = scoreboard.challenge
    first_date = max(challenge.start_date, scoreboard.today - datetime.timedelta(days=challenge.edit_days))
    return next((date for date in date_range(first_date, scoreboard.today) if scoreboard.is_editable(date)), None)


def describe_challenge(scoreboard):
    """The rules Čárky applies to the players' exercises: units, points, the daily minimum and which days are open."""
    challenge = scoreboard.challenge
    open_from = first_open_date(scoreboard)
    return {
        'start_date': challenge.start_date.isoformat(),
        'end_date': scoreboard.finished_on.isoformat() if scoreboard.finished_on else None,
        'open_from': open_from.isoformat() if open_from else None,
        'edit_days': challenge.edit_days,
        'first_day_minimum': challenge.first_day_minimum,
        'minimum_increment': challenge.minimum_increment,
        'exercises': [
            {
                'key': exercise.key,
                'unit': exercise.unit,
                'points_per_unit': format_amount(exercise.points_per_unit),
                'whole_points': exercise.whole_points,
            }
            for exercise in challenge.exercises.exclude(key='')
        ],
    }


def read_entries(request, scoreboard, today):
    from_text = request.GET.get('from', '')
    from_date = parse_date(from_text)
    if from_text and from_date is None:
        return JsonResponse({'error': 'invalid from'}, status=400)
    approved_emails = get_user_model().objects \
        .filter(models.Q(is_approved=True) | models.Q(is_staff=True), is_active=True) \
        .values_list('email', flat=True)
    rules = describe_challenge(scoreboard) if scoreboard else None
    players = [standing.participant.user.email for standing in scoreboard.standings] if scoreboard else []
    from_date = from_date or (parse_date(rules['open_from']) if rules else None)
    entries = []
    if scoreboard and from_date:
        challenge = scoreboard.challenge
        entries = Entry.objects \
            .filter(
                participant__challenge=challenge,
                participant__has_paid=True,
                date__gte=max(from_date, challenge.start_date),
                date__lte=today,
            ) \
            .exclude(exercise__key='') \
            .select_related('participant__user', 'exercise') \
            .order_by('date', 'participant__user__email', 'exercise__order')
    return JsonResponse({
        'today': today.isoformat(),
        'challenge': rules,
        'approved_emails': sorted({email.lower() for email in approved_emails}),
        'players': sorted({email.lower() for email in players}),
        'entries': [
            {
                'email': entry.participant.user.email.lower(),
                'exercise': entry.exercise.key,
                'date': entry.date.isoformat(),
                'amount': format_amount(entry.amount),
            }
            for entry in entries
        ],
    })


def write_entry(scoreboard, email_2_participant, key_2_exercise, item):
    """Saves one entry the way DayForm.save() does and says how it went: saved, locked or invalid."""
    if not isinstance(item, dict):
        return 'invalid'
    email = item.get('email')
    key = item.get('exercise')
    participant = email_2_participant.get(email.strip().lower()) if isinstance(email, str) else None
    exercise = key_2_exercise.get(key) if isinstance(key, str) else None
    date = parse_date(item.get('date'))
    amount = parse_amount(item.get('amount'))
    if participant is None or exercise is None or date is None or amount is None:
        return 'invalid'
    if date < scoreboard.challenge.start_date or not scoreboard.is_editable(date):
        return 'locked'
    if amount:
        Entry.objects.update_or_create(
            participant=participant,
            exercise=exercise,
            date=date,
            defaults={'amount': amount},
        )
    else:
        Entry.objects \
            .filter(participant=participant, exercise=exercise, date=date) \
            .delete()
    return 'saved'


def write_entries(request, scoreboard):
    try:
        items = json.loads(request.body)['entries']
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'error': 'invalid json'}, status=400)
    if not isinstance(items, list):
        return JsonResponse({'error': 'invalid json'}, status=400)
    if scoreboard is None:
        return JsonResponse({'results': ['invalid'] * len(items)})
    email_2_participant = {
        standing.participant.user.email.lower(): standing.participant
        for standing in scoreboard.standings
    }
    key_2_exercise = {exercise.key: exercise for exercise in scoreboard.challenge.exercises.exclude(key='')}
    with transaction.atomic():
        results = [write_entry(scoreboard, email_2_participant, key_2_exercise, item) for item in items]
    return JsonResponse({'results': results})


@csrf_exempt
@require_http_methods(['GET', 'POST'])
def sync(request):
    """GET lists the players and their recent entries, POST saves entries; 404 while SYNC_TOKEN is empty."""
    if not settings.SYNC_TOKEN:
        raise Http404
    if not is_authorized(request):
        return JsonResponse({'error': 'unauthorized'}, status=401)
    today = timezone.localdate()
    challenge = Challenge.current()
    scoreboard = build_scoreboard(challenge, today) if challenge else None
    if request.method == 'POST':
        return write_entries(request, scoreboard)
    return read_entries(request, scoreboard, today)
