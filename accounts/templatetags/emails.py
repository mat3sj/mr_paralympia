"""Absolute links for emails: some are sent outside a request, and a link in an email can't be relative."""
from urllib.parse import urlsplit

from django import template
from django.conf import settings
from django.urls import reverse

register = template.Library()


@register.simple_tag
def absolute_url(name):
    return settings.SITE_URL + reverse(name)


@register.simple_tag
def site_domain():
    return urlsplit(settings.SITE_URL).netloc
