"""Generate language and commit weekday charts for the GitHub profile."""

from collections import Counter
from datetime import datetime
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


USERNAME = "CarefreeHarp"
MAX_LANGUAGES = 12
# Match the Stats provider's bg_color, border_color and icon_color in the README.
BACKGROUND = "#490e24"
BORDER = "#bb4055"
ACCENT = "#ff846f"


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


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def collect_commit_weekdays() -> Counter:
    params = urlencode({"q": f"author:{USERNAME} is:public", "sort": "author-date",
                        "order": "desc", "per_page": 100})
    result = get_json(f"https://api.github.com/search/commits?{params}")
    if result["incomplete_results"]:
        raise RuntimeError("GitHub returned an incomplete commit search")
    bogota = ZoneInfo("America/Bogota")
    dates = (datetime.fromisoformat(item["commit"]["author"]["date"].replace("Z", "+00:00"))
             for item in result["items"] if not item["repository"]["private"])
    return Counter(date.astimezone(bogota).weekday() for date in dates)


def render_commit_weekdays(counts: Counter) -> str:
    peak = max(counts.values(), default=0) or 1
    bars = []
    for index, day in enumerate(WEEKDAYS):
        count = counts[index]
        x, height = 34 + index * 45, 89 * count / peak
        bars.append(f'''  <g transform="translate({x} 0)">
    <title>{day} · {count} commits</title>
    <rect x="-11" y="{158-height:.2f}" width="22" height="{height:.2f}" rx="3" fill="url(#bar)"/>
    <text class="value" y="{151-height:.2f}">{count}</text>
    <text class="label" y="177">{day}</text>
  </g>''')
    description = ", ".join(f"{day} {counts[i]}" for i, day in enumerate(WEEKDAYS))
    sample = sum(counts.values())
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="340" height="200" viewBox="0 0 340 200" role="img" aria-labelledby="title desc">
  <title id="title">Commits by Weekday</title>
  <desc id="desc">The latest {sample} public commits indexed by GitHub for {USERNAME}, grouped by author date in Bogotá. {description}.</desc>
  <defs><linearGradient id="bar" x2="0" y2="1">
    <stop stop-color="{ACCENT}"/><stop offset="1" stop-color="#c74761"/>
  </linearGradient></defs>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; }}
    .label {{ fill: #fff0d4; font-size: 11px; font-weight: 600; }}
    .value {{ fill: #ffe1d8; font: 10px monospace; }}
  </style>
  {card_frame(340, 200)}
  <text x="15" y="28" fill="#fff0d4" font-size="21" font-weight="700">Commits by Weekday</text>
  <text x="15" y="43" fill="#ffe1d8" font-size="10.5">Last {sample} public commits · Bogotá time</text>
  <path d="M15 99h310M15 129h310" fill="none" stroke="#792939" stroke-dasharray="2 4"/>
  <path d="M15 158h310" stroke="#a13a50"/>
  <g text-anchor="middle">
{chr(10).join(bars)}
  </g>
</svg>
'''


def main() -> None:
    repositories = public_repositories()
    languages = render_card(collect_languages(repositories))
    weekdays = render_commit_weekdays(collect_commit_weekdays())
    assets = Path("assets")
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "language-breakdown.svg").write_text(languages, encoding="utf-8")
    (assets / "commit-weekdays.svg").write_text(weekdays, encoding="utf-8")


if __name__ == "__main__":
    main()
