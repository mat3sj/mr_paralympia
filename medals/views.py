from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from challenges.models import Challenge
from medals.catalog import FINAL, MEDALS, METAL, POTATO, STAMP
from medals.models import best_awards, mark_seen


@staff_member_required
def medal_list(request):
    """Every medal with its levels and who has them. Only admins see it; players find out by getting one."""
    challenge = Challenge.current()
    if challenge is None:
        return redirect('join')
    participants = challenge.participants.filter(has_paid=True).select_related('user')
    awards = best_awards(participants)
    medal_key_2_level_2_users = {medal.key: {level: [] for level in medal.levels} for medal in MEDALS}
    for participant in participants:
        for award in awards.get(participant.id, []):
            medal_key_2_level_2_users[award.medal_key].setdefault(award.level, []).append(participant.user)
    return render(request, 'medals/medal_list.html', {
        'challenge': challenge,
        'medal_count': len(MEDALS),
        'lines': [
            {
                'line': line,
                'medals': [
                    {
                        'name': medal.name,
                        'condition': medal.condition or medal.reason_for(1, challenge),
                        'has_levels': len(medal.levels) > 1,
                        'levels': [
                            {
                                'name': medal.level_name(level),
                                'icon': medal.icon(level),
                                'amount': medal.amount(level),
                                # A metal medal has one joke for more levels.
                                'joke': medal.joke_for(level, challenge) if medal.is_first_with_joke(level) else '',
                                'users': medal_key_2_level_2_users[medal.key][level],
                            }
                            for level in medal.levels
                        ],
                    }
                    for medal in MEDALS
                    if medal.line == line
                ],
            }
            for line in [METAL, POTATO, STAMP, FINAL]
        ],
    })


@login_required
@require_POST
def medals_seen(request):
    """The window with new medals was closed."""
    last_award_id = request.POST.get('last_award_id', '')
    if not last_award_id.isdecimal():
        return HttpResponseBadRequest()
    mark_seen(request.user, int(last_award_id))
    return HttpResponse(status=204)
