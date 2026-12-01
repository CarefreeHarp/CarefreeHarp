"""Generate a GitHub profile language card from public repository language data."""

from collections import Counter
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


def collect_languages() -> Counter:
    repositories = get_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner"
    )
    totals = Counter()
    for repository in repositories:
        if repository["fork"] or repository["archived"]:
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
        color = "#ff686d" if index == 0 else "#df4659"
        fit = ' textLength="104" lengthAdjust="spacingAndGlyphs"' if len(name) > 15 else ""
        rows.append(f'''  <g transform="translate({x} {y})">
    <title>{escape(name)} · {share:.1f}%</title>
    <text class="label" y="0"{fit}>{escape(name)}</text>
    <text class="value" x="147" y="0">{share:.1f}%</text>
    <rect y="5" width="147" height="3" rx="1.5" fill="#52313b"/>
    <rect class="bar" y="5" width="{bar_width:.2f}" height="3" rx="1.5" fill="{color}"/>
  </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="340" height="200" viewBox="0 0 340 200" role="img" aria-labelledby="title description">
  <title id="title">Top Languages</title>
  <desc id="description">Languages used across {USERNAME}'s public, non-forked repositories, ranked by bytes.</desc>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; }}
    .label {{ fill: #fff1df; font-size: 11px; font-weight: 600; }}
    .value {{ fill: #ecd9d6; font: 10px monospace; text-anchor: end; }}
    @media (prefers-reduced-motion: no-preference) {{
      .bar {{ animation: reveal .8s ease-out both; }}
      @keyframes reveal {{ from {{ transform: scaleX(.85); }} to {{ transform: scaleX(1); }} }}
    }}
  </style>
  <rect x="1" y="1" width="338" height="198" rx="5" fill="#27141d" stroke="#733045"/>
  <text x="15" y="28" fill="#fff1df" font-size="21" font-weight="700">Top Languages</text>
  <text x="15" y="43" fill="#ecd9d6" font-size="10.5">Across public repositories</text>
  <text x="324" y="26" text-anchor="end" fill="#f4d486" font-size="10.5">{len(shares)} languages</text>
{chr(10).join(rows)}
</svg>
'''


def main() -> None:
    output = Path("assets/top-languages.svg")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_card(collect_languages()), encoding="utf-8")


if __name__ == "__main__":
    main()
