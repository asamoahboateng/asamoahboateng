"""Redraw assets/activity.svg and the caption in README.md from GitHub contribution counts."""
import datetime as dt
import json
import os
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = os.environ.get("PROFILE_USER", "asamoahboateng")
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text())
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { weeks { contributionDays { date contributionCount } } } } } }"""


def last_12_months(today):
    start = today.year * 12 + today.month - 12
    return [f"{m // 12}-{m % 12 + 1:02d}" for m in range(start, start + 12)]


def fetch(months, today):
    variables = {"login": USER, "from": f"{months[0]}-01T00:00:00Z", "to": f"{today}T23:59:59Z"}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-activity"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    totals = dict.fromkeys(months, 0)
    for week in data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            if day["date"][:7] in totals:
                totals[day["date"][:7]] += day["contributionCount"]
    return totals


def rect(x, y, w, h, fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


def label(text, center, y, weight, fill, size=16):
    scale = size / GLYPHS["upm"]
    glyphs = [GLYPHS[weight][c] for c in text]
    x = center - sum(g[0] for g in glyphs) * scale / 2
    out = ""
    for advance, path in glyphs:
        out += f'<path transform="translate({x:.2f} {y}) scale({scale:.5f} {-scale:.5f})" fill="{fill}" d="{path}"/>'
        x += advance * scale
    return out


def draw(totals):
    top = max(max(totals.values()), 1)
    body = rect(0, 0, 856, 216, "#F5F6F8") + rect(36, 176, 770, 1, "#1F2A44")
    for i, (month, count) in enumerate(totals.items()):
        x, height = 36 + i * 66, round(count / top * 130)
        y = 176 - height
        if height:
            body += rect(x, y, 44, height, "#D9A21B")
        body += "".join(rect(x, s, 44, 4, "#1F2A44") for s in range(160, y + 5, -16))
        body += label(str(count), x + 22, y - 8, "500", "#1F2A44")
        body += label(MONTHS[int(month[5:]) - 1], x + 22, 200, "400", "#4A5570")
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="856" height="216" viewBox="0 0 856 216">{body}</svg>\n'


def write(totals):
    (ROOT / "assets/activity.svg").write_text(draw(totals))
    readme = ROOT / "README.md"
    caption = f"<sub>{sum(totals.values()):,} contributions in the last 12 months</sub>"
    text, found = re.subn(
        r"(<!-- activity:start -->\n).*?(\n<!-- activity:end -->)",
        lambda m: m[1] + caption + m[2], readme.read_text(), flags=re.S)
    if found != 1:
        raise SystemExit("Activity markers not found in README.md")
    readme.write_text(text)


if __name__ == "__main__":
    today = dt.datetime.now(dt.timezone.utc).date()
    write(fetch(last_12_months(today), today))
