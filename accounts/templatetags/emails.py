"""Absolute links for emails and link previews: emails are sent outside a request, and neither takes a relative link."""
from urllib.parse import urlsplit

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse

register = template.Library()


@register.simple_tag
def absolute_url(name):
    return settings.SITE_URL + reverse(name)


@register.simple_tag
def absolute_static(path):
    return settings.SITE_URL + static(path)


@register.simple_tag
def site_domain():
    return urlsplit(settings.SITE_URL).netloc
