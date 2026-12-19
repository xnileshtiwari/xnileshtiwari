"""Draw a self-contained SVG from the public GitHub activity calendar."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import urllib.request


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs and "data-level" in attrs:
            day = date.fromisoformat(attrs["data-date"])
            level = int(attrs["data-level"])
            if level not in range(5):
                raise ValueError("Unexpected contribution level")
            self.levels[day] = level


def get_calendar(source):
    calendar = Calendar()
    calendar.feed(source)
    if len(calendar.levels) < 360:
        raise ValueError("Incomplete calendar, keeping previous grid")
    last = max(calendar.levels)
    start = last - timedelta(days=364 + (last.weekday()+1)%7)
    count = re.search(r'([\d,]+)\s+contributions?\s+in the last year', source)
    label = f'{int(count[1].replace(",", "")):,} CONTRIBUTIONS' if count else 'CONTRIBUTIONS'
    return label, [calendar.levels.get(start + timedelta(days=i), 0) for i in range(371)]


def route():
    # Each pair of rows makes a hairpin. The bends sweep into the next lane.
    points = []
    for left, right, step in [(0, 8, 1), (8, 21, -1), (21, 32, 1),
                              (32, 39, -1), (39, 48, 1), (48, 53, -1)]:
        for y in (range(7) if step == 1 else reversed(range(7))):
            row = list(range(left, right))
            if y % 2:
                row.reverse()
            points.extend((x, y) for x in row)
    assert len(set(points)) == len(points) == 371
    assert all(abs(x-a)+abs(y-b) == 1 for (x, y), (a, b) in zip(points, points[1:]))
    return points


def track_path(points):
    # Soft corners between consecutive cells, just enough room for the car.
    centers = [(x*20+10, y*20+10) for x, y in points]
    path = 'M%d %d' % centers[0]
    for (x, y), (a, b) in zip(centers, centers[1:]):
        path += f'Q{x} {y} {(x+a)//2} {(y+b)//2}'
    return path + 'L%d %d' % centers[-1]


FONT = {
    'O': '69996', 'N': '9db99', 'E': 'f8e8f', 'M': '9f999',
    'R': 'e9ea9', 'C': '78887', 'I': 'e444e', 'T': 'f4444'
}


def message(words):
    width = len(words)*5 - 1
    pixels = []
    for i, letter in enumerate(words):
        for y, row in enumerate(FONT.get(letter, '00000')):
            for x in range(4):
                if int(row, 16) & (8 >> x):
                    pixels.append(((53-width)//2 + i*5+x, y+1))
    for side in [0, 49]:
        for y in range(1, 6):
            for x in range(4):
                if (x+y) % 2:
                    pixels.append((side+x, y))
    return ''.join(f'M{20*x+2} {20*y+2}h16v16h-16z' for x, y in pixels)


def cars(points, name, paint, trail):
    path = track_path(points)
    css = f'.{name}{{offset-path:path("{path}");animation:race 14s linear infinite}}'
    body = []
    for i in reversed(range(1, 17)):
        size = min(15, 20-i)
        body.append(f'<g class="{name}" style="animation-delay:{i*.05:.2f}s">'
                    f'<rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" '
                    f'rx="2" fill="{trail}" opacity="{(17-i)/16:.2f}"/></g>')
    body.append(f'''<g class="{name}">
    <path d="M10 -6L46 -13V13L10 6Z" fill="url(#beam)"/>
    <path d="M-16 -10H10L17 -5V5L10 10H-16Z" fill="{paint}" stroke="#080707" stroke-width="2"/>
    <path fill="#131419" d="M1 -7L8 -6V6L1 7L3 0ZM-10 -7H-6V7H-10Z"/>
    <path stroke="#fffde1" stroke-width="4" d="M13 -7V-2M13 2V7"/>
    <path stroke="#ff4b23" stroke-width="4" d="M-15 -8V-3M-15 3V8"/>
    <path stroke="#121011" stroke-width="3" d="M-18 -11V11"/>
    </g>''')
    return css, '\n'.join(body)


def render(label, levels):
    points = route()
    one, two = points[:186], points[:184:-1]
    css1, first = cars(one, 'white', '#fff2d6', '#ff4824')
    css2, second = cars(two, 'red', '#fa371c', '#fff0cd')
    colors = ['#28292b', '#963222', '#da4725', '#ff7850', '#ffe9ba']
    cells = []
    for i, (x, y) in enumerate(points):
        # Cars meet at the midpoint. Each consumed cell returns before the next lap.
        t = min(i, 370-i)*.05
        color = colors[levels[7*x+y]]
        cells.append(f'<rect x="{20*x+2}" y="{20*y+2}" width="16" height="16" rx="3" '
                     f'fill="{color}" style="animation-delay:{t:.2f}s"/>')
    tach = ''.join(f'M{x} 0h9l-6 14h-9z' for x in range(0, 325, 13))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="225" viewBox="0 0 1120 225">
<title>GitHub Grand Prix · {label.lower()} · One more commit</title>
<defs>
<linearGradient id="beam"><stop stop-color="#fff1c4" stop-opacity=".8"/><stop offset="1" stop-color="#ffeeb4" stop-opacity="0"/></linearGradient>
<clipPath id="meter"><rect width="330" height="16" class="rev"/></clipPath>
</defs>
<style>
.live,.words{{display:none}}
@media(prefers-reduced-motion:no-preference){{
.live,.words{{display:inline}}
.live{{animation:visible 14s linear infinite}}
.live g{{opacity:0}}
{css1}
{css2}
.grid rect{{animation:eat 14s linear infinite}}
.grid{{animation:lights 14s linear infinite}}
.words{{animation:words 14s linear infinite;opacity:0}}
.end{{animation-delay:1.45s}}
.rev{{animation:rev 3s ease-in-out infinite}}
}}
@keyframes race{{0%{{opacity:1;offset-distance:0}}66.0714%,100%{{opacity:1;offset-distance:100%}}}}
@keyframes visible{{0%,65.6%{{opacity:1}}67%,99%{{opacity:0}}100%{{opacity:1}}}}
@keyframes eat{{0%,24%{{opacity:.09}}30%,99.99%{{opacity:1}}}}
@keyframes lights{{0%,65%,98%,100%{{opacity:1}}68%,90%{{opacity:.1}}}}
@keyframes words{{0%,67%,78%,100%{{opacity:0}}69%,76.5%{{opacity:1}}}}
@keyframes rev{{0%,100%{{width:105px}}38%{{width:250px}}48%{{width:175px}}82%{{width:330px}}}}
</style>
<rect width="1120" height="225" fill="#0d0d0e"/>
<g font-family="Arial, Liberation Sans, sans-serif" font-weight="bold" font-size="20" fill="#fff0d9" letter-spacing="1">
<text x="32" y="36" font-style="italic">GITHUB GP</text>
<g transform="translate(180 21)"><path fill="#3a3633" d="{tach}"/><path fill="#fc4929" clip-path="url(#meter)" d="{tach}"/></g>
<text x="1088" y="36" text-anchor="end" font-family="monospace">{label}</text>
</g>
<g transform="translate(30 60)">
<g class="grid">
{chr(10).join(cells)}
</g>
<g class="live">{first}{second}</g>
<path class="words" fill="#fff1d8" d="{message("ONE MORE")}"/>
<path class="words end" fill="#ff4b21" d="{message("COMMIT")}"/>
</g>
</svg>
'''


if __name__ == '__main__':
    if len(sys.argv) == 2:
        html = Path(sys.argv[1]).read_text()
    else:
        url = 'https://github.com/users/xnileshtiwari/contributions'
        with urllib.request.urlopen(url, timeout=30) as response:
            html = response.read().decode()
    svg = render(*get_calendar(html))
    Path(__file__).with_name('lap.svg').write_text(svg)
    static = re.sub(r'<style>.*?</style>', '<style>.live,.words{display:none}</style>', svg, flags=re.S)
    Path(__file__).with_name('grid.svg').write_text(static)
