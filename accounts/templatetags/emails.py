"""Absolute links for emails and link previews: emails are sent outside a request, and neither takes a relative link."""
import re
from urllib.parse import urlsplit

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.safestring import mark_safe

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


@register.simple_tag
def styled_body(body, p, link, font):
    """The HTML an admin wrote (from clean_html, so it is safe) with the inline styles the layout gives its texts."""
    tag_2_attributes = {
        'p': f'class="text" style="{p}{font}"',
        'h2': f'class="text" style="{p}font-size:17px;font-weight:900;{font}"',
        'ul': f'class="text" style="{p}padding-left:22px;{font}"',
        'ol': f'class="text" style="{p}padding-left:22px;{font}"',
        'li': 'style="margin:0 0 4px;"',
        'a': f'class="link" style="{link}"',
    }
    return mark_safe(re.sub(
        r'<(p|h2|ul|ol|li|a)(?=[ >])', lambda match: f'<{match[1]} {tag_2_attributes[match[1]]}', body,
    ))
