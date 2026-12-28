"""Build the profile graphics from the same anonymous GitHub calendar visitors see."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

URL = "https://github.com/users/LEE1026icarus/contributions"
ASSETS = Path(__file__).resolve().parents[1] / "assets"


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.cells[attrs["id"]] = (date.fromisoformat(attrs["data-date"]), int(attrs["data-level"]))
        if tag == "tool-tip":
            self.tip = attrs.get("for")

    def handle_data(self, data):
        if self.tip:
            match = re.match(r"(No|[0-9,]+) contributions? on ", data.strip())
            if match:
                value = match[1].replace(",", "")
                self.counts[self.tip] = 0 if value == "No" else int(value)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

    def days(self):
        if not self.cells.keys() <= self.counts.keys():
            raise ValueError("Missing contribution counts")
        days = sorted((dt, level, self.counts[key]) for key, (dt, level) in self.cells.items())
        if not 365 <= len(days) <= 371 or days[0][0].weekday() != 6:
            raise ValueError("Unexpected calendar range")
        for i, (dt, level, count) in enumerate(days):
            if dt != days[0][0] + timedelta(days=i) or level not in range(5) or bool(level) != bool(count):
                raise ValueError("Inconsistent calendar cell")
        return days


def metrics(days):
    total = active = longest = run = 0
    for _, _, count in days:
        total += count
        if count:
            active += 1
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return total, active, longest


def snake_route(days):
    # Pick the shortest continuous left-to-right sweep. Enter and leave each
    # week on opposite sides of its active days so the body never crosses itself.
    paths = {row: [(-1, row)] for row in range(7)}
    for week in range((len(days) + 6) // 7):
        rows = [j for j, day in enumerate(days[week*7:week*7+7]) if day[2]]
        options = {}
        for end in range(7):
            for start, path in paths.items():
                if rows and not (min(start, end) <= min(rows) and max(start, end) >= max(rows)):
                    continue
                step = 1 if start <= end else -1
                candidate = path + [(week, j) for j in range(start, end + step, step)]
                if end not in options or len(candidate) < len(options[end]):
                    options[end] = candidate
        paths = options
    route = min(paths.values(), key=len)
    route.append((route[-1][0] + 1, route[-1][1]))
    return route


def calendar_svg(days):
    points = snake_route(days)
    delay = 11
    length = len(points) + delay + 22
    def percent(i):
        return f"{100*i/length:.3f}%"
    def xy(x, y):
        return 14 + x * 18, 14 + y * 18

    title = f"GitHub contributions from {days[0][0]} to {days[-1][0]}"
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" id="still" viewBox="0 0 964 136" width="964" height="136" role="img" aria-label="{title}">',
         f'<title>{title}</title>', '<style>',
         '.l0{fill:#e9eef3}.l1{fill:#9be9a8}.l2{fill:#40c463}.l3{fill:#30a14e}.l4{fill:#216e39}',
         '@media(prefers-color-scheme:dark){.l0{fill:#1c252f}.l1{fill:#0e4429}.l2{fill:#006d32}.l3{fill:#26a641}.l4{fill:#39d353}}',
         'svg:target .snake{display:none}svg:target .food{animation:none}',
         '@media(prefers-reduced-motion:reduce){.snake{display:none}.food{animation:none}}',
         '@keyframes travel{']
    for i, (x, y) in enumerate(points):
        a, b = xy(x, y)
        s.append(f'{percent(i)}{{transform:translate({a}px,{b}px)}}')
    s.append('100%{transform:translate(990px,72px)}}')
    s.append('.snake>*{animation:travel 25s linear infinite both}')
    s.append('.food{animation:25s linear infinite}')
    times = {}
    for i, point in enumerate(points):
        times.setdefault(point, i)
    cells = []
    for i, (_, level, count) in enumerate(days):
        point = divmod(i, 7)
        x, y = xy(*point)
        cells.append(f'<rect class="l{level}" x="{x-7}" y="{y-7}" width="14" height="14" rx="3"/>')
        if count:
            j = times[point]
            s.append(f'@keyframes bite{i}{{0%,{percent(j)}{{opacity:0}}{percent(j+1)},90%{{opacity:1}}98%,100%{{opacity:0}}}}')
            cells.append(f'<rect class="food l0" x="{x-7}" y="{y-7}" width="14" height="14" rx="3" opacity="0" style="animation-name:bite{i}"/>')
    s.extend(['</style>', *cells, '<g class="snake">'])
    for i, color in reversed(list(enumerate(['#5337cb','#6044ed','#505df7','#387af6','#219ddd','#08b8ca','#14cec0','#62debc']))):
        size = 17-i*.85
        s.append(f'<g style="animation-delay:{i*25/length:.4f}s"><rect x="{-size/2:g}" y="{-size/2:g}" width="{size:g}" height="{size:g}" rx="5" fill="{color}"/>')
        if i == 0:
            s.append('<g fill="white"><circle cx="3" cy="-3.5" r="2"/><circle cx="3" cy="3.5" r="2"/></g>')
        s.append('</g>')
    return '\n'.join(s + ['</g>', '</svg>', ''])


def stats_svg(days):
    nums = metrics(days)
    labels = ['Contributions', 'Active days', 'Longest streak']
    dates = f"{days[0][0]:%b %d, %Y} – {days[-1][0]:%b %d, %Y}"
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="198" viewBox="0 0 960 198" role="img" aria-labelledby="stats">',
         f'<title id="stats">{dates} · {nums[0]} contributions, {nums[1]} active days, longest streak of {nums[2]} days</title>',
         '<defs><linearGradient id="bg" x2="1" y2=".35"><stop stop-color="#211c47"/><stop offset=".53" stop-color="#122852"/><stop offset="1" stop-color="#0a3543"/></linearGradient></defs>',
         '<rect width="960" height="198" rx="16" fill="url(#bg)"/>',
         '<path d="M320 32v94M640 32v94M42 146H918" stroke="#bad3ed" stroke-opacity=".25"/>',
         '<g font-family="Arial, Helvetica, sans-serif" text-anchor="middle" fill="#eff6ff">']
    for i, (n, label, color) in enumerate(zip(nums, labels, ['#c6adff','#87bfff','#64ebdb'])):
        x = 160 + i * 320
        s.append(f'<text x="{x}" y="81" font-size="64" font-weight="700" fill="{color}">{n:,}</text>')
        s.append(f'<text x="{x}" y="119" font-size="25" font-weight="600">{label}</text>')
    s.append(f'<text x="480" y="179" font-size="21" fill="#c4d9ed">GitHub · {dates}</text>')
    return '\n'.join(s + ['</g>', '</svg>', ''])


if __name__ == "__main__":
    parser = Calendar()
    with urlopen(Request(URL, headers={"Accept-Language": "en-US"}), timeout=25) as response:
        parser.feed(response.read().decode())
    parser.close()
    days = parser.days()
    print(days[0][0], days[-1][0], metrics(days))
    (ASSETS / "snake.svg").write_text(calendar_svg(days), encoding="utf8")
    (ASSETS / "activity.svg").write_text(stats_svg(days), encoding="utf8")
