"""Generate language and repository activity charts for the GitHub profile."""

from collections import Counter
from datetime import date
from html import escape
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


USERNAME = "CarefreeHarp"
MAX_LANGUAGES = 12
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
        color = "#ff9973" if index == 0 else "#ff5264"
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
  <rect x="1" y="1" width="338" height="198" rx="5" fill="#490e24" stroke="#bb4055"/>
  <text x="15" y="28" fill="#fff0d4" font-size="21" font-weight="700">Top Languages</text>
  <text x="15" y="43" fill="#ffe1d8" font-size="10.5">Across public repositories</text>
  <text x="324" y="26" text-anchor="end" fill="#f4d486" font-size="10.5">{len(shares)} languages</text>
{chr(10).join(rows)}
</svg>
'''


def quarter_index(day: date) -> int:
    return day.year * 4 + (day.month - 1) // 3


def render_history(repositories: list[dict], today: date) -> str:
    counts = Counter(quarter_index(date.fromisoformat(repo["created_at"][:10])) for repo in repositories)
    latest = quarter_index(today)
    quarters = range(latest - 11, latest + 1)
    peak = max(1, max(counts[q] for q in quarters))
    markers = []
    points = []
    for i, quarter in enumerate(quarters):
        year, quarter_offset = divmod(quarter, 4)
        count = counts[quarter]
        x, y = 32 + 44 * i, 112 - 51 * count / peak
        points.append(f"{x},{y:.1f}")
        markers.append(f'''    <g>
      <title>{year} Q{quarter_offset + 1} · {count} repositories</title>
      <circle cx="{x}" cy="{y:.1f}" r="3.2" fill="#ffd388" stroke="#490e24"/>
      <text x="{x}" y="{y - 8:.1f}" fill="#fff0d4" font-size="12">{count}</text>
      <text x="{x}" y="129" fill="#f5bab6" font-size="10">Q{quarter_offset + 1}</text>
    </g>''')
        if i == 0 or quarter_offset == 0:
            markers.append(f'    <text x="{x}" y="144" fill="#ffdf9a" font-size="11">{year}</text>')

    series = " ".join(points)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="548" height="158" viewBox="0 0 548 158" role="img" aria-labelledby="title desc">
  <title id="title">Public repositories created by quarter</title>
  <desc id="desc">The last twelve quarters, including the current quarter to date. Forks are excluded.</desc>
  <defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#fb4c55" stop-opacity=".66"/><stop offset="1" stop-color="#fb4c55" stop-opacity=".06"/></linearGradient></defs>
  <rect x="1" y="1" width="546" height="156" rx="6" fill="#490e24" stroke="#bb4055"/>
  <g font-family="Arial, Helvetica, sans-serif">
    <text x="19" y="28" font-size="19" font-weight="700" fill="#fff0d4">Public repositories created</text>
    <text x="19" y="42" font-size="10.5" fill="#ffe1d8">By quarter · excluding forks</text>
    <path d="M32 86H516 M32 112H516" stroke="#904050" stroke-width=".75" stroke-dasharray="2 4"/>
    <polygon points="32,112 {series} 516,112" fill="url(#area)"/>
    <polyline points="{series}" fill="none" stroke="#ff8b77" stroke-width="2.5" stroke-linejoin="round"/>
    <g text-anchor="middle">
{chr(10).join(markers)}
    </g>
  </g>
</svg>
'''


def main() -> None:
    repositories = public_repositories()
    languages = render_card(collect_languages(repositories))
    history = render_history(repositories, date.today())
    assets = Path("assets")
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "top-languages.svg").write_text(languages, encoding="utf-8")
    (assets / "repository-history.svg").write_text(history, encoding="utf-8")


if __name__ == "__main__":
    main()
