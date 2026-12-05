from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import urlopen


PUBLIC_CALENDAR = "https://github.com/users/mohakuu/contributions"
WEEKS = 26
BLOCK_HEIGHTS = (2, 14, 29, 47, 68)
# Top, front and right faces, ordered by GitHub's activity levels.
BLOCK_COLORS = (
    ("#302b4d", "#241f3b", "#272340"),
    ("#8273c4", "#574882", "#6253a0"),
    ("#a490f3", "#6b54b9", "#7b62d6"),
    ("#c9aefb", "#875fd1", "#9b77e5"),
    ("#a7f4ea", "#3f9f9d", "#65c5bd"),
)


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in fields.get("class", "").split():
            day = date.fromisoformat(fields["data-date"])
            level = int(fields["data-level"])
            if not 0 <= level < len(BLOCK_HEIGHTS):
                raise ValueError(f"Unexpected contribution level: {level}")
            self.levels[day] = level


def render_block(x, y, level, week):
    top = y - BLOCK_HEIGHTS[level]
    top_color, front_color, right_color = BLOCK_COLORS[level]
    faces = (
        f'<path fill="{front_color}" d="M{x + 9} {top + 8}l21-1v{y - top}l-21 1Z"/>',
        f'<path fill="{right_color}" d="M{x + 21} {top - 1}l9 8v{y - top}l-9-8Z"/>',
        f'<path fill="{top_color}" d="M{x} {top}l21-1 9 8-21 1Z"/>',
    )
    if level == 0:
        return "".join(faces)
    return f'<g class="active" style="--delay:{week * 55}ms">' + "".join(faces) + "</g>"


def render_calendar(levels):
    if not levels:
        raise ValueError("GitHub did not return any public calendar cells")

    last_day = max(levels)
    sunday = last_day - timedelta(days=(last_day.weekday() + 1) % 7)
    first_day = sunday - timedelta(weeks=WEEKS - 1)
    displayed_days = (last_day - first_day).days + 1
    if any(first_day + timedelta(days=offset) not in levels for offset in range(displayed_days)):
        raise ValueError("GitHub returned an incomplete contribution calendar")

    blocks = []
    for weekday in range(7):
        for week in range(WEEKS):
            day = first_day + timedelta(days=week * 7 + weekday)
            if day in levels:
                x = 44 + week * 25 + weekday * 12
                y = 151 - week + weekday * 12
                blocks.append(render_block(x, y, levels[day], week))

    colors = "".join(
        f'<rect x="{613 + index * 19}" y="28" width="13" height="13" rx="3" fill="{color}"/>'
        for index, (color, _, _) in enumerate(BLOCK_COLORS)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="820" height="258" viewBox="0 0 820 258" role="img" aria-labelledby="title description">
  <title id="title">GitHub contributions over 26 weeks</title>
  <desc id="description">{first_day.isoformat()} through {last_day.isoformat()}. Taller and brighter blocks show more activity.</desc>
  <defs>
    <linearGradient id="background" x2="1" y2="1" gradientUnits="objectBoundingBox">
      <stop stop-color="#17152e"/>
      <stop offset="1" stop-color="#221a41"/>
    </linearGradient>
    <linearGradient id="orbit" x2="1" y2="0" gradientUnits="objectBoundingBox">
      <stop stop-color="#a99afa" stop-opacity="0"/>
      <stop offset=".75" stop-color="#a99afa" stop-opacity=".30"/>
      <stop offset="1" stop-color="#a7f4ea" stop-opacity=".08"/>
    </linearGradient>
  </defs>
  <style>
    @media (prefers-reduced-motion: no-preference) {{
      .active {{ animation: glow 720ms ease-out var(--delay) both; }}
      @keyframes glow {{ 35% {{ filter: brightness(1.35); }} }}
    }}
  </style>
  <rect x=".5" y=".5" width="819" height="257" rx="18" fill="url(#background)" stroke="#51456c"/>
  <path d="M36 102c160 30 275-65 458-44 115 13 228 64 295 17M80 116c177 12 278-59 414-53 134 6 194 71 295 26" fill="none" stroke="url(#orbit)"/>
  <g font-family="ui-monospace, SFMono-Regular, Consolas, monospace">
    <text x="33" y="41" font-size="18" font-weight="600" fill="#f3effe">{first_day:%Y.%m} — {last_day:%Y.%m}</text>
    <text x="563" y="40" font-size="15" fill="#c3bbdc">Less</text>
    {colors}
    <text x="716" y="40" font-size="15" fill="#c3bbdc">More</text>
  </g>
  {''.join(blocks)}
</svg>
'''


if __name__ == "__main__":
    calendar = ContributionCalendar()
    with urlopen(PUBLIC_CALENDAR, timeout=30) as response:
        calendar.feed(response.read().decode("utf-8"))
    calendar.close()
    svg = render_calendar(calendar.levels)
    Path("assets/contributions.svg").write_text(svg, encoding="utf-8")
