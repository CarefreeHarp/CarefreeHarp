"""Generate language and repository star charts for the GitHub profile."""

from collections import Counter
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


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


def render_repository_stars(repositories: list[dict]) -> str:
    ranked = sorted(
        (repo for repo in repositories if repo["stargazers_count"] > 0),
        key=lambda repo: (-repo["stargazers_count"], repo["name"].casefold()),
    )[:5]
    # Keep the symbols readable at mobile widths, even if star counts grow.
    peak = ranked[0]["stargazers_count"] if ranked else 0
    unit = max(1, (peak + 7) // 8)
    rows = []
    for index, repo in enumerate(ranked):
        name, count = repo["name"], repo["stargazers_count"]
        label = name if len(name) <= 37 else name[:36] + "…"
        url = f"https://github.com/{USERNAME}/{quote(name, safe='')}"
        y = 63 + 31 * index
        symbols = "".join(
            f'<use href="#star" x="{20 * i}" />' for i in range((count + unit - 1) // unit)
        )
        rows.append(f'''  <a href="{url}" aria-label="{escape(name, quote=True)}, {count} stars">
    <title>{escape(name)} · {count} stars</title>
    <g transform="translate(0 {y})">
      <rect x="14" y="-18" width="482" height="29" fill="transparent"/>
      <path d="M18 11H492" stroke="#792939" stroke-width=".7"/>
      <text x="18" class="name">{escape(label)}</text>
      <svg x="305" y="-14" width="{20 * count / unit:.2f}" height="18" overflow="hidden" fill="{ACCENT}">{symbols}</svg>
      <text x="492" text-anchor="end" class="count">{count}</text>
    </g>
  </a>''')

    height = 54 + max(1, len(ranked)) * 31
    legend = f"1 symbol = {unit} " + ("star" if unit == 1 else "stars")
    if not ranked:
        rows.append('<text x="18" y="64" class="name">No starred repositories yet</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="510" height="{height}" viewBox="0 0 510 {height}" role="img" aria-labelledby="title desc">
  <title id="title">Most-starred repositories</title>
  <desc id="desc">Public repositories owned by {USERNAME}, excluding forks, ranked by GitHub stars. {legend}.</desc>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; }}
    .name {{ fill: #fff0d4; font-size: 14px; }}
    .count {{ fill: #ffe1d8; font: bold 14px monospace; }}
  </style>
  <defs><path id="star" d="m10 1.5 2.5 5.1 5.6.8-4.1 4 1 5.6-5-2.6L5 17l1-5.6-4.1-4 5.6-.8Z"/></defs>
  {card_frame(510, height)}
  <text x="18" y="30" font-size="21" font-weight="700" fill="#fff0d4">Most-starred repositories</text>
  <text x="492" y="28" text-anchor="end" font-size="11" fill="#ffe1d8">{legend}</text>
{chr(10).join(rows)}
</svg>
'''


def main() -> None:
    repositories = public_repositories()
    languages = render_card(collect_languages(repositories))
    stars = render_repository_stars(repositories)
    assets = Path("assets")
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "language-breakdown.svg").write_text(languages, encoding="utf-8")
    (assets / "repository-stars.svg").write_text(stars, encoding="utf-8")


if __name__ == "__main__":
    main()
