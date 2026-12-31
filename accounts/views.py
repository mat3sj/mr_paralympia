from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import REDIRECT_FIELD_NAME, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from accounts.forms import ProfileForm
from challenges.models import Challenge, Participant
from medals.models import best_awards

# The filters of the users page, in its order; an account has exactly one of these statuses.
ACCOUNT_STATUSES = ['approved', 'waiting', 'unverified', 'inactive', 'admin']


@login_required
def profile(request):
    # A copy, so a form that fails validation leaves request.user (avatar, layout) as it is saved.
    user = get_user_model().objects.get(pk=request.user.pk)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=user)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        messages.success(request, _('Profile saved.'))
        response = redirect('home' if user.has_app_access else 'waiting_for_approval')
        response.set_cookie(settings.LANGUAGE_COOKIE_NAME, user.language, max_age=365 * 24 * 3600)
        return response
    challenge = Challenge.current()
    participant = challenge.paid_participant_for(user) if challenge else None
    return render(request, 'accounts/profile.html', {
        'form': form,
        'awards': best_awards([participant]).get(participant.id) if participant else None,
    })


@login_required
def waiting_for_approval(request):
    if request.user.is_approved or request.user.is_staff:
        return redirect('home')
    return render(request, 'accounts/waiting_for_approval.html')


@require_POST
def switch_language(request):
    language = request.POST['language']
    if language not in dict(settings.LANGUAGES):
        language = settings.LANGUAGE_CODE
    if request.user.is_authenticated:
        request.user.language = language
        request.user.save(update_fields=['language'])
    next_url = request.POST.get('next', '/')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = '/'
    response = redirect(next_url)
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, language, max_age=365 * 24 * 3600)
    return response


def account_status(user):
    """admin, inactive, approved, waiting (for approval, with a confirmed email) or unverified (an email never
    confirmed: such an account can't sign in, so it is mostly a spam bot)."""
    if user.is_staff:
        return 'admin'
    if not user.is_active:
        return 'inactive'
    if user.is_approved:
        return 'approved'
    return 'waiting' if user.has_verified_email else 'unverified'


@staff_member_required
def manage_users(request):
    """Every account, newest first, whether it plays the current challenge, and deleting spam."""
    User = get_user_model()
    if request.method == 'POST':
        # Admins are kept, so nobody deletes themselves or the last way in.
        user = get_object_or_404(User.objects.filter(is_staff=False), id=request.POST['user'])
        if user.photo:
            user.photo.delete(save=False)
        user.delete()
        messages.success(request, _('Account %(email)s deleted.') % {'email': user.email})
        return redirect(request.get_full_path())

    challenge = Challenge.current()
    participants = Participant.objects.filter(challenge=challenge, user=OuterRef('pk'))
    users = User.objects \
        .annotate(
            has_verified_email=Exists(EmailAddress.objects.filter(user=OuterRef('pk'), verified=True)),
            has_joined=Exists(participants),
            has_paid=Exists(participants.filter(has_paid=True)),
            has_any_challenge=Exists(Participant.objects.filter(user=OuterRef('pk'))),
        ) \
        .order_by('-date_joined')
    for user in users:
        user.status = account_status(user)
    status = request.GET.get('status')
    if status not in ACCOUNT_STATUSES:
        status = None
    # Combines with the status, so approved people who forgot to join any challenge are easy to find.
    is_without_challenge = request.GET.get('challenge') == 'none'
    with_status = [user for user in users if status in (None, user.status)]
    without_challenge = [user for user in with_status if not user.has_any_challenge]
    counted_users = [user for user in users if not (is_without_challenge and user.has_any_challenge)]
    return render(request, 'accounts/manage_users.html', {
        'challenge': challenge,
        'users': without_challenge if is_without_challenge else with_status,
        'status': status,
        'status_counts': [
            (account_status, sum(user.status == account_status for user in counted_users))
            for account_status in ACCOUNT_STATUSES
        ],
        'user_count': len(counted_users),
        'is_without_challenge': is_without_challenge,
        'without_challenge_count': len(without_challenge),
    })


def admin_login(request):
    """Django admin signs in on the app's own sign-in page, so Google works there too, then goes back to the admin."""
    next_url = request.GET.get(REDIRECT_FIELD_NAME, '')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = reverse('admin:index')
    if not request.user.is_authenticated:
        return redirect_to_login(next_url)
    if request.user.is_staff:
        return redirect(next_url)
    messages.error(request, _('Django admin is for admins only.'))
    return redirect('home')
