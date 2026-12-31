"""The text of the emails admins write: the editor's HTML cut down to a few plain tags, and its text version."""
import re
from html import escape
from html.parser import HTMLParser

TAG_2_CLEAN_TAG = {
    'p': 'p', 'div': 'p', 'h1': 'h2', 'h2': 'h2', 'h3': 'h2', 'ul': 'ul', 'ol': 'ol', 'li': 'li',
    'b': 'strong', 'strong': 'strong', 'i': 'em', 'em': 'em', 'u': 'u', 'a': 'a',
}
PARAGRAPHS = ['p', 'h2']
LISTS = ['ul', 'ol']
BLOCKS = PARAGRAPHS + LISTS + ['li']
SKIPPED_WITH_CONTENT = ['script', 'style', 'title']
LINK_PATTERN = re.compile(r'(https?://|mailto:)\S+', re.IGNORECASE)


class Cleaner(HTMLParser):
    """Browsers differ in what their editors make, so whatever comes in, paragraphs, headings and lists come out side
    by side, every tag closed and the only attribute left is the address of a link."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.open_tags = []
        self.skipped_tag = None

    def open(self, tag, attributes=''):
        self.parts.append(f'<{tag}{attributes}>')
        self.open_tags.append(tag)

    def close_from(self, index):
        while len(self.open_tags) > index:
            self.parts.append(f'</{self.open_tags.pop()}>')

    def close_paragraph(self):
        for tag in PARAGRAPHS:
            if tag in self.open_tags:
                self.close_from(self.open_tags.index(tag))

    def ensure_block(self):
        """Text and inline tags always sit in a paragraph, a heading or a list item."""
        if self.open_tags and self.open_tags[-1] in LISTS:
            self.open('li')
        elif not self.open_tags:
            self.open('p')

    def handle_starttag(self, tag, attrs):
        if self.skipped_tag:
            return
        if tag in SKIPPED_WITH_CONTENT:
            self.skipped_tag = tag
        elif tag == 'br':
            self.ensure_block()
            self.parts.append('<br>')
        elif tag in TAG_2_CLEAN_TAG:
            self.open_clean_tag(TAG_2_CLEAN_TAG[tag], dict(attrs))

    def open_clean_tag(self, tag, attributes):
        if tag in PARAGRAPHS:
            if 'li' not in self.open_tags:
                self.close_from(0)
                self.open(tag)
        elif tag in LISTS:
            self.close_paragraph()
            if self.open_tags and self.open_tags[-1] in LISTS:
                self.open('li')
            self.open(tag)
        elif tag == 'li':
            lists = [index for index, open_tag in enumerate(self.open_tags) if open_tag in LISTS]
            if lists:
                self.close_from(lists[-1] + 1)
                self.open(tag)
        elif tag == 'a':
            url = (attributes.get('href') or '').strip()
            if LINK_PATTERN.fullmatch(url) and 'a' not in self.open_tags:
                self.ensure_block()
                self.open(tag, f' href="{escape(url)}"')
        else:
            self.ensure_block()
            self.open(tag)

    def handle_endtag(self, tag):
        if self.skipped_tag:
            if tag == self.skipped_tag:
                self.skipped_tag = None
            return
        tag = TAG_2_CLEAN_TAG.get(tag)
        if tag not in self.open_tags:
            return
        index = len(self.open_tags) - 1 - self.open_tags[::-1].index(tag)
        # An inline end tag that belongs outside this block doesn't close the block.
        if tag in BLOCKS or not any(open_tag in BLOCKS for open_tag in self.open_tags[index:]):
            self.close_from(index)

    def handle_data(self, data):
        if self.skipped_tag:
            return
        if not data.strip() and (not self.open_tags or self.open_tags[-1] in LISTS):
            return
        self.ensure_block()
        self.parts.append(escape(data))


def clean_html(html):
    cleaner = Cleaner()
    cleaner.feed(html)
    cleaner.close()
    cleaner.close_from(0)
    return re.sub(r'<(p|h2|li)></\1>', '', ''.join(cleaner.parts))


class TextMaker(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = ''
        self.lists = []  # the number of the last item of each open list, None in a bulleted one
        self.link = None  # (address, where its text starts)

    def handle_starttag(self, tag, attrs):
        if tag == 'br':
            self.text += '\n'
        elif tag in LISTS:
            self.lists.append(0 if tag == 'ol' else None)
            if len(self.lists) > 1:
                self.text += '\n'
        elif tag == 'li':
            indent = '  ' * (len(self.lists) - 1)
            if self.lists[-1] is None:
                self.text += f'{indent}- '
            else:
                self.lists[-1] += 1
                self.text += f'{indent}{self.lists[-1]}. '
        elif tag == 'a':
            self.link = (dict(attrs)['href'], len(self.text))

    def handle_endtag(self, tag):
        if tag in PARAGRAPHS:
            self.text += '\n\n'
        elif tag == 'li':
            self.text = self.text.rstrip('\n') + '\n'
        elif tag in LISTS:
            self.lists.pop()
            self.text += '\n'
        elif tag == 'a':
            url, start = self.link
            if self.text[start:].strip() != url:
                self.text += f' ({url})'

    def handle_data(self, data):
        self.text += data


def html_to_text(clean):
    """The text version of what clean_html returned."""
    maker = TextMaker()
    maker.feed(clean)
    maker.close()
    return re.sub(r'\n{3,}', '\n\n', maker.text.replace('\xa0', ' ')).strip()
