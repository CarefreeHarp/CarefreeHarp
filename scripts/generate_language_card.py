"""Generate language and pull request charts for the GitHub profile."""

from collections import Counter
from html import escape
from math import tau
import json
import os
from pathlib import Path
from urllib.parse import urlencode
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


# These public search qualifiers partition the author's pull requests by outcome.
PR_OUTCOMES = (
    ("Merged", "is:merged", ACCENT),
    ("Open", "is:open", "#ffc1aa"),
    ("Closed without merge", "is:closed is:unmerged", "#de4b69"),
)


def collect_pull_requests() -> dict[str, int]:
    counts = {}
    for label, qualifier, _ in PR_OUTCOMES:
        query = f"is:pr is:public author:{USERNAME} {qualifier}"
        params = urlencode({"q": query, "per_page": 1})
        result = get_json(f"https://api.github.com/search/issues?{params}")
        if result["incomplete_results"]:
            raise RuntimeError(f"GitHub returned a partial count for {label}")
        counts[label] = result["total_count"]
    return counts


def render_pull_requests(counts: dict[str, int]) -> str:
    total = sum(counts.values())
    circumference = tau * 47
    offset = 0
    arcs, legend = [], []
    for index, (label, _, color) in enumerate(PR_OUTCOMES):
        count = counts[label]
        if count:
            length = circumference * count / total
            arcs.append(f'<circle r="47" stroke="{color}" '
                        f'stroke-dasharray="{length:.4f} {circumference:.4f}" '
                        f'stroke-dashoffset="{-offset:.4f}"/>')
            offset += length
        y = 89 + 32 * index
        legend.append(f'''  <g transform="translate(151 {y})">
    <circle cx="4" cy="-4" r="3.5" fill="{color}"/>
    <text x="15" class="label">{label}</text>
    <text x="173" class="value">{count}</text>
  </g>''')
    description = ", ".join(f"{counts[label]} {label.lower()}" for label, _, _ in PR_OUTCOMES)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="340" height="200" viewBox="0 0 340 200" role="img" aria-labelledby="title desc">
  <title id="title">Pull Requests</title>
  <desc id="desc">Public pull requests authored by {USERNAME}. {description}.</desc>
  <style>
    text {{ font-family: Arial, Helvetica, sans-serif; }}
    .label {{ fill: #fff0d4; font-size: 11px; font-weight: 600; }}
    .value {{ fill: #ffe1d8; font: 10px monospace; text-anchor: end; }}
  </style>
  {card_frame(340, 200)}
  <text x="15" y="28" fill="#fff0d4" font-size="21" font-weight="700">Pull Requests</text>
  <text x="15" y="43" fill="#ffe1d8" font-size="10.5">Authored across public repositories</text>
  <g transform="translate(77 119) rotate(-90)" fill="none" stroke-width="9">
    <circle r="47" stroke="#792939"/>
    {chr(10).join(arcs)}
  </g>
  <g text-anchor="middle">
    <text x="77" y="121" fill="#fff0d4" font-size="21" font-weight="700">{total}</text>
    <text x="77" y="137" fill="#ffe1d8" font-size="10.5">total PRs</text>
  </g>
{chr(10).join(legend)}
</svg>
'''


def main() -> None:
    repositories = public_repositories()
    languages = render_card(collect_languages(repositories))
    pull_requests = render_pull_requests(collect_pull_requests())
    assets = Path("assets")
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "language-breakdown.svg").write_text(languages, encoding="utf-8")
    (assets / "pull-requests.svg").write_text(pull_requests, encoding="utf-8")


if __name__ == "__main__":
    main()
