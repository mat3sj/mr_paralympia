import logging
import smtplib

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string
from django.utils import translation

from accounts.rich_text import html_to_text

logger = logging.getLogger(__name__)

# The server refused one email; the connection still works for the others.
REFUSED_EMAIL_ERRORS = (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError)


def send_email(template_prefix, recipients, context):
    """Sends templates/account/email/<template_prefix>_*: text with an HTML alternative, like allauth's emails."""
    path = f'account/email/{template_prefix}'
    subject = ' '.join(render_to_string(f'{path}_subject.txt', context).split())
    message = EmailMultiAlternatives(subject, render_to_string(f'{path}_message.txt', context).strip(), to=recipients)
    message.attach_alternative(render_to_string(f'{path}_message.html', context), 'text/html')
    message.send()


def send_approval_email(user):
    with translation.override(user.language):
        send_email('account_approved', [user.email], {'user': user})


def send_new_registration_email(user):
    """Tells the admins, in the site's language, that the user waits for approval."""
    recipients = [email for _name, email in settings.ADMINS]
    if not recipients:
        return
    with translation.override(settings.LANGUAGE_CODE):
        send_email('new_registration', recipients, {'user': user})


def send_admin_email(users, subject, body, reply_to):
    """Sends what an admin wrote (body is from clean_html) to each user apart, so nobody sees the others' addresses.

    Returns the users it was not sent to.
    """
    text = html_to_text(body)
    failed_users = []
    connection = get_connection()
    try:
        connection.open()
        for user in users:
            context = {'subject': subject, 'body': body, 'text': text}
            with translation.override(user.language):
                message = EmailMultiAlternatives(
                    subject,
                    render_to_string('accounts/email/admin_message.txt', context).strip(),
                    to=[user.email],
                    reply_to=[reply_to],
                    connection=connection,
                )
                message.attach_alternative(render_to_string('accounts/email/admin_message.html', context), 'text/html')
            try:
                message.send()
            except REFUSED_EMAIL_ERRORS:
                logger.exception('An email to user %s was refused', user.pk)
                failed_users.append(user)
            except (smtplib.SMTPException, OSError):
                logger.exception('Sending emails stopped at user %s', user.pk)
                return failed_users + users[users.index(user):]
    except (smtplib.SMTPException, OSError):
        logger.exception('The email server is not available')
        return users
    finally:
        connection.close()
    return failed_users
