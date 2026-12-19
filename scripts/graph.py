"""Writes assets/contributions.svg: a red line chart of your last 30 days of GitHub contributions.

Runs inside GitHub Actions (see .github/workflows/contributions.yml), so the image lives in
your own repo and does not depend on any third-party image service.
"""
import datetime
import json
import math
import os
import sys
import urllib.request

USER = os.environ.get("GH_USER", "omsaiidesaiiii")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT", "assets/contributions.svg")
DAYS = 30
RED = "#FF1A0D"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch():
    now = datetime.datetime.now(datetime.timezone.utc)
    start = (now - datetime.timedelta(days=DAYS + 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    payload = json.dumps({
        "query": QUERY,
        "variables": {"login": USER, "from": start.isoformat(), "to": now.isoformat()},
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=payload,
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    today = now.date()
    series = []
    for i in range(DAYS - 1, -1, -1):
        day = today - datetime.timedelta(days=i)
        series.append((day, days.get(day.isoformat(), 0)))
    return series


def demo():
    today = datetime.date.today()
    vals = [1, 2, 2, 1, 0, 0, 2, 3, 1, 0, 0, 4, 2, 1, 0, 1, 5, 7, 3, 1, 0, 2, 2, 9, 4, 1, 0, 3, 6, 2]
    return [(today - datetime.timedelta(days=DAYS - 1 - i), v) for i, v in enumerate(vals)]


def smooth(pts, lo, hi):
    """Catmull-Rom to cubic bezier, control points clamped so the line never dips below the axis."""
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(hi, max(lo, p1[1] + (p2[1] - p0[1]) / 6)))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(hi, max(lo, p2[1] - (p3[1] - p1[1]) / 6)))
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


def render(series):
    W, H = 880, 300
    L, R, T, B = 56, 28, 56, 44
    cw, ch = W - L - R, H - T - B
    peak = max(max(v for _, v in series), 4)
    ymax = int(math.ceil(peak / 4) * 4)
    n = len(series)

    def X(i):
        return L + cw * i / (n - 1)

    def Y(v):
        return T + ch * (1 - v / ymax)

    pts = [(X(i), Y(v)) for i, (_, v) in enumerate(series)]
    total = sum(v for _, v in series)
    grid, labels = [], []
    for k in range(5):
        v = ymax * k / 4
        y = Y(v)
        grid.append(f'<line x1="{L}" x2="{W - R}" y1="{y:.1f}" y2="{y:.1f}"/>')
        labels.append(f'<text x="{L - 12}" y="{y + 4:.1f}" text-anchor="end">{int(v)}</text>')
    for i in range(0, n, 3):
        grid.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{T}" y2="{T + ch}"/>')
        labels.append(f'<text x="{X(i):.1f}" y="{T + ch + 22}" text-anchor="middle">{series[i][0].day}</text>')
    line = smooth(pts, T, T + ch)
    area = f"{line} L{pts[-1][0]:.1f},{T + ch} L{pts[0][0]:.1f},{T + ch} Z"
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5"/>' for x, y in pts)
    first, last = series[0][0], series[-1][0]
    sub = f"{first.strftime('%d %b')} to {last.strftime('%d %b %Y')}  |  {total} contributions"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Contributions over the last {DAYS} days">
<title>Contributions over the last {DAYS} days</title>
<rect width="{W}" height="{H}" fill="#000"/>
<rect x="0" y="0" width="4" height="{H}" fill="{RED}"/>
<text x="{W / 2}" y="26" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="16" font-weight="700" fill="#fff">My contributions</text>
<text x="{W / 2}" y="44" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="11" fill="#8A8A8A">{sub}</text>
<g stroke="#3A3A3A" stroke-width="1" stroke-dasharray="3 5">{"".join(grid)}</g>
<g font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="11" fill="#8A8A8A">{"".join(labels)}</g>
<path d="{area}" fill="{RED}" fill-opacity="0.18"/>
<path d="{line}" fill="none" stroke="{RED}" stroke-width="2.5" stroke-linejoin="round"/>
<g fill="#fff" stroke="{RED}" stroke-width="1.5">{dots}</g>
</svg>"""


def placeholder():
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 300" width="880" height="300" role="img" aria-label="Contribution graph, waiting for first run">
<rect width="880" height="300" fill="#000"/><rect width="4" height="300" fill="{RED}"/>
<text x="440" y="146" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="18" font-weight="700" fill="#fff">Contribution graph</text>
<text x="440" y="174" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="13" fill="#8A8A8A">Run the "Update contribution graph" workflow once and this fills in.</text>
</svg>"""


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    if "--placeholder" in sys.argv:
        svg = placeholder()
    elif "--demo" in sys.argv:
        svg = render(demo())
    else:
        if not TOKEN:
            raise SystemExit("GITHUB_TOKEN is not set")
        svg = render(fetch())
    with open(OUT, "w") as fh:
        fh.write(svg)
    print("wrote", OUT)
