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
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.decorators.http import require_POST

from accounts.emails import send_admin_email
from accounts.forms import EmailUsersForm, ProfileForm
from accounts.rich_text import clean_html
from challenges.models import Challenge, Participant
from medals.models import best_awards

# The filters of the users page, in its order; an account has exactly one of these statuses.
ACCOUNT_STATUSES = ['approved', 'waiting', 'unverified', 'inactive', 'admin']
# Unverified addresses are mostly made up by bots, and emails that bounce hurt the delivery of all the others.
EMAILED_STATUSES = ['approved', 'waiting', 'admin']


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


def users_with_status(challenge):
    """Every account, newest first, with its status and whether it plays the challenge."""
    participants = Participant.objects.filter(challenge=challenge, user=OuterRef('pk'))
    users = list(
        get_user_model().objects
        .annotate(
            has_verified_email=Exists(EmailAddress.objects.filter(user=OuterRef('pk'), verified=True)),
            has_joined=Exists(participants),
            has_paid=Exists(participants.filter(has_paid=True)),
            has_any_challenge=Exists(Participant.objects.filter(user=OuterRef('pk'))),
        )
        .order_by('-date_joined')
    )
    for user in users:
        user.status = account_status(user)
        user.can_be_emailed = user.status in EMAILED_STATUSES
    return users


def user_filters():
    """The filters of the users page, which combine: the values each can have and which of them a user has."""
    contact_methods = [method for method, _label in get_user_model().CONTACT_METHOD_CHOICES]
    return {
        'status': (ACCOUNT_STATUSES, lambda user: user.status),
        'challenge': (['none'], lambda user: None if user.has_any_challenge else 'none'),
        'contact': (contact_methods + ['none'], lambda user: user.contact_method or 'none'),
    }


@staff_member_required
def manage_users(request):
    """Every account, newest first, whether it plays the current challenge, picking whom to email, and deleting spam."""
    if request.method == 'POST':
        # Admins are kept, so nobody deletes themselves or the last way in.
        user = get_object_or_404(get_user_model().objects.filter(is_staff=False), id=request.POST['user'])
        if user.photo:
            user.photo.delete(save=False)
        user.delete()
        messages.success(request, _('Account %(email)s deleted.') % {'email': user.email})
        return redirect(request.get_full_path())

    challenge = Challenge.current()
    users = users_with_status(challenge)
    filters = user_filters()
    active = {name: request.GET[name] for name, (values, _value_of) in filters.items() if request.GET.get(name) in values}

    def filtered(wanted):
        return [user for user in users if all(filters[name][1](user) == value for name, value in wanted.items())]

    def options(name):
        """The values of a filter with how many users each would show next to the other filters."""
        return [
            {
                'value': value,
                'count': len(filtered(active | {name: value})),
                'is_on': active.get(name) == value,
                'url': '?' + urlencode(active | {name: value}),
            }
            for value in filters[name][0]
        ]

    def without(name):
        return {other: value for other, value in active.items() if other != name}

    contact_labels = dict(get_user_model().CONTACT_METHOD_CHOICES) | {'none': _('not filled in')}
    return render(request, 'accounts/manage_users.html', {
        'challenge': challenge,
        'users': filtered(active),
        'status_options': options('status'),
        'all_statuses': {
            'count': len(filtered(without('status'))),
            'is_on': 'status' not in active,
            'url': '?' + urlencode(without('status')),
        },
        'challenge_options': options('challenge'),
        'challenge_off_url': '?' + urlencode(without('challenge')),
        'contact_options': [option | {'label': contact_labels[option['value']]} for option in options('contact')],
        'contact_off_url': '?' + urlencode(without('contact')),
    })


@staff_member_required
def email_users(request):
    """Writing an email to the users picked on the users page. Who it could not be sent to stays picked."""
    picked_ids = (request.POST if request.method == 'POST' else request.GET).getlist('user')
    users = [user for user in users_with_status(None) if str(user.pk) in picked_ids and user.can_be_emailed]
    if not users:
        messages.error(request, _('Pick at least one user first.'))
        return redirect('manage_users')

    form = EmailUsersForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        is_test = 'test' in request.POST
        recipients = [request.user] if is_test else users
        failed_users = send_admin_email(
            recipients, form.cleaned_data['subject'], form.cleaned_data['body'], reply_to=request.user.email,
        )
        sent_count = len(recipients) - len(failed_users)
        if sent_count and is_test:
            messages.success(request, _('A test went to %(email)s.') % {'email': request.user.email})
        elif sent_count:
            messages.success(request, ngettext(
                'Email sent to %(count)s user.', 'Email sent to %(count)s users.', sent_count,
            ) % {'count': sent_count})
        if failed_users:
            messages.error(request, _('The email could not be sent to: %(emails)s. Try it again later.') % {
                'emails': ', '.join(user.email for user in failed_users),
            })
        if not is_test:
            if not failed_users:
                return redirect('manage_users')
            users = failed_users
    return render(request, 'accounts/email_users.html', {
        'form': form,
        'users': users,
        # Only cleaned HTML goes back into the editor.
        'body': clean_html(form['body'].value() or ''),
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
