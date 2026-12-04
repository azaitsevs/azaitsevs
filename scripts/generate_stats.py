"""Auto-generate crisp Synthwave GitHub Stats & Most Used Languages SVG cards
straight from the official GitHub REST API (zero dependency on flaky third-party Vercel servers).
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "azaitsevs")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

LANG_COLORS = {
    "Python": "#38bdf8",
    "PowerShell": "#c084fc",
    "HTML": "#fb923c",
    "CSS": "#f472b6",
    "JavaScript": "#fde047",
    "TypeScript": "#60a5fa",
    "Kotlin": "#a78bfa",
    "Java": "#fb7185",
    "C#": "#34d399",
    "C++": "#f43f5e",
    "Inno Setup": "#ffe37d",
    "Batchfile": "#34d399",
    "Shell": "#4ade80",
}
FALLBACK_COLORS = ["#38bdf8", "#f472b6", "#ffe37d", "#34d399", "#c084fc", "#fb923c"]


def api_get(path: str):
    url = f"https://api.github.com{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-stats",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_metrics(username: str) -> dict:
    user = api_get(f"/users/{username}")
    repos = api_get(f"/users/{username}/repos?per_page=100&type=owner")

    total_stars = sum(int(r.get("stargazers_count") or 0) for r in repos)
    total_forks = sum(int(r.get("forks_count") or 0) for r in repos)
    public_repos = int(user.get("public_repos") or len(repos))
    followers = int(user.get("followers") or 0)

    lang_bytes: dict[str, int] = {}
    total_commits = 0
    total_releases = 0

    for repo in repos:
        rname = repo.get("name")
        if not rname or repo.get("fork"):
            continue
        try:
            langs = api_get(f"/repos/{username}/{rname}/languages")
            for k, v in langs.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            pass
        try:
            commits = api_get(f"/repos/{username}/{rname}/commits?per_page=100")
            if isinstance(commits, list):
                total_commits += len(commits)
        except Exception:
            pass
        try:
            rels = api_get(f"/repos/{username}/{rname}/releases?per_page=30")
            if isinstance(rels, list):
                total_releases += len(rels)
        except Exception:
            pass

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "username": username,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "followers": followers,
        "total_commits": total_commits,
        "total_releases": total_releases,
        "languages": sorted_langs,
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def render_stats_svg(m: dict) -> str:
    uname = escape(m["username"])
    rows = [
        ("Public Repositories", str(m["public_repos"]), "#ffe37d"),
        ("Total Stars Earned", str(m["total_stars"]), "#ff7aa2"),
        ("Total Commits", str(m["total_commits"]), "#7dd3fc"),
        ("Published Releases", str(m["total_releases"]), "#34d399"),
        ("Followers", str(m["followers"]), "#c4b5fd"),
    ]
    rows_svg = []
    y = 74
    for label, val, dot in rows:
        rows_svg.append(
            f'  <circle cx="28" cy="{y}" r="4" fill="{dot}" />\n'
            f'  <text x="42" y="{y}" dominant-baseline="central" font-family="Manrope, \'Segoe UI\', sans-serif" '
            f'font-size="13.5" font-weight="600" fill="#f3ecff" fill-opacity="0.90">{escape(label)}</text>\n'
            f'  <text x="412" y="{y}" text-anchor="end" dominant-baseline="central" '
            f'font-family="JetBrains Mono, ui-monospace, monospace" font-size="14" font-weight="700" '
            f'fill="#ffffff">{escape(val)}</text>'
        )
        y += 25

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="202" viewBox="0 0 440 202" role="img" aria-label="{uname} GitHub Stats">
  <defs>
    <linearGradient id="st-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1b1038" />
      <stop offset="55%" stop-color="#4b2060" />
      <stop offset="100%" stop-color="#7c2f6e" />
    </linearGradient>
    <linearGradient id="st-bar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffe37d" />
      <stop offset="55%" stop-color="#ff7aa2" />
      <stop offset="100%" stop-color="#7dd3fc" />
    </linearGradient>
  </defs>
  <rect x="0.75" y="0.75" width="438.5" height="200.5" rx="16" fill="url(#st-bg)" stroke="#7dd3fc" stroke-opacity="0.32" stroke-width="1.2" />
  <rect x="24" y="48" width="392" height="1.5" rx="0.75" fill="url(#st-bar)" fill-opacity="0.65" />
  <text x="24" y="30" dominant-baseline="central" font-family="Outfit, 'Segoe UI', sans-serif" font-size="18" font-weight="700" fill="#ffe37d">{uname}'s GitHub Stats</text>
  <text x="416" y="30" text-anchor="end" dominant-baseline="central" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10.5" fill="#d8ccf2" fill-opacity="0.75">LIVE</text>
{chr(10).join(rows_svg)}
</svg>
"""


def render_langs_svg(m: dict) -> str:
    langs = m["languages"][:6]
    total = sum(v for _, v in langs) or 1

    # Progress bar segments
    bar_x = 24.0
    bar_w = 392.0
    segs_svg = []
    cur_x = bar_x
    for idx, (name, cnt) in enumerate(langs):
        frac = cnt / total
        seg_w = max(4.0, bar_w * frac) if idx < len(langs) - 1 else max(0.0, bar_x + bar_w - cur_x)
        if cur_x + seg_w > bar_x + bar_w:
            seg_w = max(0.0, bar_x + bar_w - cur_x)
        col = LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
        segs_svg.append(f'    <rect x="{cur_x:.1f}" y="66" width="{seg_w:.1f}" height="10" fill="{col}" />')
        cur_x += seg_w

    # Two-column legend
    legend_svg = []
    for idx, (name, cnt) in enumerate(langs):
        pct = (cnt / total) * 100.0
        col = LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
        col_idx = idx % 2
        row_idx = idx // 2
        cx = 28 + col_idx * 200
        cy = 104 + row_idx * 30
        legend_svg.append(
            f'  <circle cx="{cx}" cy="{cy}" r="5" fill="{col}" />\n'
            f'  <text x="{cx + 13}" y="{cy}" dominant-baseline="central" font-family="Manrope, \'Segoe UI\', sans-serif" '
            f'font-size="13.5" font-weight="600" fill="#ffffff">{escape(name)}</text>\n'
            f'  <text x="{cx + 186}" y="{cy}" text-anchor="end" dominant-baseline="central" '
            f'font-family="JetBrains Mono, ui-monospace, monospace" font-size="12.5" font-weight="700" '
            f'fill="#ffe37d">{pct:.1f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="202" viewBox="0 0 440 202" role="img" aria-label="Most Used Languages">
  <defs>
    <linearGradient id="lg-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#6b2762" />
      <stop offset="55%" stop-color="#a84972" />
      <stop offset="100%" stop-color="#df7a70" />
    </linearGradient>
    <clipPath id="bar-clip">
      <rect x="24" y="66" width="392" height="10" rx="5" />
    </clipPath>
  </defs>
  <rect x="0.75" y="0.75" width="438.5" height="200.5" rx="16" fill="url(#lg-bg)" stroke="#fff3b0" stroke-opacity="0.34" stroke-width="1.2" />
  <text x="24" y="30" dominant-baseline="central" font-family="Outfit, 'Segoe UI', sans-serif" font-size="18" font-weight="700" fill="#7dd3fc">Most Used Languages</text>
  <text x="416" y="30" text-anchor="end" dominant-baseline="central" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10.5" fill="#fff3b0" fill-opacity="0.85">{escape(m["updated_utc"])}</text>
  <rect x="24" y="66" width="392" height="10" rx="5" fill="#1b1038" fill-opacity="0.45" />
  <g clip-path="url(#bar-clip)">
{chr(10).join(segs_svg)}
  </g>
{chr(10).join(legend_svg)}
</svg>
"""


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    metrics = fetch_github_metrics(USERNAME)
    (ASSETS / "stats-card.svg").write_text(render_stats_svg(metrics), encoding="utf-8")
    (ASSETS / "langs-card.svg").write_text(render_langs_svg(metrics), encoding="utf-8")
    print(f"GENERATED stats-card.svg & langs-card.svg for {USERNAME}: {metrics}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
