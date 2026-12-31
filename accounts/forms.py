import http.client
import io
import json
import logging
import re
import urllib.parse
import urllib.request

from allauth.account.forms import SignupForm as AllauthSignupForm
from django import forms
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from PIL import Image, ImageOps

from accounts.models import User
from accounts.rich_text import clean_html, html_to_text

logger = logging.getLogger(__name__)

TURNSTILE_VERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'


def is_turnstile_token_valid(token):
    """Fails closed: when Cloudflare can't be asked, the sign-up is refused with a form error."""
    payload = urllib.parse.urlencode({
        'secret': settings.TURNSTILE_SECRET_KEY,
        'response': token,
    }).encode()
    try:
        with urllib.request.urlopen(TURNSTILE_VERIFY_URL, payload, timeout=10) as response:
            return json.load(response)['success'] is True
    except (OSError, http.client.HTTPException, ValueError, KeyError):
        logger.exception('Turnstile verification failed')
        return False


class SignupForm(AllauthSignupForm):
    turnstile_site_key = settings.TURNSTILE_SITE_KEY

    def clean(self):
        cleaned_data = super().clean()
        if settings.TURNSTILE_SECRET_KEY:
            token = self.data.get('cf-turnstile-response', '')
            if not token or not is_turnstile_token_valid(token):
                raise forms.ValidationError(_('The anti-bot check failed. Reload the page and try again.'))
        return cleaned_data


class EmailUsersForm(forms.Form):
    subject = forms.CharField(label=_('Subject'), max_length=150)
    body = forms.CharField(label=_('Text'), widget=forms.HiddenInput)

    def clean_subject(self):
        return ' '.join(self.cleaned_data['subject'].split())  # a line break can't be in an email's subject

    def clean_body(self):
        body = clean_html(self.cleaned_data['body'])
        if not html_to_text(body):
            raise forms.ValidationError(_('Write the text of the email.'))
        return body


PHOTO_SIZE = (400, 400)


def shrink_photo(uploaded_file):
    """Rotates by EXIF, crops to a square and stores a small WEBP whatever size the upload was."""
    image = ImageOps.exif_transpose(Image.open(uploaded_file))
    image = ImageOps.fit(image.convert('RGB'), PHOTO_SIZE, Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, 'WEBP', quality=85)
    return ContentFile(buffer.getvalue(), name='photo.webp')


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            'photo', 'first_name', 'last_name', 'nickname', 'birth_year', 'hometown', 'job', 'hobbies', 'contact_method', 'phone',
            'language', 'gets_monthly_newsletter', 'gets_quarterly_newsletter', 'gets_yearly_newsletter',
            'gets_medal_emails',
        ]
        widgets = {
            'photo': forms.FileInput(attrs={'accept': 'image/*'}),
            'birth_year': forms.NumberInput(attrs={'inputmode': 'numeric'}),
            'phone': forms.TextInput(attrs={'type': 'tel', 'autocomplete': 'tel', 'placeholder': '+420 777 123 456'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ['first_name', 'last_name', 'birth_year', 'contact_method']:
            self.fields[field_name].required = True

    def clean_birth_year(self):
        birth_year = self.cleaned_data['birth_year']
        if not 1900 <= birth_year <= timezone.localdate().year:
            raise forms.ValidationError(_('Enter a real year of birth.'))
        return birth_year

    def clean_phone(self):
        """Spaces and dashes go; what is left is an optional + and 9 to 15 digits."""
        phone = re.sub(r'[\s\-/()]', '', self.cleaned_data['phone'])
        if phone and not re.fullmatch(r'\+?\d{9,15}', phone):
            raise forms.ValidationError(_('Enter a phone number, e.g. +420 777 123 456.'))
        return phone

    def clean(self):
        cleaned_data = super().clean()
        needs_phone = cleaned_data.get('contact_method') in User.PHONE_CONTACT_METHODS
        if needs_phone and not cleaned_data.get('phone') and 'phone' not in self.errors:
            self.add_error('phone', _('WhatsApp and SMS need a phone number.'))
        return cleaned_data

    def clean_photo(self):
        photo = self.cleaned_data['photo']
        if isinstance(photo, UploadedFile):
            return shrink_photo(photo)
        return photo

    def save(self):
        old_photo_name = self.initial['photo'].name
        user = super().save()
        if old_photo_name and old_photo_name != user.photo.name:
            user.photo.storage.delete(old_photo_name)
        return user
