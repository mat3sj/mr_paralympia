import math
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image

from medals.art import draw
from medals.catalog import MEDALS

SIZE = 216  # sharp at 72 px on a phone's screen, and small enough for an email
COLUMNS = 16
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


class Command(BaseCommand):
    help = ('Draws static/medals/*.png from medals/art.py: run it on your computer after changing a medal or its '
            'drawing. Chrome draws them all on one page, which is then cut up.')

    def add_arguments(self, parser):
        parser.add_argument('--chrome', default=CHROME, help='Path to Chrome or Chromium.')

    def handle(self, *args, chrome, **options):
        icons = [(medal, level) for medal in MEDALS for level in medal.levels]
        rows = math.ceil(len(icons) / COLUMNS)
        page = (
            '<!doctype html><meta charset="utf-8">'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lato:wght@900">'
            f'<style>body{{margin:0;display:grid;grid-template-columns:repeat({COLUMNS},{SIZE}px)}}'
            f'svg{{width:{SIZE}px;height:{SIZE}px;display:block}}</style>'
        ) + ''.join(draw(medal, level) for medal, level in icons)
        folder = settings.BASE_DIR / 'static' / 'medals'
        folder.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as temporary:
            page_path, sheet_path = Path(temporary) / 'medals.html', Path(temporary) / 'medals.png'
            page_path.write_text(page)
            subprocess.run([
                chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
                '--default-background-color=00000000', '--virtual-time-budget=5000', f'--user-data-dir={temporary}/chrome',
                f'--window-size={COLUMNS * SIZE},{rows * SIZE}', f'--screenshot={sheet_path}', page_path.as_uri(),
            ], check=True, capture_output=True, timeout=60)
            sheet = Image.open(sheet_path).convert('RGBA')
        for old in folder.glob('*.png'):
            old.unlink()
        for index, (medal, level) in enumerate(icons):
            row, column = divmod(index, COLUMNS)
            box = (column * SIZE, row * SIZE, (column + 1) * SIZE, (row + 1) * SIZE)
            icon = sheet.crop(box).quantize(colors=128, method=Image.Quantize.FASTOCTREE)
            icon.save(settings.BASE_DIR / 'static' / medal.icon(level), optimize=True)
        self.stdout.write(f'Drew {len(icons)} medals into {folder}.')
