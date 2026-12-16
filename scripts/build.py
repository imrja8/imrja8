#!/usr/bin/env python3
"""Build the profile README cards for github.com/imrja8.

Fetches public GitHub data, writes light and dark SVGs into assets/ and
regenerates README.md. Run locally or from the scheduled workflow.
Set GH_TOKEN to raise the API rate limit (optional).
"""

import datetime as dt
import html
import json
import math
import os
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import crew

LOGIN = "imrja8"
NAME = "Yash Kumar"
LOCATION = "greater noida, in"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

LINKS = [
    ("site", "globe", "Website", "https://yash.run"),
    ("linkedin", "linkedin", "LinkedIn", "https://www.linkedin.com/in/imrja8"),
]

PROJECTS = []

CONTRIB_SKIP_OWNERS = {LOGIN}
CONTRIB_SKIP_REPOS = {"Dokploy/mcp", "Dokploy/cli", "Dokploy/templates", "sumon-ohid/better-paas"}
CONTRIB_MAX = 5

THEMES = {
    "dark": {
        "card": "#151b23",
        "border": "#2a313c",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "faint": "#2a313c",
        "heat0": "#1c2129",
        "hues": ["#f0f6fc"],
        "lang": ["", "#9198a1", "#6e7681", "#545d68", "#3d444d", "#2f353d"],
        "eye": "#ffffff",
        "pupil": "#0d1117",
    },
    "light": {
        "card": "#f6f8fa",
        "border": "#d1d9e0",
        "text": "#1f2328",
        "muted": "#59636e",
        "faint": "#d8dee4",
        "heat0": "#ebedf0",
        "hues": ["#1f2328"],
        "lang": ["", "#59636e", "#818b98", "#afb8c1", "#d1d9e0", "#e6eaef"],
        "eye": "#ffffff",
        "pupil": "#1f2328",
    },
}

DRIFT = 60

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

ICONS = {
    "globe": '<circle r="6"/><path d="M-6 0h12M0 -6c2.2 2.4 2.2 9.6 0 12M0 -6c-2.2 2.4-2.2 9.6 0 12"/>',
    "mail": '<rect x="-6.5" y="-4.5" width="13" height="9" rx="1.6"/><path d="M-6 -3.6 0 1l6-4.6"/>',
    "linkedin": '<rect x="-6" y="-6" width="12" height="12" rx="2"/><path d="M-3 -0.5v3.8M-3 -3v.1M0 3.3V-0.5M0 1.2c0-1.4 3-2.2 3 0v2.1"/>',
    "star": '<path d="M0.00 -6.40 L1.70 -2.35 L6.09 -1.98 L2.76 0.90 L3.76 5.18 L0.00 2.90 L-3.76 5.18 L-2.76 0.90 L-6.09 -1.98 L-1.70 -2.35Z"/>',
    "pr": '<circle cx="-4" cy="-5" r="1.8"/><circle cx="-4" cy="5" r="1.8"/><circle cx="4" cy="5" r="1.8"/><path d="M-4 -3.2V3.2M4 3.2V-1.8Q4 -5 1 -5H-.4M1.2 -6.8-.6 -5l1.8 1.8"/>',
    "merge": '<circle cx="-3.6" cy="-4.4" r="1.6"/><circle cx="-3.6" cy="4.4" r="1.6"/><circle cx="3.6" cy="1" r="1.6"/><path d="M-3.6 -2.8v5.6M-3.6 -2.6c0 2.4 2 3.6 5.6 3.6"/>',
    "review": '<path d="M-7.2 0Q0 -8.2 7.2 0Q0 8.2-7.2 0Z"/><circle r="2.2"/>',
    "commit": '<circle r="3"/><path d="M-7.5 0H-3M3 0H7.5"/>',
    "issue": '<circle r="6"/><path d="M0 -3V.7M0 3.1v.2"/>',
    "repo": '<path d="M-5 6V-5.4Q-5 -6.5-3.9 -6.5H5.5V4.4H-3.5Q-5 4.4-5 6ZM-1.8 4.4V7.6L-.6 6.7.6 7.6V4.4"/>',
    "arrow": '<path d="M-4 4 4 -4M-2.5 -4H4v6.5"/>',
}

NOW = dt.datetime.now(dt.timezone.utc)


# ---------- data ----------

CACHE = Path(os.environ["PROFILE_CACHE"]) if os.environ.get("PROFILE_CACHE") else None


def request(url, accept="application/vnd.github+json"):
    if CACHE:
        hit = CACHE / re.sub(r"[^A-Za-z0-9]+", "_", url)[-180:]
        if hit.exists():
            return hit.read_text()
    headers = {"Accept": accept, "User-Agent": f"{LOGIN}-profile-build"}
    token = os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        body = r.read().decode()
    if CACHE:
        CACHE.mkdir(parents=True, exist_ok=True)
        hit.write_text(body)
    return body


def api(path):
    return json.loads(request(f"https://api.github.com/{path}"))


def search_count(q, kind="issues"):
    return api(f"search/{kind}?q={q}&per_page=1")["total_count"]


def calendar():
    page = request(f"https://github.com/users/{LOGIN}/contributions", accept="text/html")
    counts = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        n = re.match(r"(\d+) contribution", m.group(2))
        counts[m.group(1)] = int(n.group(1)) if n else 0
    days = []
    for m in re.finditer(r'<td[^>]*class="ContributionCalendar-day"[^>]*>', page):
        tag = m.group(0)
        date = re.search(r'data-date="([^"]+)"', tag)
        cid = re.search(r'id="([^"]+)"', tag)
        level = re.search(r'data-level="(\d)"', tag)
        if date and cid:
            days.append({
                "date": dt.date.fromisoformat(date.group(1)),
                "count": counts.get(cid.group(1), 0),
                "level": int(level.group(1)) if level else 0,
            })
    days.sort(key=lambda d: d["date"])
    return days


def streaks(days):
    longest = run = 0
    for d in days:
        run = run + 1 if d["count"] else 0
        longest = max(longest, run)
    current = 0
    for i, d in enumerate(reversed(days)):
        if d["count"]:
            current += 1
        elif i == 0:
            continue
        else:
            break
    return longest, current


def fetch():
    user = api(f"users/{LOGIN}")
    prs, page = [], 1
    while True:
        res = api(f"search/issues?q=author:{LOGIN}+type:pr&per_page=100&page={page}")
        prs += res["items"]
        if len(res["items"]) < 100 or page == 10:
            break
        page += 1

    by_repo, merged_by_repo = Counter(), Counter()
    last_merged = None
    for p in prs:
        repo = p["repository_url"].split("/repos/")[1]
        by_repo[repo] += 1
        merged_at = (p.get("pull_request") or {}).get("merged_at")
        if merged_at:
            merged_by_repo[repo] += 1
            t = dt.datetime.fromisoformat(merged_at.replace("Z", "+00:00"))
            if not last_merged or t > last_merged:
                last_merged = t

    contrib = []
    for repo, merged in merged_by_repo.most_common():
        if repo.split("/")[0] in CONTRIB_SKIP_OWNERS or repo in CONTRIB_SKIP_REPOS or len(contrib) >= CONTRIB_MAX:
            continue
        info = api(f"repos/{repo}")
        contrib.append({
            "repo": repo,
            "desc": (info.get("description") or "").strip(),
            "stars": info["stargazers_count"],
            "merged": merged,
            "lang": (info.get("language") or "").lower(),
        })

    own = {r["name"]: r for r in api(f"users/{LOGIN}/repos?per_page=100") if not r["fork"]}
    projects = []
    for p in PROJECTS:
        r = own.get(p["repo"], {})
        projects.append({**p, "stars": r.get("stargazers_count", 0)})

    weights = defaultdict(float)
    sources = {repo: n for repo, n in merged_by_repo.items()}
    for name in own:
        sources.setdefault(f"{LOGIN}/{name}", 1)
    for repo, w in sources.items():
        langs = api(f"repos/{repo}/languages")
        total = sum(langs.values())
        for lang, size in langs.items():
            if total:
                weights[lang] += w * size / total
    total_w = sum(weights.values()) or 1
    langs = sorted(((k, v / total_w) for k, v in weights.items()), key=lambda x: -x[1])

    days = calendar()
    longest, current = streaks(days)
    monthly = Counter()
    for d in days:
        monthly[(d["date"].year, d["date"].month)] += d["count"]

    pushed = max((dt.datetime.fromisoformat(e["created_at"].replace("Z", "+00:00"))
                  for e in api(f"users/{LOGIN}/events/public?per_page=10")), default=None)

    return {
        "followers": user["followers"],
        "prs": len(prs),
        "open": sum(p["state"] == "open" for p in prs),
        "merged": sum(merged_by_repo.values()),
        "reviews": search_count(f"reviewed-by:{LOGIN}+type:pr+-author:{LOGIN}"),
        "issues": search_count(f"author:{LOGIN}+type:issue"),
        "commits": search_count(f"author:{LOGIN}", kind="commits"),
        "repos_contributed": len(by_repo),
        "contrib": contrib,
        "projects": projects,
        "langs": langs,
        "days": days,
        "total": sum(d["count"] for d in days),
        "longest": longest,
        "current": current,
        "monthly": monthly,
        "last_merged": last_merged,
        "pushed": pushed,
        "stars_self": own.get(LOGIN, {}).get("stargazers_count", 0),
    }




# ---------- svg helpers ----------

def esc(s):
    return html.escape(str(s), quote=True)


def text_w(s, size, mono=False):
    if mono:
        return len(s) * size * 0.6
    w = 0
    for ch in s:
        if ch in "il.,:;|!'":
            w += 0.28
        elif ch in "mwMW":
            w += 0.86
        elif ch.isupper():
            w += 0.66
        elif ch == " ":
            w += 0.28
        else:
            w += 0.54
    return w * size


def wrap(s, size, width, lines=2):
    words, out, cur = s.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if text_w(trial, size) <= width:
            cur = trial
        else:
            out.append(cur)
            cur = word
    out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        last = out[-1]
        while text_w(last + "...", size) > width and " " in last:
            last = last.rsplit(" ", 1)[0]
        out[-1] = last + "..."
    return [l for l in out if l]


def ago(t):
    if not t:
        return "-"
    s = (NOW - t).total_seconds()
    for unit, n in (("d", 86400), ("h", 3600), ("m", 60)):
        if s >= n:
            return f"{int(s // n)}{unit} ago"
    return "just now"


def fmt(n):
    return f"{n:,}"


def mix(a, b, k):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(pa, pb))


def icon(name, x, y, color=None, scale=1.0, cls=""):
    paint = 'fill="none" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"'
    paint += f' stroke="{color}"' if color else ""
    c = f' class="{cls}"' if cls else ""
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({scale})"{c} {paint}>{ICONS[name]}</g>'


def delay(s):
    return f'style="animation-delay:{s:.2f}s"'


def drift_css(t):
    hues = t["hues"]
    n = len(hues)

    def frames(prop, colors):
        out = ""
        for i, c in enumerate(colors):
            out += f"{i / n * 100:.2f}%,{(i + .55) / n * 100:.2f}%{{{prop}:{c}}}"
        return out + f"100%{{{prop}:{colors[0]}}}"

    def rule(name, prop, colors):
        if len(set(colors)) == 1:
            return f".{name}{{{prop}:{colors[0]}}}"
        return (f"@keyframes {name}{{{frames(prop, colors)}}}"
                f".{name}{{{prop}:{colors[0]};animation:{name} {DRIFT}s ease-in-out infinite}}")

    css = rule("af", "fill", hues) + rule("as", "stroke", hues)
    css += rule("ad", "fill", [mix(h, "#000000", .35) for h in hues])
    for lvl, k in ((1, .3), (2, .55), (3, .8), (4, 1)):
        css += rule(f"h{lvl}", "fill", [mix(t["heat0"], h, k) for h in hues])
    return css


def svg(w, h, t, body, extra_css="", vb_x=0, vb_w=None):
    css = f"""
text{{font-family:{SANS}}}
.mono{{font-family:{MONO}}}
.in{{opacity:0;animation:in .7s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes in{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
.grow{{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow 1s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
.rise{{transform-box:fill-box;transform-origin:center bottom;transform:scaleY(0);animation:rise .9s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes rise{{to{{transform:scaleY(1)}}}}
.pop{{opacity:0;animation:pop .4s ease-out forwards}}
@keyframes pop{{to{{opacity:1}}}}
.eyes{{transform-box:fill-box;transform-origin:center}}
@keyframes blink{{0%,93%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(.1)}}}}
{drift_css(t)}
{extra_css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important;transform:none!important}}}}
"""
    vw = vb_w or w
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw}" height="{h}" viewBox="{vb_x} 0 {vw} {h}">'
            f"<style>{css}</style>{body}</svg>")


def card(w, h, t, y=0):
    return f'<rect x="0.5" y="{y + .5}" width="{w - 1}" height="{h - y - 1}" fill="{t["card"]}" stroke="{t["border"]}"/>'


# ---------- cards ----------

def crew_layer(figs, props, t):
    return crew.render_all(figs, props, t["card"])


def time_at(fig, xoff):
    pts = fig.X
    for (t0, x0), (t1, x1) in zip(pts, pts[1:]):
        if x0 != x1 and min(x0, x1) <= xoff <= max(x0, x1):
            return t0 + (t1 - t0) * (xoff - x0) / (x1 - x0)
    return 0.0


def header(t, d):
    crew.Fig.n = crew.Prop.n = 0
    w, h = 840, 212
    b = card(w, h, t)

    stages = ["push", "build", "ship", "live"]
    ground, gap = 106, 140
    xs = [64 + i * gap for i in range(len(stages))]
    figs, props, ev = crew.scene_deploy(xs[0] - 26, xs[-1] - 22, ground, s=1.45)
    carrier = figs[0]
    pipe = f'<path d="M{xs[0] - 30} {ground + .5}H{xs[-1] + 30}" stroke="{t["faint"]}" stroke-width="1.5" stroke-dasharray="3 4" stroke-linecap="round"/>'
    css = ""
    off = ev["dropped"] + 2.4
    for i, (sx, label) in enumerate(zip(xs, stages)):
        on = time_at(carrier, sx - carrier.x0) if i else ev["picked"]
        if i == len(stages) - 1:
            on = ev["dropped"]
        p0, p1, p2 = (v / crew.LOOP * 100 for v in (on, off, off + .4))
        css += f"@keyframes st{i}{{0%,{p0:.2f}%{{opacity:0}}{p0 + .8:.2f}%,{p1:.2f}%{{opacity:1}}{p2:.2f}%,100%{{opacity:0}}}}"
        pipe += f'<circle cx="{sx}" cy="{ground + 14}" r="3.5" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1.5"/>'
        pipe += f'<g class="af"><circle cx="{sx}" cy="{ground + 14}" r="4" style="opacity:0;animation:st{i} {crew.LOOP}s ease-out {crew.START}s infinite"/></g>'
        pipe += f'<text x="{sx + 9}" y="{ground + 18}" class="mono" font-size="11" fill="{t["muted"]}">{label}</text>'
    b += f'<g class="in" {delay(1.2)}>{pipe}</g>'

    bx, by, bw, bh = 548, 28, 266, 156
    busiest = max(d["days"], key=lambda x: x["count"], default=None)
    year = d["days"][-365:]
    active = sum(1 for x in year if x["count"])
    rows = [
        ("Last merge", ago(d["last_merged"])),
        ("Last push", ago(d["pushed"])),
        ("Busiest day", f'{busiest["count"]} on {busiest["date"].strftime("%b %-d")}' if busiest else "-"),
        ("Active days", f'{active} of {len(year)}'),
    ]
    box = f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="{t["card"]}" stroke="{t["border"]}"/>'
    for i, (k, v) in enumerate(rows):
        y = by + 41 + i * 30
        box += (f'<g class="in" {delay(.3 + i * .08)}><text x="{bx + 16}" y="{y}" class="mono" font-size="12.5" fill="{t["muted"]}">{esc(k)}</text>'
                f'<text x="{bx + bw - 16}" y="{y}" class="mono" font-size="12.5" fill="{t["text"]}" text-anchor="end">{esc(v)}</text></g>')
    b += f'<g class="in" {delay(.2)}>{box}</g>'
    for i, (key, ic, label, _) in enumerate(LINKS):
        b += button(t, ic, label, BTN_X + i * (BTN_W + BTN_GAP), BTN_Y)
    layer, lcss = crew_layer(figs, props, t)
    b += layer
    css += lcss
    return {name: svg(w, h + ROW_PAD, t, b, css, x0, x1 - x0) for name, x0, x1 in header_slices()}


BTN_X, BTN_Y, BTN_W, BTN_H, BTN_GAP = 34, 148, 200, 36, 14


def header_slices():
    cuts = [0, BTN_X]
    for i in range(len(LINKS)):
        cuts.append(BTN_X + (i + 1) * BTN_W + i * BTN_GAP + (BTN_GAP / 2 if i < len(LINKS) - 1 else 0))
    cuts.append(840)
    return [(f"header-{i}", cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def button(t, icon_name, label, x, y):
    size = 13.5
    inner = 16 + 9 + text_w(label, size)
    x0 = x + (BTN_W - inner) / 2
    out = f'<rect x="{x + .5}" y="{y + .5}" width="{BTN_W - 1}" height="{BTN_H - 1}" fill="{t["card"]}" stroke="{t["border"]}"/>'
    out += icon(icon_name, x0 + 7, y + BTN_H / 2, scale=1.05, cls="as")
    out += f'<text x="{x0 + 25:.1f}" y="{y + BTN_H / 2 + 4.6:.1f}" font-size="{size}" font-weight="600" fill="{t["text"]}">{esc(label)}</text>'
    return f'<g class="in" style="animation-delay:.4s">{out}</g>'


def tag_row(t, tags, x, y):
    out = ""
    for tag in tags:
        tw = text_w(tag, 10.5, mono=True) + 16
        out += (f'<rect x="{x}" y="{y - 13}" width="{tw:.1f}" height="19" class="af" fill-opacity=".15"/>'
                f'<text x="{x + 8}" y="{y}" class="mono af" font-size="10.5">{esc(tag)}</text>')
        x += tw + 6
    return out, x


def stat_right(t, items, right, y):
    out, x = "", right
    for ic, val in reversed(items):
        tw = text_w(val, 11.5, mono=True)
        out += f'<text x="{x:.1f}" y="{y}" class="mono" font-size="11.5" fill="{t["muted"]}" text-anchor="end">{esc(val)}</text>'
        out += icon(ic, x - tw - 10, y - 4, t["muted"], .85)
        x -= tw + 30
    return out, x + 10


CARD_SCENES = ["chill", "explore", "highfive", "dancer"]


GAP, ROW_PAD = 14, 8


def repo_card(t, i, title, desc, tags, stats, side):
    crew.Fig.n = crew.Prop.n = 0
    w, h = 410, 155
    row = 131
    b = card(w, h, t)
    b += f'<g class="af"><rect x="22" y="20" width="26" height="3" class="grow" {delay(.2 + i * .1)}/></g>'
    b += title
    b += icon("arrow", w - 30, 42, t["muted"], 1.05)
    desc = desc[:1].upper() + desc[1:]
    for j, line in enumerate(wrap(desc, 12.5, w - 48)):
        b += f'<text x="22" y="{71 + j * 18}" font-size="12.5" fill="{t["muted"]}">{esc(line)}</text>'
    tags_svg, tags_end = tag_row(t, tags, 22, row)
    stats_svg, stats_start = stat_right(t, stats, w - 22, row)
    b += tags_svg + stats_svg
    lo, hi = tags_end + 22, stats_start - 34
    scene = CARD_SCENES[i % len(CARD_SCENES)]
    figs, props, _ = crew.SCENES[scene](lo, hi, h - 1.5, 1.35)
    layer, css = crew_layer(figs, props, t)
    ox = GAP / 2 if side else 0
    body = f'<g transform="translate({ox} 0)"><g class="in" {delay(i * .1)}>{b}</g>{layer}</g>'
    return svg(w + GAP / 2, h + ROW_PAD, t, body, css)


def big_initials(name, size=20):
    words = re.split(r"([-_ ])", name)
    return "".join(esc(w) if not w or w in "-_ " else f'<tspan font-size="{size}">{esc(w[0].upper())}</tspan>{esc(w[1:])}' for w in words)


def project_card(t, p, i, side):
    title = f'<text x="22" y="48" font-size="17" font-weight="650" fill="{t["text"]}">{big_initials(p["repo"])}</text>'
    return repo_card(t, i, title, p["desc"], p["tags"], [("star", str(p["stars"]))], side)


def contrib_card(t, c, i, side):
    owner, name = c["repo"].split("/")
    title = (f'<text x="22" y="48" font-size="17" fill="{t["muted"]}">{big_initials(owner)} / '
             f'<tspan font-weight="650" fill="{t["text"]}">{big_initials(name)}</tspan></text>')
    stars = f'{c["stars"] / 1000:.1f}k' if c["stars"] >= 1000 else str(c["stars"])
    tags = [c["lang"]] if c["lang"] else []
    return repo_card(t, i + 2, title, c["desc"].lower() or "-", tags,
                     [("merge", f'{c["merged"]} merged'), ("star", stars)], side)


TOP = 0


def pad3(n):
    return f"{n:03d}" if n < 1000 else fmt(n)


def heatmap_card(t, d):
    crew.Fig.n = crew.Prop.n = 0
    w, h = 840, 262 + TOP
    b = card(w, h, t, TOP)
    inner = ""
    nums = [
        (pad3(d["total"]), "Contributions"),
        (pad3(d["merged"]), "PRs merged"),
        (pad3(d["reviews"]), "PRs reviewed"),
        (pad3(d["longest"]), "Longest streak"),
        (pad3(d["current"]), "Current streak"),
    ]
    colw = (w - 48) / len(nums)
    for i, (v, k) in enumerate(nums):
        x = 24 + (i + .5) * colw
        inner += (f'<g class="in" {delay(i * .08)}><text x="{x:.1f}" y="56" font-size="28" font-weight="700" letter-spacing="-.5" fill="{t["text"]}" text-anchor="middle">{esc(v)}</text>'
                  f'<text x="{x:.1f}" y="76" font-size="11.5" fill="{t["muted"]}" text-anchor="middle">{esc(k)}</text></g>')

    css = (".cell{transform-box:fill-box;transform-origin:center}"
           "@keyframes wave{0%{opacity:1;transform:scale(1)}3%{opacity:.15;transform:scale(.3)}8%{opacity:1;transform:scale(1.15)}11%,100%{opacity:1;transform:scale(1)}}")
    days = d["days"]
    if days:
        first = days[0]["date"]
        offset = (first.weekday() + 1) % 7
        cols = (offset + len(days) + 6) // 7
        gap = 3
        cell = (w - 48 - gap * (cols - 1)) / cols
        top = 112
        last_month = None
        for i, day in enumerate(days):
            k = i + offset
            col, row = k // 7, k % 7
            x = 24 + col * (cell + gap)
            y = top + row * (cell + gap)
            if row == 0 or i == 0:
                m = day["date"].month
                if m != last_month and day["date"].day <= 7:
                    inner += f'<text x="{x:.1f}" y="{top - 8}" class="mono" font-size="10" fill="{t["muted"]}">{day["date"].strftime("%b")}</text>'
                    last_month = m
            lvl = min(day["level"], 4)
            intro = .2 + col * .018 + row * .01
            anim = f"animation:pop .4s ease-out {intro:.3f}s forwards"
            rect = f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" class="cell" style="opacity:0;{anim}"'
            inner += f'<g class="h{lvl}">{rect}/></g>' if lvl else f'{rect} fill="{t["heat0"]}"/>'
        foot = top + 7 * (cell + gap) + 14
        inner += f'<text x="24" y="{foot:.1f}" class="mono" font-size="10" fill="{t["muted"]}">Last 12 months · Updated {NOW.strftime("%b %-d, %Y")}</text>'
        lx = w - 24 - 5 * 13 - 34
        inner += f'<text x="{lx - 8}" y="{foot:.1f}" class="mono" font-size="10" fill="{t["muted"]}" text-anchor="end">Less</text>'
        for i in range(5):
            fill = f'class="h{i}"' if i else f'fill="{t["heat0"]}"'
            inner += f'<rect x="{lx + i * 13}" y="{foot - 9:.1f}" width="10" height="10" {fill}/>'
        inner += f'<text x="{lx + 5 * 13 + 4}" y="{foot:.1f}" class="mono" font-size="10" fill="{t["muted"]}">More</text>'
    b += f'<g transform="translate(0 {TOP})">{inner}</g>'
    return svg(w, h + ROW_PAD, t, b, css)


def stats_card(t, d):
    crew.Fig.n = crew.Prop.n = 0
    w, h = 840, 236
    b = card(w, h, t)
    b += f'<text x="24" y="40" font-size="13" font-weight="650" fill="{t["text"]}">GitHub stats</text>'
    b += f'<text x="260" y="40" class="mono" font-size="10.5" fill="{t["muted"]}" text-anchor="end">All time</text>'
    rows = [
        ("commit", "Commits", d["commits"]),
        ("pr", "Pull requests", d["prs"]),
        ("merge", "Merged", d["merged"]),
        ("review", "Reviews", d["reviews"]),
        ("issue", "Issues", d["issues"]),
        ("repo", "Repos contributed to", d["repos_contributed"]),
    ]
    for i, (ic, k, v) in enumerate(rows):
        y = 72 + i * 25
        b += (f'<g class="in" {delay(.1 + i * .07)}>' + icon(ic, 31, y - 4, t["muted"], .9) +
              f'<text x="46" y="{y}" font-size="12.5" fill="{t["muted"]}">{esc(k)}</text>'
              f'<text x="260" y="{y}" class="mono" font-size="12.5" font-weight="600" fill="{t["text"]}" text-anchor="end">{fmt(v)}</text></g>')

    decided = d["prs"] - d["open"]
    rate = d["merged"] / decided if decided else 0
    cx, cy, r = 380, 128, 48
    circ = 2 * math.pi * r
    target = circ * (1 - rate)
    b += f'<text x="{cx}" y="40" font-size="13" font-weight="650" fill="{t["text"]}" text-anchor="middle">Merge rate</text>'
    b += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["faint"]}" stroke-width="8"/>'
    b += (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" class="as" stroke-width="8" stroke-linecap="round" '
          f'stroke-dasharray="{circ:.1f}" transform="rotate(-90 {cx} {cy})" style="stroke-dashoffset:{circ:.1f};'
          f'animation:as {DRIFT}s ease-in-out infinite,ring 1.4s cubic-bezier(.2,.7,.2,1) .3s forwards"/>')
    b += f'<g class="in" {delay(.6)}><text x="{cx}" y="{cy + 8}" font-size="24" font-weight="700" fill="{t["text"]}" text-anchor="middle">{round(rate * 100)}%</text></g>'
    b += f'<text x="{cx}" y="{cy + 72}" class="mono" font-size="10.5" fill="{t["muted"]}" text-anchor="middle">{d["merged"]} of {decided} PRs · {d["open"]} open</text>'
    css = (f"@keyframes ring{{to{{stroke-dashoffset:{target:.1f}}}}}"
           f"@keyframes refill{{0%{{stroke-dashoffset:{target:.1f}}}5%{{stroke-dashoffset:{circ:.1f}}}13%,100%{{stroke-dashoffset:{target:.1f}}}}}")

    months = []
    y0, m0 = NOW.year, NOW.month
    for i in range(11, -1, -1):
        y, m = y0, m0 - i
        while m <= 0:
            m += 12
            y -= 1
        months.append((y, m, d["monthly"].get((y, m), 0)))
    peak = max(v for _, _, v in months) or 1
    x0, base, bw, gap = 478, 200, 22, 6
    b += f'<text x="{x0}" y="40" font-size="13" font-weight="650" fill="{t["text"]}">Contributions by month</text>'
    peak_x = peak_top = None
    for i, (y, m, v) in enumerate(months):
        bh = max(2, 104 * v / peak)
        x = x0 + i * (bw + gap)
        cls = "af" if v == peak else "h3"
        b += f'<g class="{cls}"><rect x="{x}" y="{base - bh:.1f}" width="{bw}" height="{bh:.1f}" class="rise" {delay(.2 + i * .05)}/></g>'
        if v == peak and peak_x is None:
            peak_x, peak_top = x + bw / 2, base - bh
            b += f'<text x="{x - 6}" y="{base - bh + 14:.1f}" class="mono" font-size="10" fill="{t["text"]}" text-anchor="end">{v}</text>'
        b += f'<text x="{x + bw / 2}" y="{base + 16}" class="mono" font-size="10" fill="{t["muted"]}" text-anchor="middle">{dt.date(y, m, 1).strftime("%b")[0]}</text>'
    figs, props, _ = crew.scene_edge_sitter(peak_x - 4, peak_top, s=1.25, roam=0)
    layer, lcss = crew_layer(figs, props, t)
    b += layer
    return svg(w, h + ROW_PAD, t, b, css + lcss)


STACK_ICONS = json.loads((Path(__file__).parent / "stack_icons.json").read_text())


def stack_row(t, w, top, size=38, period=9):
    out = ""
    pitch = (w - 48) / len(STACK_ICONS)
    for i, ic in enumerate(STACK_ICONS):
        cx = 24 + pitch * (i + .5)
        cy = top + size / 2
        sweep = f'style="animation-delay:{1.5 + i * .12:.2f}s"'
        out += (f'<g class="in" {delay(.1 + i * .04)}>'
                f'<rect x="{cx - size / 2:.1f}" y="{top}" width="{size}" height="{size}" fill="{t["heat0"]}" stroke="{t["border"]}"/>'
                f'<g transform="translate({cx - 9:.1f} {cy - 9:.1f}) scale(.75)"><g class="si" {sweep}><path d="{ic["d"]}"/></g></g>'
                f'<text x="{cx:.1f}" y="{top + size + 17}" font-size="9" fill="{t["muted"]}" text-anchor="middle">{esc(ic["label"])}</text></g>')
    css = (f'.si{{fill:{t["muted"]};transform-box:fill-box;transform-origin:center;animation:sweep {period}s ease-in-out infinite}}'
           f'@keyframes sweep{{0%,10%,100%{{fill:{t["muted"]};transform:none}}4%{{fill:{t["text"]};transform:translateY(-2px) scale(1.08)}}}}')
    return out, css


def langs_card(t, d):
    crew.Fig.n = crew.Prop.n = 0
    w, by = 840, 76
    top = by + 30
    h = top + 38 + 17 + 22
    b = card(w, h, t)
    langs = [l for l in d["langs"][:5] if l[1] >= 0.02]
    other = 1 - sum(v for _, v in langs)
    if other > 0.005:
        langs.append(("other", other))
    x, inner = 24, w - 48
    for i, (k, v) in enumerate(langs):
        seg = inner * v
        rect = f'<rect x="{x:.1f}" y="{by}" width="{max(seg - 3, 1):.1f}" height="8" class="grow" {delay(.1 + i * .08)}/>'
        b += f'<g class="af">{rect}</g>' if i == 0 else rect.replace("<rect ", f'<rect fill="{t["lang"][i]}" ')
        x += seg
    labels = [f"{k.lower()} {v * 100:.1f}%" for k, v in langs]
    widths = [14 + text_w(l, 11, mono=True) for l in labels]
    x = w - 24 - sum(widths) - 26 * (len(labels) - 1)
    ly = by - 22
    for i, (label, lw) in enumerate(zip(labels, widths)):
        dot = f'<circle cx="{x + 4}" cy="{ly - 4}" r="4" class="af"/>' if i == 0 else f'<circle cx="{x + 4}" cy="{ly - 4}" r="4" fill="{t["lang"][i]}"/>'
        b += (f'<g class="in" {delay(.4 + i * .06)}>{dot}'
              f'<text x="{x + 14}" y="{ly}" class="mono" font-size="11" fill="{t["muted"]}">{esc(label)}</text></g>')
        x += lw + 26
    icons, icss = stack_row(t, w, top)
    b += icons
    figs, props, _ = crew.scene_tightrope(60, 380, by, s=1.3)
    layer, lcss = crew_layer(figs, props, t)
    b += layer
    return svg(w, h + ROW_PAD, t, b, lcss + icss)



# ---------- readme ----------

def pic(name, alt, width=None, height=None):
    size = f' width="{width}"' if width else ""
    size += f' height="{height}"' if height else ""
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{esc(alt)}" src="assets/{name}-light.svg"{size}></picture>')


def pairs(items):
    return "<br>\n".join("".join(items[i:i + 2]) for i in range(0, len(items), 2))


def readme(d):
    row = ""
    for i, (name, x0, x1) in enumerate(header_slices()):
        pct = (x1 - x0) / 840 * 100 - (0.02 if name.endswith(str(len(LINKS) + 1)) else 0)
        img = pic(name, NAME if i == 0 else "", width=f"{pct:.3f}%")
        if 1 <= i <= len(LINKS):
            key, _, label, url = LINKS[i - 1]
            img = f'<a href="{url}">{pic(name, label, width=f"{pct:.3f}%")}</a>'
        row += img
    cards = [f'<a href="https://github.com/{LOGIN}/{p["repo"]}">{pic("proj-" + p["repo"].lower(), p["repo"], width="50%")}</a>' for p in d["projects"]]
    cards += [f'<a href="https://github.com/{c["repo"]}/pulls?q=is%3Apr+author%3A{LOGIN}">{pic("contrib-" + c["repo"].replace("/", "-").lower(), c["repo"].replace("/", " / "), width="50%")}</a>'
              for c in d["contrib"]]
    grid = [pic("activity", "contributions", width="100%"), row, pairs(cards),
            pic("stats", "github stats", width="100%"), pic("langs", "languages", width="100%")]
    parts = ["<br>\n".join(grid), ""]
    return "\n".join(parts)


def main():
    d = fetch()
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    for mode, t in THEMES.items():
        files = {
            **header(t, d),
            "activity": heatmap_card(t, d),
            "stats": stats_card(t, d),
            "langs": langs_card(t, d),
        }
        for i, p in enumerate(d["projects"]):
            files["proj-" + p["repo"].lower()] = project_card(t, p, i, i % 2)
        for i, c in enumerate(d["contrib"]):
            files["contrib-" + c["repo"].replace("/", "-").lower()] = contrib_card(t, c, i, (len(d["projects"]) + i) % 2)
        for name, body in files.items():
            (OUT / f"{name}-{mode}.svg").write_text(body)
    (ROOT / "README.md").write_text(readme(d))
    print(f'built {len(list(OUT.glob("*.svg")))} svgs · {d["total"]} contributions · {d["merged"]}/{d["prs"]} merged')


if __name__ == "__main__":
    main()
