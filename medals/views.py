import collections

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from challenges.models import Challenge
from medals.catalog import FINAL, LINE_2_LEVEL_NAMES, MEDALS, METAL, POTATO, STAMP
from medals.models import best_awards, mark_seen


@staff_member_required
def medal_list(request):
    """How many players have which medal and who they are, and every medal with its levels. Only admins see it; players
    find out by getting one."""
    challenge = Challenge.current()
    if challenge is None:
        return redirect('join')
    participants = challenge.participants.filter(has_paid=True).select_related('user')
    awards = best_awards(participants)
    medal_and_level_2_holders = collections.defaultdict(list)
    for participant in participants:
        for award in awards.get(participant.id, []):
            medal_and_level_2_holders[award.medal_key, award.level].append(
                {'user': participant.user, 'awarded_on': award.awarded_on},
            )
    for holders in medal_and_level_2_holders.values():
        holders.sort(key=lambda holder: (holder['awarded_on'], holder['user'].display_name))

    lines = []
    for line in [METAL, POTATO, STAMP, FINAL]:
        medals = [medal_row(medal, challenge, medal_and_level_2_holders) for medal in MEDALS if medal.line == line]
        lines.append({'line': line, 'level_names': LINE_2_LEVEL_NAMES.get(line, []), 'medals': medals})
    return render(request, 'medals/medal_list.html', {
        'challenge': challenge,
        'is_warmup': challenge.is_warmup(timezone.localdate()),
        'lines': lines,
        'medal_count': len(MEDALS),
        'given_count': sum(medal['holder_count'] for line in lines for medal in line['medals']),
        'given_medal_count': sum(medal['holder_count'] > 0 for line in lines for medal in line['medals']),
        'holder_count': len(awards),
        'player_count': len(participants),
    })


def medal_row(medal, challenge, medal_and_level_2_holders):
    levels = [
        {
            'number': level,
            'name': medal.level_name(level),
            'icon': medal.icon(level),
            'amount': medal.amount(level),
            'reason': medal.reason_for(level, challenge),
            # A metal medal has one joke for more levels.
            'joke': medal.joke_for(level, challenge) if medal.is_first_with_joke(level) else '',
            'holders': medal_and_level_2_holders[medal.key, level],
        }
        for level in medal.levels
    ]
    return {
        'key': medal.key,
        'name': medal.name,
        'condition': medal.condition or medal.reason_for(1, challenge),
        'has_levels': len(levels) > 1,
        'levels': levels,
        'holder_count': sum(len(level['holders']) for level in levels),
    }


@login_required
@require_POST
def medals_seen(request):
    """The window with new medals was closed."""
    last_award_id = request.POST.get('last_award_id', '')
    if not last_award_id.isdecimal():
        return HttpResponseBadRequest()
    mark_seen(request.user, int(last_award_id))
    return HttpResponse(status=204)
