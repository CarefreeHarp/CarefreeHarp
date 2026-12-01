"""Generate language and contribution charts for the GitHub profile."""

from collections import Counter
from datetime import date, datetime, timedelta
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


USERNAME = "CarefreeHarp"
MAX_LANGUAGES = 12
WEEKS = 26
# Match the Stats provider's bg_color, border_color and icon_color in the README.
BACKGROUND = "#490e24"
BORDER = "#bb4055"
ACCENT = "#ff846f"
HEAT = ("#642137", "#923149", "#ba435a", "#e15d6d", ACCENT)


def card_frame(width: int, height: int) -> str:
    return (f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="5" '
            f'fill="{BACKGROUND}" stroke="{BORDER}"/>')



API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "CarefreeHarp-profile-readme",
}
if token := os.environ.get("GITHUB_TOKEN"):
    API_HEADERS["Authorization"] = f"Bearer {token}"


def get_json(url: str):
    request = Request(url, headers=API_HEADERS)
    with urlopen(request) as response:  # nosec B310 - GitHub API URL is fixed by this script
        return json.load(response)


def public_repositories() -> list[dict]:
    repositories = []
    page = 1
    while True:
        batch = get_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner&page={page}"
        )
        repositories.extend(repo for repo in batch if not repo["fork"] and not repo["private"])
        if len(batch) < 100:
            return repositories
        page += 1


def collect_languages(repositories) -> Counter:
    totals = Counter()
    for repository in repositories:
        if repository["archived"]:
            continue
        for language, size in get_json(repository["languages_url"]).items():
            totals[language] += size
    return totals


def render_card(totals: Counter) -> str:
    total_size = sum(totals.values()) or 1
    shares = [(name, size * 100 / total_size) for name, size in totals.most_common(MAX_LANGUAGES)]
    return render_chart(shares)


def render_chart(shares: list[tuple[str, float]]) -> str:
    rows_per_column = 6
    peak = max((share for _, share in shares), default=0) or 1
    rows = []
    for index, (name, share) in enumerate(shares):
        column, row = divmod(index, rows_per_column)
        x, y = 15 + 162 * column, 64 + 23 * row
        # Both columns use the same scale. Labels show the share of all language bytes.
        bar_width = 147 * share / peak
        color = ACCENT
        fit = ' textLength="104" lengthAdjust="spacingAndGlyphs"' if len(name) > 15 else ""
        rows.append(f'''  <g transform="translate({x} {y})">
    <title>{escape(name)} · {share:.1f}%</title>
    <text class="label" y="0"{fit}>{escape(name)}</text>
    <text class="value" x="147" y="0">{share:.1f}%</text>
    <rect y="5" width="147" height="4" rx="2" fill="#792939"/>
    <rect class="bar" y="5" width="{bar_width:.2f}" height="4" rx="2" fill="{color}"/>
  </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="340" height="200" viewBox="0 0 340 200" role="img" aria-labelledby="title description">
  <title id="title">Top Languages</title>
  <desc id="description">Languages used across {USERNAME}'s public, non-forked repositories, ranked by bytes.</desc>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; }}
    .label {{ fill: #fff0d4; font-size: 11px; font-weight: 600; }}
    .value {{ fill: #ffe1d8; font: 10px monospace; text-anchor: end; }}
    @media (prefers-reduced-motion: no-preference) {{
      .bar {{ animation: reveal .8s ease-out both; }}
      @keyframes reveal {{ from {{ transform: scaleX(.85); }} to {{ transform: scaleX(1); }} }}
    }}
  </style>
  {card_frame(340, 200)}
  <text x="15" y="28" fill="#fff0d4" font-size="21" font-weight="700">Top Languages</text>
  <text x="15" y="43" fill="#ffe1d8" font-size="10.5">Across public repositories</text>
  <text x="324" y="26" text-anchor="end" fill="{ACCENT}" font-size="10.5">{len(shares)} languages</text>
{chr(10).join(rows)}
</svg>
'''


class ContributionDays(HTMLParser):
    """Read the same daily intensity levels shown on GitHub's public profile."""

    def __init__(self):
        super().__init__()
        self.levels: dict[date, int] = {}

    def handle_starttag(self, tag, attrs):
        if tag != "td":
            return
        cell = dict(attrs)
        if "data-date" in cell and "data-level" in cell:
            level = int(cell["data-level"])
            if not 0 <= level < len(HEAT):
                raise ValueError(f"Unknown GitHub contribution level {level}")
            self.levels[date.fromisoformat(cell["data-date"])] = level


def first_sunday(end: date) -> date:
    return end - timedelta(days=(end.weekday() + 1) % 7, weeks=WEEKS - 1)


def collect_contributions(end: date) -> dict[date, int]:
    start = first_sunday(end)
    parser = ContributionDays()
    for year in range(start.year, end.year + 1):
        url = (f"https://github.com/users/{USERNAME}/contributions"
               f"?from={max(start, date(year, 1, 1))}&to={min(end, date(year, 12, 31))}")
        request = Request(url, headers={"User-Agent": API_HEADERS["User-Agent"]})
        with urlopen(request, timeout=30) as response:
            parser.feed(response.read().decode("utf-8"))
    parser.close()
    return parser.levels


def render_calendar(levels: dict[date, int], end: date) -> str:
    start = first_sunday(end)
    days = []
    months = []
    last_label = -3
    for week in range(WEEKS):
        sunday = start + timedelta(weeks=week)
        x = 52 + 19 * week
        if week == 0 or sunday.day <= 7 and week - last_label >= 3:
            months.append(f'<text x="{x}" y="57">{sunday:%b}</text>')
            last_label = week
        for weekday in range(7):
            day = sunday + timedelta(days=weekday)
            if day > end:
                break
            # Reject incomplete source data instead of drawing missing days as inactive.
            level = levels[day]
            days.append(f'<rect x="{x}" y="{64 + 15 * weekday}" width="15" height="12" '
                        f'rx="2" fill="{HEAT[level]}"><title>{day} · contribution level '
                        f'{level} of 4</title></rect>')

    legend = [f'<rect x="{398 + 15 * i}" y="176" width="12" height="10" rx="2" fill="{color}"/>'
              for i, color in enumerate(HEAT)]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="560" height="199" viewBox="0 0 560 199" role="img" aria-labelledby="title desc">
  <title id="title">Contribution calendar</title>
  <desc id="desc">Daily GitHub contribution intensity from {start} through {end}. Brighter cells indicate more activity.</desc>
  {card_frame(560, 199)}
  <g font-family="Arial, Helvetica, sans-serif" fill="#ffe1d8">
    <text x="18" y="29" font-size="21" font-weight="700" fill="#fff0d4">Contribution calendar</text>
    <g font-size="11">
      {chr(10).join(months)}
      <text x="18" y="89">Mon</text><text x="18" y="119">Wed</text><text x="18" y="149">Fri</text>
    </g>
    {chr(10).join(days)}
    <text x="18" y="185" font-size="11">{start:%b %Y} – {end:%b %Y}</text>
    <text x="362" y="185" font-size="11">Less</text>
    {chr(10).join(legend)}
    <text x="478" y="185" font-size="11">More</text>
  </g>
</svg>
'''


def main() -> None:
    repositories = public_repositories()
    languages = render_card(collect_languages(repositories))
    today = datetime.now(ZoneInfo("America/Bogota")).date()
    calendar = render_calendar(collect_contributions(today), today)
    assets = Path("assets")
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "language-breakdown.svg").write_text(languages, encoding="utf-8")
    (assets / "contribution-calendar.svg").write_text(calendar, encoding="utf-8")


if __name__ == "__main__":
    main()
