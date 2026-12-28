from django.utils.functional import SimpleLazyObject

from medals.models import unseen_awards


def new_medals(request):
    """The window with new medals in the app's layout. Lazy, so pages without it don't ask the database."""
    return {'new_medals': SimpleLazyObject(lambda: _new_medals(request.user))}


def _new_medals(user):
    awards = unseen_awards(user) if user.is_authenticated else []
    if not awards:
        return None
    return {'awards': awards, 'last_award_id': max(award.pk for award in awards)}
