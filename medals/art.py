"""The drawings of the medals as SVG: a body by the line and level, and the medal's own mark on it.

The app and the emails show them as PNG files, because email clients don't draw SVG; `manage.py draw_medals` makes them.
"""
import math

from medals.catalog import FINAL, METAL, POTATO, STAMP

# The mark of every medal, drawn with a line in a 24 × 24 square; # stands before a text.
KEY_2_MARK = {
    'attendance': 'M4 6h16v14H4zM4 10.5h16M8 3v5M16 3v5M8.5 15l2.5 2.5 4.5-4.5',
    'smorgasbord': 'M6 3v5a3 3 0 0 0 6 0V3M9 3v18M18 21V3c-4 2-4 9-1 11',
    'pusher': 'M6 3h6v18H6zM9 9.5h12M9 15.5v1.5',
    'hanging': 'M2 3h20M7 3l2 7 3 1.5 3-1.5 2-7M12 11.5V17l-2.5 5M12 17l2.5 5M12 5.6v.8',
    'marathon': 'M2 17V8l4.5 2.5L10 7l4 5 6 2c1.5.6 2 3 1 5H3.5c-1 0-1.5-1-1.5-2zM10 12l2-1.5M12.5 14.5l2-1.5',
    'seaside': (
        'M10 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0zM22 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0zM6 16l3.5-8H15l3 8M9.5 8l3.5 '
        '8 2.5-6M7.5 6H11M15 8l-.5-3h3'
    ),
    'carp': 'M2 12c4-7 12-7 16 0-4 7-12 7-16 0zM18 12l4.5-5v10zM7 10.5v.5M11 8.5c1.5 2 1.5 5 0 7',
    'tin_man': 'M12 1.5V4M12 4L5 10h14zM7 10v9.5c0 1 1 2 2 2h6c1 0 2-1 2-2V10M10 13.5v.5M14 13.5v.5M10 18h4',
    'patient': 'M4.2 14.2l10-10a4 4 0 0 1 5.6 5.6l-10 10a4 4 0 0 1-5.6-5.6zM8.5 10l5.5 5.5M12 7.5l4.5 4.5M11.2 12h1.6',
    'carpenter': 'M1.5 8h21v5h-21zM5 10.5h5M13 10.5h2M6 13l-2.5 8M6 13l2.5 8M18 13l-2.5 8M18 13l2.5 8',
    'hundred': 'M2 6h20v12H2zM12 9.2a2.8 2.8 0 1 1 0 5.6 2.8 2.8 0 1 1 0-5.6zM5.5 9v.5M18.5 14.5v.5',
    'rubber': 'M1.5 12H5c1-6 2.5-6 3.5 0s2.5 6 3.5 0 2.5-6 3.5 0 2 4 3.5 0h3.5M4 9l-2.5 3L4 15M20 9l2.5 3-2.5 3',
    'overtime': 'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18zM12 7v5.5l4 2.5',
    'clean_record': 'M5 2.5h10l4 4v15H5zM15 2.5v4h4M8.5 13l2.5 2.5 4.5-5',
    'lazarus': 'M6 21V10a6 6 0 0 1 12 0v11M2.5 21h19M12 8v7M9 10.5h6',
    'chicken_leg': (
        'M13.5 3c5-1 8.5 3 7.5 7-1 4-5 5.5-8.5 5l-5 4.5a2.2 2.2 0 1 1-2.8 1.2 2.2 2.2 0 1 1 1.3-2.9L10 '
        '13c-1-4 0-9 3.5-10zM16 6.5c1.2.3 2 1.2 2 2.5'
    ),
    'accounting': 'M5 2.5h14v19H5zM8.5 6h7v3.5h-7zM8.8 13.5v.3M12 13.5v.3M15.2 13.5v.3M8.8 17.5v.3M12 17.5v.3M15.2 17.5v.3',
    'rest_day': (
        'M2.5 20V6M2.5 16.5h19V20M21.5 16.5V14a3 3 0 0 0-3-3H10v5.5M6.2 10.2a1.8 1.8 0 1 1 0 3.6 1.8 1.8 0 1 '
        '1 0-3.6M15 3h4l-4 4.5h4'
    ),
    'couch': 'M5 11V8a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v3M2 13a2 2 0 0 1 4 0v2.5h12V13a2 2 0 0 1 4 0v6H2zM5 19v2.5M19 19v2.5',
    'exactly': 'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18zM12 7.5a4.5 4.5 0 1 1 0 9 4.5 4.5 0 1 1 0-9zM12 11.8v.4',
    'broken_record': (
        'M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 1 1 0-19zM12 9.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 1 1 0-5zM12 '
        '5.8a6.2 6.2 0 0 1 6.2 6.2M5.8 12a6.2 6.2 0 0 0 6.2 6.2'
    ),
    'cinderella': 'M3 5c1.5 5.5 6 8.5 11 9.5 4 .8 7 1.5 8 4.5h-9.5L7 14v7H5v-9C3.5 10 2.5 7.5 3 5z',
    'round_numbers': 'M1.5 12c5.5-8 15.5-8 21 0-5.5 8-15.5 8-21 0zM12 9a3 3 0 1 1 0 6 3 3 0 1 1 0-6z',
    'cat': 'M4 3.5L8 7h8l4-3.5V13a8 8 0 0 1-16 0zM9 11.5v.5M15 11.5v.5M10.5 15.5L12 17l1.5-1.5',
    'sixth_sense': 'M4.5 21.5V10a7.5 7.5 0 0 1 15 0v11.5L17 19l-2.5 2.5L12 19l-2.5 2.5L7 19zM9.5 9.5v1M14.5 9.5v1',
    'monday': 'M20 12.5a8 8 0 1 1-2.5-6.3M20.5 2.5V7H16M11 9.5l1.8-1V16',
    'sponsor': (
        'M4.5 6.5c0-2 3-3.5 7.5-3.5s7.5 1.5 7.5 3.5S16.5 10 12 10 4.5 8.5 4.5 6.5zM4.5 6.5v5.5c0 2 3 3.5 7.5 '
        '3.5s7.5-1.5 7.5-3.5V6.5M4.5 12v5.5c0 2 3 3.5 7.5 3.5s7.5-1.5 7.5-3.5V12'
    ),
    'first_out': (
        'M5 8.5h11V21H5zM16 11.5h4.5v6H16M5 8.5C2.5 5.5 6 3 8 4.5c1-3 5.5-2.5 5.5 0 2.5-.5 4 2 2.5 4M8.8 '
        '12v5.5M12.2 12v5.5'
    ),
    'resolution': 'M4 6h16v14H4zM4 10.5h16M8 3v5M16 3v5M9.5 13l5 4.5M14.5 13l-5 4.5',
    'hangover': 'M7.5 2.5h9l-1 8a3.5 3.5 0 0 1-7 0zM12 14v7M8 21.5h8M8 7h8',
    'answer': '#42',
    'valentine': 'M12 20.5C4 15 2 11.5 2.5 8c.7-4.5 7-5.5 9.5-1 2.5-4.5 8.8-3.5 9.5 1 .5 3.5-1.5 7-9.5 12.5z',
    'easter': 'M12 2.5c4 0 7.5 6 7.5 11a7.5 7.5 0 0 1-15 0c0-5 3.5-11 7.5-11zM5 11.5l3.5 2.5 3.5-2.5 3.5 2.5 3.5-2.5',
    'april': 'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18zM8.8 9.5v.5M15.2 9.5v.5M8 15.5h8',
    'fourth': '#4.',
    'champion': 'M3 7l4.5 5L12 4l4.5 8L21 7l-2 12.5H5z',
}

STAMP_COLOR = '#5b2a96'


def points(count, radius, turn=0.0):
    """The corners of a regular shape around the middle of a medal."""
    angles = [2 * math.pi * index / count + turn for index in range(count)]
    return [(24 + radius * math.cos(angle), 24 + radius * math.sin(angle)) for angle in angles]


def path(corners):
    return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in corners) + 'z'


def polygon(count, radius, color, turn=0.0, outline=0):
    return f'<path d="{path(points(count, radius, turn))}" fill="{color}" stroke="{color}" ' \
           f'stroke-width="{outline}" stroke-linejoin="round"/>'


def star(count, outer_radius, inner_radius, color):
    outer = points(count, outer_radius, -math.pi / 2)
    inner = points(count, inner_radius, -math.pi / 2 + math.pi / count)
    corners = [corner for pair in zip(outer, inner) for corner in pair]
    return f'<path d="{path(corners)}" fill="{color}" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'


def disc(radius, color):
    return f'<circle cx="24" cy="24" r="{radius}" fill="{color}"/>'


def ring(radius, color, width):
    return f'<circle cx="24" cy="24" r="{radius}" fill="none" stroke="{color}" stroke-width="{width}"/>'


SHINE = (
    '<path d="M10.5 20a14.5 14.5 0 0 1 9-9" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="2.2" '
    'stroke-linecap="round"/>'
)
RIGHT_ANGLE = math.pi / 2

# (colour of the mark, body, scale of the mark, how much lower than the middle it sits)
METAL_BODIES = [
    ('#5a2f12', disc(22, '#8a4d22') + disc(18.5, '#d08b52') + SHINE, .92, 0),
    ('#3a4046', star(30, 22.2, 21, '#7c858d') + disc(18, '#c9d0d6') + ring(16, '#f4f7f9', 1.2) + SHINE, .88, 0),
    ('#5c4200', star(14, 22.5, 19.5, '#b98500') + disc(17.5, '#fbcf3b') + SHINE, .92, 0),
    (
        '#0d4148',
        polygon(8, 23, '#2f7681', math.pi / 8) + polygon(8, 19, '#b5e4e6', math.pi / 8) + SHINE,
        .92, 0,
    ),
    (
        '#fff',
        polygon(6, 22.5, '#0f4a99', RIGHT_ANGLE, outline=2) + polygon(6, 18.5, '#2f80e4', RIGHT_ANGLE) +
        '<path d="M8.5 15.5L24 6.5l15.5 9" fill="none" stroke="#a9d0ff" stroke-width="1.8" stroke-linecap="round" '
        'stroke-linejoin="round"/>',
        .8, 0,
    ),
    ('#fff', star(8, 22.8, 17.5, '#5b16ad') + disc(16, '#8f48ea') + ring(16, '#d6b6ff', 1.2), .84, 0),
    ('#ffdf9a', star(12, 23.5, 17, '#f28a00') + disc(16.5, '#7d2500') + ring(16.5, '#ffd98a', 1.4), .84, 0),
    (
        '#fff0c2',
        star(8, 23.5, 13, '#f2b82b') + f'<g transform="rotate(22.5 24 24)">{star(8, 22, 13, "#d3154a")}</g>' +
        disc(15.5, '#8c0b30') + ring(15.5, '#ffd45e', 1.6),
        .78, 0,
    ),
]

POTATO_SHAPE = 'M9 15C15 5 30 3 38 10c8 6 8 18 2 26-6 8-20 9-29 4C2 35 3 24 9 15z'
POTATO_INSIDE = 'M11 16c5-8 18-10 25-4 7 5 7 15 2 22-5 6-17 7-25 3-7-4-7-13-2-21z'


def potato(outline_color, color):
    return f'<path d="{POTATO_SHAPE}" fill="{outline_color}"/><path d="{POTATO_INSIDE}" fill="{color}"/>'


POTATO_BODIES = [
    (  # raw
        '#2b1705',
        potato('#7a4e24', '#bb854b') +
        '<path d="M12 13.5l2 1M37 15l1.5 1.5M9.5 31l1.5 1M34.5 36l1.8-.8" stroke="#5f3a16" stroke-width="2" '
        'stroke-linecap="round"/>',
        .92, .5,
    ),
    (  # boiled, still steaming
        '#4a3200',
        f'<g transform="translate(2.5 6) scale(.88)">{potato("#c08f1c", "#ffe48a")}</g>'
        '<path d="M16 7c-2-2 2-3.5 0-6M24 5.5c-2-2 2-3 0-5M32 7c-2-2 2-3.5 0-6" fill="none" stroke="#a9b2ba" '
        'stroke-width="2" stroke-linecap="round"/>',
        .84, 1.5,
    ),
    (  # smashed
        '#432b00',
        '<path d="M4 21l6-9 9 1 7-7 9 5 8 9-1 11-7 8-10 1-7 4-9-5-6-7z" fill="#a8781a" stroke="#a8781a" '
        'stroke-width="2" stroke-linejoin="round"/>'
        '<path d="M8 22l5-7 8 1 6-6 7 4 6 7-1 9-6 6-9 1-6 3-6-4-5-6z" fill="#f5c84f"/>'
        '<path d="M21 7l-1 6 3 2M42 28l-6-1-2 3M9 34l5-2" fill="none" stroke="#7b5406" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="4" cy="38" r="1.8" fill="#d8a631"/><circle cx="44" cy="40" r="2.2" fill="#d8a631"/>'
        '<circle cx="42" cy="8" r="1.6" fill="#d8a631"/>',
        .9, 0,
    ),
    (  # fries
        '#fff',
        '<g fill="#ffd75a" stroke="#c28a12" stroke-width="1.2" stroke-linejoin="round"><path d="M9 7l5-1.5 5 22h-5z"/>'
        '<path d="M17 2h5.5l.5 26h-5z"/><path d="M26 4.5l5 .5-2 24h-5z"/><path d="M34 3l4.8 1.8L34 28h-5z"/></g>'
        '<path d="M6 16c7 6.5 29 6.5 36 0l-4 28c-7 3-21 3-28 0z" fill="#cf4030" stroke="#8e2417" stroke-width="1.6" '
        'stroke-linejoin="round"/>',
        .86, 9.5,
    ),
    (  # a potato pancake
        '#2b1705',
        star(17, 22.3, 20.3, '#7a4a12') + disc(18.8, '#d2933c') +
        '<path d="M11 21l3-2M34 12.5l2 2M36.5 30l-2 2.5M15 35.5l2.5 1M24 8.5h2.5" stroke="#f4cc7c" '
        'stroke-width="2.2" stroke-linecap="round"/>'
        '<path d="M12 28.5l1 2M29.5 9.5l2 .5M38 22v2M27 39l-2.5.5" stroke="#8a5617" stroke-width="2.2" '
        'stroke-linecap="round"/>',
        .86, 0,
    ),
    (  # mash with butter on a plate
        '#432b00',
        '<ellipse cx="24" cy="41" rx="23.5" ry="5.5" fill="#8f99a3"/>'
        '<ellipse cx="24" cy="39.5" rx="23.5" ry="5" fill="#dde3e8"/>'
        '<path d="M4 38c-1-6 3-8 5-10-1-7 4-10 8-11 1-8 13-8 14 0 5 1 8 5 7 11 4 2 7 5 6 10-6 4-34 4-40 0z" '
        'fill="#fbe6a3" stroke="#c39a37" stroke-width="1.8"/>'
        '<path d="M19 8.5l7-3 5 4-7 3.5z" fill="#ffbe1a" stroke="#c98500" stroke-width="1.2" stroke-linejoin="round"/>',
        .76, 4,
    ),
    (  # a packet of instant mash
        '#4a1d12',
        '<path d="M8 8l2.67-4.5L13.33 8 16 3.5 18.67 8l2.66-4.5L24 8l2.67-4.5L29.33 8 32 3.5 34.67 8l2.66-4.5L40 '
        '8v36.5H8z" fill="#fff3d2" stroke="#a9793a" stroke-width="1.6" stroke-linejoin="round"/>'
        '<path d="M8.8 8.8h30.4v5H8.8zM8.8 38h30.4v5.7H8.8z" fill="#e0532f"/>',
        .8, 2,
    ),
    (  # a heap of starch
        '#39464f',
        '<path d="M1.5 44c5-1 8-6 11-14S18 11 24 11s8.5 11 11.5 19 6 13 11 14z" fill="#f3f6f8" stroke="#8f9ca6" '
        'stroke-width="1.6" stroke-linejoin="round"/>'
        '<g fill="#c4ced6"><circle cx="13" cy="14" r="1.7"/><circle cx="37" cy="17" r="2"/>'
        '<circle cx="31" cy="6" r="1.5"/><circle cx="17" cy="5" r="1.2"/><circle cx="7" cy="27" r="1.5"/></g>',
        .66, 8.5,
    ),
]
STAMP_BODY = (
    STAMP_COLOR,
    disc(22.7, '#f3ecfb') + ring(21.5, STAMP_COLOR, 2.4) +
    f'<circle cx="24" cy="24" r="17.8" fill="none" stroke="{STAMP_COLOR}" stroke-width="1.2" stroke-dasharray="3 1.6"/>',
    .92, 0,
)
GOLDEN_POTATO_BODY = ('#5c4200', potato('#b98500', '#fbcf3b') + SHINE, .92, 0)
CHAMPION_BODY = METAL_BODIES[-1]


def body_of(medal, level):
    if medal.line == METAL:
        return METAL_BODIES[level - 1]
    if medal.line == POTATO:
        return POTATO_BODIES[level - 1]
    if medal.line == STAMP:
        return STAMP_BODY
    assert medal.line == FINAL
    return CHAMPION_BODY if medal.key == 'champion' else GOLDEN_POTATO_BODY


def draw(medal, level):
    """The SVG of one level of a medal."""
    color, body, scale, lower_by = body_of(medal, level)
    mark = KEY_2_MARK[medal.key]
    if mark.startswith('#'):
        mark = f'<text x="12" y="18" text-anchor="middle" font-family="Lato" font-weight="900" font-size="17" ' \
               f'fill="{color}">{mark[1:]}</text>'
    else:
        mark = f'<path d="{mark}" fill="none" stroke="{color}" stroke-width="2.1" stroke-linecap="round" ' \
               f'stroke-linejoin="round"/>'
    offset = 24 - 12 * scale
    turn = -10 if medal.line == STAMP else 0
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><g transform="rotate({turn} 24 24)">{body}' \
           f'<g transform="translate({offset:g} {offset + lower_by:g}) scale({scale})">{mark}</g></g></svg>'
