#!/usr/bin/env python3
"""Redraw profile/city-3d.svg and profile/fish.svg from real GitHub data.

Stdlib only. Uses the GraphQL API when GITHUB_TOKEN is set (the daily
GitHub Action provides one), otherwise falls back to the public
contribution calendar page. Usage:
  python3 scripts/update_profile.py [username] [out_dir]
"""
import datetime
import html
import json
import math
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USERNAME = sys.argv[1] if len(sys.argv) > 1 else "Henilll"
OUT = sys.argv[2] if len(sys.argv) > 2 else ROOT
TOKEN = os.environ.get("GITHUB_TOKEN", "")

ACCENT = "#34d399"
try:
    with open(os.path.join(ROOT, "profile.json")) as f:
        ACCENT = json.load(f).get("accent", ACCENT)
except Exception:
    pass

INK, INK2, TEXT, MUTED, LINE = "#0d1117", "#151a21", "#f2f4f6", "#9aa4b2", "#262e38"
FONT = "'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', monospace"
GREENS = ["#161b22", "#166534", "#16a34a", "#22c55e", "#4ade80"]
W = 880


def esc(s):
    return html.escape(str(s), quote=True)


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    req.add_header("User-Agent", "profile-city-fish")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def fetch_graphql():
    query = """
    query($login:String!) {
      user(login:$login) {
        followers { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    body = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode()
    data = json.loads(http("https://api.github.com/graphql", data=body,
                           headers={"Content-Type": "application/json"}))
    user = data["data"]["user"]
    coll = user["contributionsCollection"]
    days = []
    for week in coll["contributionCalendar"]["weeks"]:
        for d in week["contributionDays"]:
            days.append((d["date"], d["contributionCount"]))
    stats = {
        "total": coll["contributionCalendar"]["totalContributions"],
        "commits": coll["totalCommitContributions"],
        "prs": coll["totalPullRequestContributions"],
        "followers": user["followers"]["totalCount"],
    }
    return days, stats


def fetch_public_calendar():
    page = http(f"https://github.com/users/{USERNAME}/contributions")
    counts = {}
    for m in re.finditer(r'for="(contribution-day-component-[^"]+)"[^>]*>([^<]+)</tool-tip>', page):
        text = m.group(2).strip()
        num = re.match(r"([\d,]+) contribution", text)
        counts[m.group(1)] = int(num.group(1).replace(",", "")) if num else 0
    days = []
    for m in re.finditer(r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-[^"]+)"', page):
        days.append((m.group(1), counts.get(m.group(2), 0)))
    if not days:  # attribute order fallback
        for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', page):
            days.append((m.group(1), int(m.group(2))))
    days = sorted(set(days))
    return days, {"total": sum(c for _, c in days)}


def fetch_repos():
    repos, page = [], 1
    while True:
        batch = json.loads(http(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}&type=owner"))
        if not batch:
            break
        repos.extend(batch)
        page += 1
        if len(batch) < 100:
            break
    pub = [r for r in repos if not r.get("private")]
    langs = {}
    for r in pub:
        if r.get("language"):
            langs[r["language"]] = langs.get(r["language"], 0) + 1
    return {
        "public_repos": len(pub),
        "stars": sum(r["stargazers_count"] for r in pub),
        "forks": sum(r["forks_count"] for r in pub),
        "languages": sorted(langs.items(), key=lambda kv: -kv[1])[:4],
    }


def level(count):
    if count <= 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 9:
        return 3
    return 4


def streaks(days):
    best = run = 0
    for _, c in days:
        run = run + 1 if c > 0 else 0
        best = max(best, run)
    return best


def panel(w, h):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img"><defs>'
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{INK2}"/><stop offset="1" stop-color="{INK}"/>'
        f"</linearGradient></defs>"
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="16" '
        f'fill="url(#bg)" stroke="{LINE}"/>'
    )


def weeks_grid(days):
    """Return list of weeks; each week is 7 (date,count) or None, Sun first."""
    if not days:
        return []
    first = datetime.date.fromisoformat(days[0][0])
    start = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
    by_date = dict(days)
    weeks, cur = [], start
    last = datetime.date.fromisoformat(days[-1][0])
    while cur <= last:
        week = []
        for i in range(7):
            d = cur + datetime.timedelta(days=i)
            key = d.isoformat()
            week.append((key, by_date[key]) if key in by_date else None)
        weeks.append(week)
        cur += datetime.timedelta(days=7)
    return weeks


def city_svg(days, stats):
    """Isometric 3D city: one building per day on a raised platform.

    Weeks run along one iso axis, weekdays along the other. Painter order
    (back to front) gives real occlusion, so it reads as a city block,
    not a bar chart. Stats sit in a full-width strip below the platform.
    """
    h = 676
    weeks = weeks_grid(days)
    s = [panel(W, h)]
    s.append(
        f'<text x="40" y="48" font-family="{MONO}" font-size="13" letter-spacing="3" '
        f'fill="{ACCENT}">CONTRIBUTION CITY</text>'
        f'<text x="40" y="76" font-family="{FONT}" font-size="15" fill="{MUTED}">'
        f'One building per day, last 12 months. Taller means more contributions.</text>'
        f'<text x="{W-40}" y="60" text-anchor="end" font-family="{MONO}" '
        f'font-size="12" fill="{MUTED}">{stats.get("total", 0)} contributions'
        f' - {streaks(days)} day best streak</text>'
    )
    s.append(
        "<style>.b{animation:rise .55s ease-out both}"
        "@keyframes rise{from{opacity:0;transform:translateY(14px)}"
        "to{opacity:1;transform:translateY(0)}}</style>"
    )

    # iso axes: u = one week, v = one weekday
    ux, uy = 13.6, 5.1
    vx, vy = -13.6, 5.1
    ox, oy = 134, 238  # centre of week 0, Sunday

    def centre(w, d):
        return ox + w * ux + d * vx, oy + w * uy + d * vy

    def pt(w, d):
        x, y = centre(w, d)
        return f"{x:.1f},{y:.1f}"

    nw = max(1, len(weeks))
    # raised platform with a visible side skirt
    corners = [pt(-1.3, -1.3), pt(nw + 0.3, -1.3), pt(nw + 0.3, 7.3), pt(-1.3, 7.3)]
    skirt = []
    for c in corners[1:3] + [corners[2], corners[3]]:
        x, y = c.split(",")
        skirt.append(f"{x},{float(y) + 12:.1f}")
    s.append(
        f'<polygon points="{corners[3]} {corners[2]} {skirt[2]} {skirt[3]}" fill="#0a0f14"/>'
        f'<polygon points="{corners[1]} {corners[2]} {skirt[1]} {skirt[0]}" fill="#0d1319"/>'
        f'<polygon points="{" ".join(corners)}" fill="#10161e" stroke="{LINE}"/>'
    )
    # streets: along weekdays every 4 weeks, and between weekday rows
    for w in range(0, nw, 4):
        x1, y1 = centre(w - 0.5, -1.1)
        x2, y2 = centre(w - 0.5, 7.1)
        s.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="#1b2430" stroke-width="2.4"/>')
    for d in range(8):
        x1, y1 = centre(-1.1, d - 0.5)
        x2, y2 = centre(nw + 0.1, d - 0.5)
        s.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="#161e28" stroke-width="1.4"/>')

    # face shades per level: (left in shadow, right lit, roof brightest)
    # strong contrast is what makes each box read as 3D at small sizes
    shades = {
        1: ("#052e16", "#14532d", "#4ade80"),
        2: ("#14532d", "#166534", "#86efac"),
        3: ("#166534", "#16a34a", "#bbf7d0"),
        4: ("#15803d", "#22c55e", "#dcfce7"),
    }
    cells = []
    for wi, week in enumerate(weeks):
        for d, cell in enumerate(week):
            if cell is not None:
                cells.append((wi + d, wi, d, cell))
    cells.sort()
    for _, wi, d, (date, count) in cells:
        cx, cy = centre(wi, d)
        # footprint diamond corners N E S W
        n = (cx, cy - uy)
        e = (cx + ux, cy)
        sth = (cx, cy + uy)
        wst = (cx - ux, cy)
        if count == 0:
            s.append(
                f'<polygon points="{n[0]:.1f},{n[1]:.1f} {e[0]:.1f},{e[1]:.1f} '
                f'{sth[0]:.1f},{sth[1]:.1f} {wst[0]:.1f},{wst[1]:.1f}" '
                f'fill="#131a22" stroke="#1e2833" stroke-width="0.6"/>'
            )
            continue
        # footprint shrunk to 76% of the tile so streets show between
        # buildings; without the gap the dense months merge into one mass
        fx, fy_ = ux * 0.76, uy * 0.76
        n = (cx, cy - fy_)
        e = (cx + fx, cy)
        sth = (cx, cy + fy_)
        wst = (cx - fx, cy)
        bh = min(128, 8 + (count ** 0.55) * 16)
        left, right, top = shades[level(count)]
        tn = (n[0], n[1] - bh)
        te = (e[0], e[1] - bh)
        ts = (sth[0], sth[1] - bh)
        tw = (wst[0], wst[1] - bh)
        delay = (wi + d) * 0.022
        # ground shadow cast to the lower right, longer for taller towers
        sh = min(16, 4 + bh * 0.12)
        shadow = (
            f'<polygon points="{wst[0]+sh:.1f},{wst[1]+sh*0.45:.1f} '
            f'{sth[0]+sh:.1f},{sth[1]+sh*0.45:.1f} {e[0]+sh:.1f},{e[1]+sh*0.45:.1f} '
            f'{n[0]+sh:.1f},{n[1]+sh*0.45:.1f}" fill="#000000" opacity="0.4"/>'
        )
        windows = ""
        if bh > 34:
            seed = sum(ord(ch) for ch in date)
            rows = 5 if bh > 72 else 3
            for k in range(rows):
                wy = cy + 2 - bh + 10 + k * ((bh - 18) / rows)
                if (seed >> k) & 1:
                    windows += (f'<circle cx="{cx - 5.0:.1f}" cy="{wy:.1f}" r="1.3" '
                                f'fill="#fef9c3" opacity="0.9"/>')
                if (seed >> (k + 3)) & 1:
                    windows += (f'<circle cx="{cx + 5.0:.1f}" cy="{wy + 4:.1f}" r="1.3" '
                                f'fill="#fef9c3" opacity="0.75"/>')
        # roof inset + antenna on the tallest towers
        rx, ry = fx * 0.52, fy_ * 0.52
        roof = (
            f'<polygon points="{cx:.1f},{cy-bh-ry:.1f} {cx+rx:.1f},{cy-bh:.1f} '
            f'{cx:.1f},{cy-bh+ry:.1f} {cx-rx:.1f},{cy-bh:.1f}" '
            f'fill="{right}" opacity="0.85"/>'
        )
        antenna = ""
        if count >= 14:
            antenna = (
                f'<line x1="{cx:.1f}" y1="{cy-bh:.1f}" x2="{cx:.1f}" '
                f'y2="{cy-bh-13:.1f}" stroke="{MUTED}" stroke-width="1.3"/>'
                f'<circle cx="{cx:.1f}" cy="{cy-bh-15:.1f}" r="2.1" fill="#f87171">'
                f'<animate attributeName="opacity" values="1;0.15;1" dur="1.6s" '
                f'begin="{(wi % 5) * 0.3:.1f}s" repeatCount="indefinite"/></circle>'
            )
        s.append(
            f'<g class="b" style="animation-delay:{delay:.2f}s">'
            f"{shadow}"
            f'<polygon points="{wst[0]:.1f},{wst[1]:.1f} {sth[0]:.1f},{sth[1]:.1f} '
            f'{ts[0]:.1f},{ts[1]:.1f} {tw[0]:.1f},{tw[1]:.1f}" fill="{left}"/>'
            f'<polygon points="{sth[0]:.1f},{sth[1]:.1f} {e[0]:.1f},{e[1]:.1f} '
            f'{te[0]:.1f},{te[1]:.1f} {ts[0]:.1f},{ts[1]:.1f}" fill="{right}"/>'
            f'<polygon points="{tn[0]:.1f},{tn[1]:.1f} {te[0]:.1f},{te[1]:.1f} '
            f'{ts[0]:.1f},{ts[1]:.1f} {tw[0]:.1f},{tw[1]:.1f}" fill="{top}" '
            f'stroke="#ffffff" stroke-opacity="0.28" stroke-width="0.7"/>'
            f"{roof}{windows}{antenna}"
            f"<title>{esc(date)}: {count} contributions</title></g>"
        )
    # light wave across the city
    s.append(
        f'<rect x="-90" y="90" width="90" height="470" fill="{ACCENT}" opacity="0.06">'
        f'<animate attributeName="x" values="-90;880" dur="8s" repeatCount="indefinite"/></rect>'
    )
    # month labels along the front edge
    seen = set()
    for wi, week in enumerate(weeks):
        for cell in week:
            if cell:
                dt = datetime.date.fromisoformat(cell[0])
                if dt.day <= 7 and (dt.year, dt.month) not in seen:
                    seen.add((dt.year, dt.month))
                    x, _ = centre(wi, 6)
                    s.append(
                        f'<text x="{x:.0f}" y="566" text-anchor="middle" '
                        f'font-family="{MONO}" font-size="10.5" fill="{MUTED}">'
                        f'{dt.strftime("%b")}</text>')
                break
    # stats strip, full width
    active = sum(1 for _, c in days if c > 0)
    boxes = [
        (stats.get("total", 0), "contributions"),
        (stats.get("commits", active), "commits" if "commits" in stats else "active days"),
        (stats.get("prs", streaks(days)), "pull requests" if "prs" in stats else "best streak"),
        (stats.get("public_repos", 0), "public repos"),
        (stats.get("stars", 0), "stars earned"),
        (stats.get("forks", 0), "forks"),
    ]
    bw, gap, sy = 128, 6.4, 580
    for i, (value, label) in enumerate(boxes):
        x = 40 + i * (bw + gap)
        s.append(
            f'<rect x="{x:.0f}" y="{sy}" width="{bw}" height="56" rx="10" '
            f'fill="#0a0e13" stroke="{LINE}"/>'
            f'<text x="{x + 14:.0f}" y="{sy + 28}" font-family="{FONT}" font-size="23" '
            f'font-weight="700" fill="{TEXT}">{value}</text>'
            f'<text x="{x + 14:.0f}" y="{sy + 46}" font-family="{MONO}" font-size="10" '
            f'fill="{MUTED}">{esc(label.upper())}</text>'
        )
    langs = stats.get("languages", [])
    if langs:
        text = "   ·   ".join(f"{name} {n}" for name, n in langs)
        s.append(
            f'<text x="40" y="{sy + 76}" font-family="{MONO}" font-size="11.5" '
            f'fill="{MUTED}">TOP LANGUAGES   <tspan fill="{TEXT}">{esc(text)}</tspan></text>'
        )
    s.append("</svg>")
    return "".join(s)


def fish_svg(days):
    h = 330
    weeks = weeks_grid(days)
    s = [panel(W, h)]
    s.append(
        f'<defs><linearGradient id="water" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#0c1712"/><stop offset="1" stop-color="#0a0e13"/>'
        f"</linearGradient></defs>"
        f'<rect x="24" y="70" width="{W-48}" height="224" rx="14" fill="url(#water)" stroke="{LINE}"/>'
        f'<text x="40" y="46" font-family="{MONO}" font-size="13" letter-spacing="3" '
        f'fill="{ACCENT}">FISH TANK</text>'
        f'<text x="{W-40}" y="46" text-anchor="end" font-family="{FONT}" font-size="13" '
        f'fill="{MUTED}">green = contribution day, dot = empty day food</text>'
    )
    x0, step, cell = 52, 14.55, 11
    y0, rstep = 92, 27
    empties = []
    for wi, week in enumerate(weeks):
        for r, c in enumerate(week):
            if c is None:
                continue
            date, count = c
            x, y = x0 + wi * step, y0 + r * rstep
            if count > 0:
                s.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                         f'fill="{GREENS[level(count)]}"><title>{esc(date)}: {count}</title></rect>')
            else:
                empties.append((x + cell / 2, y + cell / 2))
                s.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                         f'fill="none" stroke="{LINE}" stroke-width="0.7" opacity="0.6"/>')
    # route: one empty cell every other week, following a smooth wave
    # so the fish swims across the tank instead of zigzagging in place
    route = []
    for wi, week in enumerate(weeks):
        if wi % 2:
            continue
        target_row = 3 + 2.4 * math.sin(wi / 5.5)
        candidates = []
        for r, c in enumerate(week):
            if c is not None and c[1] == 0:
                candidates.append((abs(r - target_row),
                                     x0 + wi * step + cell / 2,
                                     y0 + r * rstep + cell / 2))
        if candidates:
            _, cx, cy = min(candidates)
            route.append((cx, cy))
    dur = 30
    eaten = set(route)
    for (cx, cy) in empties:
        if (cx, cy) in eaten:
            idx = route.index((cx, cy))
            t = idx / max(1, len(route) - 1)
            s.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.6" fill="{ACCENT}" opacity="0.95">'
                f'<animate attributeName="opacity" values="0.95;0.95;0;0;0.95" '
                f'keyTimes="0;{t:.3f};{min(1, t+0.012):.3f};0.985;1" dur="{dur}s" '
                f'repeatCount="indefinite"/></circle>'
            )
        else:
            s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="{ACCENT}" opacity="0.45"/>')
    # bubbles
    for i in range(14):
        bx = 70 + (i * 57) % 740
        s.append(
            f'<circle cx="{bx}" cy="286" r="{2 + i % 3}" fill="none" stroke="{ACCENT}" opacity="0">'
            f'<animate attributeName="cy" values="286;84" dur="{7 + i % 5}s" '
            f'begin="{i * 0.7:.1f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0.5;0" dur="{7 + i % 5}s" '
            f'begin="{i * 0.7:.1f}s" repeatCount="indefinite"/></circle>'
        )
    if route:
        # Across dense contribution weeks there are no empty cells, so the
        # fish detours through the open lane above the grid instead of
        # swimming over contribution days.
        points = [route[0]]
        for (x1, y1), (x2, y2) in zip(route, route[1:]):
            if x2 - x1 > 62:
                points.append((x1 + 26, 81))
                points.append((x2 - 26, 81))
            points.append((x2, y2))
        path = "M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in points)
        s.append(
            f'<g><animateMotion dur="{dur}s" repeatCount="indefinite" rotate="auto" '
            f'path="{path}"/>'
            f'<g><animateTransform attributeName="transform" type="rotate" '
            f'values="-7 0 0;7 0 0;-7 0 0" dur="0.55s" repeatCount="indefinite"/>'
            f'<polygon points="-14,0 -26,-9 -26,9" fill="{ACCENT}" opacity="0.85"/>'
            f'<ellipse cx="0" cy="0" rx="17" ry="9.5" fill="{ACCENT}"/>'
            f'<path d="M-4,-8 Q4,-16 10,-7" fill="{ACCENT}" opacity="0.7"/>'
            f'<circle cx="9" cy="-2.5" r="2.4" fill="#0a0e13"/>'
            f'<path d="M13,3 Q16,0 13,-3" stroke="#0a0e13" stroke-width="1.6" fill="none"/>'
            f"</g></g>"
        )
    s.append(
        f'<text x="40" y="320" font-family="{MONO}" font-size="11.5" fill="{MUTED}">'
        f'The fish swims only through empty days. Contribution days stay untouched.</text>'
    )
    s.append("</svg>")
    return "".join(s)


def main():
    if TOKEN:
        try:
            days, stats = fetch_graphql()
            print("contributions via GraphQL:", len(days), "days")
        except Exception as e:
            print("GraphQL failed, falling back:", e)
            days, stats = fetch_public_calendar()
    else:
        days, stats = fetch_public_calendar()
        print("contributions via public calendar:", len(days), "days")
    try:
        stats.update(fetch_repos())
    except Exception as e:
        print("repo stats failed:", e)
    print("total", stats.get("total"), "active", sum(1 for _, c in days if c > 0),
          "best streak", streaks(days), "repos", stats.get("public_repos"))
    out_dir = os.path.join(OUT, "profile")
    os.makedirs(out_dir, exist_ok=True)
    for name, svg in [("city-3d.svg", city_svg(days, stats)), ("fish.svg", fish_svg(days))]:
        path = os.path.join(out_dir, name)
        with open(path, "w") as f:
            f.write(svg)
        print("wrote", path, len(svg), "bytes")


if __name__ == "__main__":
    main()
