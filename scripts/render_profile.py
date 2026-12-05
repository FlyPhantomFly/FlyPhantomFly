#!/usr/bin/env python3
"""Render profile/profile.svg from live GitHub data + the traced phantom.

The profile is one committed SVG. GitHub strips scripts from READMEs, so
the motion is SMIL inside the image; the numbers are refreshed nightly by
.github/workflows/stats-cards.yml.

Inputs:
  profile/phantom.txt   the half-block ascii art, 133 x 67 characters
  GH_TOKEN              a token that can read the public graphql api
  GITHUB_REPOSITORY_OWNER  defaults to FlyPhantomFly

Output:
  profile/profile.svg
"""

import html
import json
import math
import os
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART_PATH = ROOT / "profile" / "phantom.txt"
OUT_PATH = ROOT / "profile" / "profile.svg"
ACTIVITY_PATH = ROOT / "profile" / "activity.svg"

LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "FlyPhantomFly")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
TOOLS = 97  # android-re-mcp; update when the tool count changes

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks {
          contributionDays { date contributionCount }
        }
      }
    }
    all: repositories(first: 1, privacy: PUBLIC, ownerAffiliations: OWNER) {
      totalCount
    }
    source: repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) {
      nodes {
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def fetch() -> dict:
    if not TOKEN:
        raise SystemExit("set GH_TOKEN (or GITHUB_TOKEN) before rendering")
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "FlyPhantomFly-profile-render",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        payload = json.load(res)
    if payload.get("errors"):
        raise SystemExit(payload["errors"])
    user = payload["data"]["user"]
    if not user:
        raise SystemExit(f"no such user: {LOGIN}")
    return user


def read_art() -> list[str]:
    lines = [line.rstrip("\n") for line in ART_PATH.read_text().splitlines()]
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise SystemExit(f"empty art: {ART_PATH}")
    return lines


def render_activity(days: list[dict], total: int, active: int, per_day: int, longest: int) -> None:
    """The year as a line, in the same palette as the dashboard."""
    w, h = 880, 258
    x0, x1 = 40, 840
    y0, y1 = 60, 190
    counts = [d["contributionCount"] for d in days]
    n = len(counts)
    top = max(5, ((max(counts) + 4) // 5) * 5)
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    ys = [y1 - (c / top) * (y1 - y0) for c in counts]
    line = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in zip(xs, ys))
    area = line + f" L {x1} {y1} L {x0} {y1} Z"
    length = sum(math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]) for i in range(1, n))

    svg: list[str] = []
    add = svg.append

    def txt(x, y, s, fill="#8B949E", size=8.5, anchor="start", ls=1.2):
        attrs = [f'x="{x}"', f'y="{y}"', f'fill="{fill}"', f'font-size="{size}"']
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if ls is not None:
            attrs.append(f'letter-spacing="{ls}"')
        add(f'<text {" ".join(attrs)}>{html.escape(s, quote=False)}</text>')

    add(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="DejaVu Sans Mono, ui-monospace, '
        'SFMono-Regular, Menlo, Consolas, monospace" role="img">'
    )
    add(
        "<title>contribution activity</title>"
        f"<desc>{total} contributions over the last 12 months, {active} active days, "
        f"{longest}-day longest streak.</desc>"
    )
    add(
        '''<defs>
<linearGradient id="abg" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#081831"/><stop offset=".6" stop-color="#0A1526"/><stop offset="1" stop-color="#070F1B"/>
</linearGradient>
<linearGradient id="aarea" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#2F789F" stop-opacity=".5"/><stop offset="1" stop-color="#1D5180" stop-opacity="0"/>
</linearGradient>
<linearGradient id="aline" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#2F789F"/><stop offset=".45" stop-color="#8FC7E8"/><stop offset="1" stop-color="#B06CFF"/>
</linearGradient>
<filter id="aglow" x="-5%" y="-20%" width="110%" height="140%">
  <feGaussianBlur stdDeviation="1.8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>'''
    )
    add(f'<rect width="{w}" height="{h}" fill="url(#abg)"/>')
    add('<g stroke="#2F789F" opacity=".05">')
    for x in range(0, w, 44):
        add(f'<line x1="{x}" y1="0" x2="{x}" y2="{h}"/>')
    for y in range(0, h, 44):
        add(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}"/>')
    add("</g>")

    txt(40, 26, "CONTRIBUTION ACTIVITY", "#8B949E", 9, ls=1.8)
    txt(840, 26, "LAST 12 MONTHS / UPDATED NIGHTLY", "#8B949E", 8, anchor="end")
    add('<line x1="40" y1="40" x2="840" y2="40" stroke="#1D5180" opacity=".45"/>')

    for gy, label in ((y0, str(top)), ((y0 + y1) // 2, str(top // 2)), (y1, "0")):
        txt(34, gy + 3, label, "#8B949E", 7, anchor="end", ls=.5)
        add(f'<line x1="{x0}" y1="{gy}" x2="{x1}" y2="{gy}" stroke="#1D5180" opacity=".18"/>')

    add(f'<path d="{area}" fill="url(#aarea)" opacity="0">'
        '<animate attributeName="opacity" from="0" to="1" dur="1.2s" fill="freeze"/></path>')
    add(f'<path d="{line}" fill="none" stroke="#2F789F" stroke-width="3" opacity=".3" filter="url(#aglow)"/>')
    add(
        f'<path d="{line}" fill="none" stroke="url(#aline)" stroke-width="1.5" '
        f'stroke-linejoin="round" stroke-linecap="round" '
        f'stroke-dasharray="{length:.0f}" stroke-dashoffset="{length:.0f}">'
        f'<animate attributeName="stroke-dashoffset" from="{length:.0f}" to="0" dur="2.2s" fill="freeze"/>'
        "</path>"
    )
    add('<g opacity="0"><animate attributeName="opacity" from="0" to="1" dur="1s" begin="1.4s" fill="freeze"/>')
    for x, y, c in zip(xs, ys, counts):
        if c:
            add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.5" fill="#B06CFF" opacity=".8"/>')
    add("</g>")

    month_names = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    seen = set()
    for i, day in enumerate(days):
        key = (int(day["date"][:4]), int(day["date"][5:7]))
        if key not in seen:
            seen.add(key)
            lx = min(max(xs[i], 50), 830)
            txt(round(lx), 210, month_names[key[1] - 1], "#8B949E", 7.5, anchor="middle", ls=1)

    add('<line x1="40" y1="224" x2="840" y2="224" stroke="#1D5180" opacity=".45"/>')
    txt(40, 244, f"{total} CONTRIBUTIONS  /  {active} ACTIVE DAYS", "#8B949E", 8.5)
    txt(840, 244, f"{per_day} PER DAY  /  {longest}-DAY LONGEST STREAK", "#8B949E", 8.5, anchor="end")
    add("</svg>")

    ACTIVITY_PATH.write_text("\n".join(svg) + "\n")
    print(f"wrote {ACTIVITY_PATH.relative_to(ROOT)} ({ACTIVITY_PATH.stat().st_size} bytes)")


def main() -> None:
    user = fetch()
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    total = sum(d["contributionCount"] for d in days)
    active = sum(1 for d in days if d["contributionCount"] > 0)
    longest = run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    per_day = round(total / active) if active else 0
    repos = user["all"]["totalCount"]

    by_lang: dict[str, int] = defaultdict(int)
    for repo in user["source"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            by_lang[edge["node"]["name"]] += edge["size"]
    ranked = sorted(by_lang.items(), key=lambda kv: -kv[1])
    lang_total = sum(by_lang.values()) or 1
    langs = [(name.lower(), 100 * size / lang_total) for name, size in ranked[:6]]
    top_pct = max((pct for _, pct in langs), default=1)

    art = read_art()
    fs = 7.0
    cw = fs * 0.602
    lh = fs * 1.15
    art_w = max(len(line) for line in art) * cw
    art_h = len(art) * lh
    ax = (880 - art_w) / 2
    ay = 44
    cx, cy = 440, 320

    svg: list[str] = []
    add = svg.append

    def txt(x, y, s, fill="#C9D1D9", size=9, anchor="start", ls=None, opacity=None, weight=None):
        attrs = [f'x="{x}"', f'y="{y}"', f'fill="{fill}"', f'font-size="{size}"']
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if ls is not None:
            attrs.append(f'letter-spacing="{ls}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        if weight is not None:
            attrs.append(f'font-weight="{weight}"')
        add(f'<text {" ".join(attrs)}>{html.escape(s, quote=False)}</text>')

    def rule(y, x1=40, x2=840, op=0.45):
        add(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#1D5180" opacity="{op}"/>')

    def label(y, left, right=None):
        txt(40, y, left, "#8B949E", 9, ls=1.8)
        if right:
            txt(840, y, right, "#8B949E", 8, anchor="end", ls=1.2)

    def heat(n):
        if n == 0:
            return "#0C1E33"
        if n <= 3:
            return "#12395A"
        if n <= 8:
            return "#1D5180"
        if n <= 20:
            return "#2F789F"
        return "#6FA8C9"

    CYCLE = 28
    STRIKE_TIMES = [2, 6, 10, 14, 18, 22, 26]
    FAR_DUR = 9.7
    FAR_SLOT = 3.4

    def pulse(times, shape, cycle=CYCLE):
        """Build values/keyTimes for a repeating series of short pulses."""
        keys = [0.0]
        vals = [0.0]
        for t in times:
            for dt, v in shape:
                k = (t + dt) / cycle
                if k <= 0 or k >= 1 or k <= keys[-1]:
                    continue
                keys.append(k)
                vals.append(v)
        if keys[-1] < 1:
            keys.append(1.0)
            vals.append(0.0)

        def fmt(a):
            return ";".join(f"{x:.5f}".rstrip("0").rstrip(".") for x in a)

        return fmt(vals), fmt(keys)

    def flicker(values, keys, dur=CYCLE):
        return (
            f'<animate attributeName="opacity" values="{values}" '
            f'keyTimes="{keys}" dur="{dur}s" repeatCount="indefinite"/>'
        )

    def jolt(times, moves, cycle=CYCLE):
        """Build a translate animation that knocks the art a different way each hit."""
        keys = [0.0]
        vals = ["0 0"]
        for t, (dx, dy) in zip(times, moves):
            for dt, m in JOLT_PULSE:
                k = (t + dt) / cycle
                if k <= 0 or k >= 1 or k <= keys[-1]:
                    continue
                keys.append(k)
                vals.append(f"{dx * m:.1f} {dy * m:.1f}")
        if keys[-1] < 1:
            keys.append(1.0)
            vals.append("0 0")

        def fmt(a):
            return ";".join(f"{x:.5f}".rstrip("0").rstrip(".") for x in a)

        return ";".join(vals), fmt(keys)

    BOLT_PULSE = [(-.45, 0), (-.28, .85), (-.20, .1), (-.12, .9), (0, 1), (.18, .3), (.6, 0)]
    FLASH_PULSE = [(-.12, 0), (0, 1), (.18, .22), (.5, 0)]
    WORD_PULSE = [(-.08, 0), (0, 1), (.35, 1), (.85, 0)]
    JOLT_PULSE = [(-.16, 0), (-.06, -.18), (0, 1), (.09, -.32), (.2, .5), (.36, 0)]
    FAR_PULSE = [(-.35, 0), (-.15, .6), (0, .5), (.2, .1), (.55, 0)]
    flash_vals, flash_keys = pulse(STRIKE_TIMES, FLASH_PULSE)
    # five non-vertical spots, cycled across the seven strikes
    word_placements = [
        (440, 286, -4, 28, 4),   # center, just above the title
        (690, 228, 55, 26, 3),   # right wing, diagonal
        (300, 470, -20, 32, 2),  # lower left, big
        (245, 112, -3, 20, 7),   # upper left, small and wide
        (470, 545, 4, 24, 6),    # bottom center
    ]
    # one nudge per strike, in a different direction each time
    strike_jolts = [
        (-13, -4), (12, -8), (-10, 9), (15, 4), (-12, -7), (9, 10), (-8, 5),
    ]

    # one bolt per 4s slot, in an order that jumps around the frame
    strike_bolts = [
        (
            "M 470 -10 L 448 54 L 482 92 L 452 128 L 470 168 L 438 214 "
            "L 462 258 L 430 306 L 450 352 L 418 402 L 440 452 L 408 506 "
            "L 428 560 L 402 620",
            [
                "M 452 128 L 392 158 L 410 196 L 352 232 L 366 276",
                "M 470 168 L 540 142 L 522 106 L 596 74",
                "M 418 402 L 340 436 L 356 480 L 300 512",
            ],
        ),
        (
            "M 108 -10 L 140 58 L 104 98 L 146 148 L 112 198 L 154 250 "
            "L 120 302 L 162 364 L 128 426 L 170 488 L 136 552",
            [
                "M 140 58 L 198 86 L 180 120 L 232 146",
                "M 112 198 L 58 228 L 74 262 L 24 288",
                "M 128 426 L 188 452 L 172 486 L 224 508",
            ],
        ),
        (
            "M 552 -10 L 584 62 L 548 104 L 586 156 L 554 208 L 590 260 "
            "L 558 314 L 594 372 L 562 430 L 598 492 L 566 554",
            [
                "M 584 62 L 642 90 L 626 124 L 678 150",
                "M 554 208 L 498 238 L 514 272 L 462 298",
                "M 562 430 L 620 458 L 604 492 L 656 514",
            ],
        ),
        (
            "M 248 -10 L 216 60 L 252 102 L 210 154 L 238 206 L 196 260 "
            "L 222 312 L 180 374 L 206 432 L 164 494 L 190 556",
            [
                "M 216 60 L 158 92 L 176 126 L 124 156",
                "M 238 206 L 294 180 L 278 146 L 334 122",
                "M 206 432 L 148 462 L 164 496 L 112 522",
            ],
        ),
        (
            "M 788 -10 L 756 60 L 792 102 L 750 154 L 778 206 L 736 258 "
            "L 764 312 L 722 374 L 748 436 L 706 498 L 732 560",
            [
                "M 756 60 L 814 88 L 798 122 L 850 148",
                "M 778 206 L 834 180 L 818 146 L 874 122",
                "M 748 436 L 806 464 L 790 498 L 846 524",
            ],
        ),
        (
            "M 344 -10 L 376 62 L 340 104 L 378 156 L 346 208 L 382 260 "
            "L 350 314 L 386 372 L 354 430 L 390 492 L 358 554",
            [
                "M 376 62 L 434 90 L 418 124 L 470 150",
                "M 346 208 L 290 238 L 306 272 L 254 298",
                "M 354 430 L 412 458 L 396 492 L 448 514",
            ],
        ),
        (
            "M 664 -10 L 632 58 L 668 100 L 626 152 L 654 204 L 612 258 "
            "L 638 310 L 596 372 L 622 430 L 580 492 L 606 554",
            [
                "M 632 58 L 574 90 L 590 124 L 538 154",
                "M 654 204 L 710 178 L 694 144 L 750 120",
                "M 622 430 L 564 460 L 580 494 L 528 520",
            ],
        ),
    ]
    far_bolts = [
        ("M 826 -10 L 794 52 L 830 94 L 788 140 L 816 188 L 774 236 L 802 286 L 760 336", 3.2, .5),
        ("M 794 52 L 852 80 L 836 112 L 878 136", 1.8, .32),
    ]

    add(
        '<svg xmlns="http://www.w3.org/2000/svg" width="880" height="1450" '
        'viewBox="0 0 880 1450" font-family="DejaVu Sans Mono, ui-monospace, '
        'SFMono-Regular, Menlo, Consolas, monospace" role="img">'
    )
    add(
        "<title>FlyPhantomFly</title>"
        "<desc>a winged android phantom drawn in ascii, purple eyes glowing, "
        "over an icy mountain. i break android phones, mostly on purpose.</desc>"
    )
    add(
        "<style>@media (prefers-reduced-motion: reduce){"
        ".strike{display:none}"
        "#phantom-jolt{transform:none !important}}"
        "</style>"
    )
    add(
        '''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#081831"/><stop offset=".55" stop-color="#0A1526"/><stop offset="1" stop-color="#070F1B"/>
</linearGradient>
<linearGradient id="art" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#E6F8FF"/><stop offset=".5" stop-color="#8FC7E8"/><stop offset="1" stop-color="#2F789F"/>
</linearGradient>
<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#BFE6FA" stop-opacity="0"/><stop offset=".5" stop-color="#BFE6FA" stop-opacity=".08"/><stop offset="1" stop-color="#BFE6FA" stop-opacity="0"/>
</linearGradient>
<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#1D5180"/><stop offset="1" stop-color="#2F789F"/>
</linearGradient>
<radialGradient id="scrim" cx=".5" cy=".5" r=".5">
  <stop offset="0" stop-color="#081831" stop-opacity=".94"/>
  <stop offset=".55" stop-color="#081831" stop-opacity=".82"/>
  <stop offset="1" stop-color="#081831" stop-opacity="0"/>
</radialGradient>
<radialGradient id="eye">
  <stop offset="0" stop-color="#FFFFFF"/><stop offset=".3" stop-color="#E9D5FF"/><stop offset=".7" stop-color="#A855F7" stop-opacity=".75"/><stop offset="1" stop-color="#7C3AED" stop-opacity="0"/>
</radialGradient>
<linearGradient id="bolt" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#E9D5FF"/><stop offset="1" stop-color="#A855F7"/>
</linearGradient>
<radialGradient id="flash" cx=".5" cy=".45" r=".55">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset=".45" stop-color="#E9D5FF" stop-opacity=".22"/><stop offset="1" stop-color="#7C3AED" stop-opacity="0"/>
</radialGradient>
<filter id="boltGlow" x="-30%" y="-30%" width="160%" height="160%">
  <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="soft" x="-10%" y="-10%" width="120%" height="120%">
  <feGaussianBlur stdDeviation="1.1" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="eyeGlow" x="-200%" y="-200%" width="500%" height="500%">
  <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<clipPath id="matrixclip"><rect x="124" y="1078" width="636" height="86"/></clipPath>
</defs>'''
    )
    add('<rect width="880" height="1450" fill="url(#bg)"/>')

    add('<g stroke="#2F789F" opacity=".04">')
    for x in range(0, 880, 44):
        add(f'<line x1="{x}" y1="0" x2="{x}" y2="1450"/>')
    for y in range(0, 1450, 44):
        add(f'<line x1="0" y1="{y}" x2="880" y2="{y}"/>')
    add("</g>")

    stars = [
        (74, 92, 1.6, 4.2, 0.0), (118, 158, 1.2, 5.1, 1.3), (92, 300, 1.4, 6.0, 2.2),
        (760, 86, 1.7, 4.8, .7), (812, 146, 1.2, 5.6, 2.9), (788, 250, 1.3, 6.4, 1.7),
        (66, 470, 1.3, 5.4, 3.1), (814, 468, 1.5, 4.6, .4), (150, 548, 1.1, 6.8, 2.4),
        (734, 552, 1.2, 5.9, 1.1),
    ]
    for x, y, r, dur, beg in stars:
        add(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="#BFE6FA">'
            f'<animate attributeName="opacity" values=".12;.75;.12" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
            "</circle>"
        )

    # the storm sits behind the header, the phantom and the scrim
    add('<g class="strike" opacity="0">')
    add(flicker(flash_vals, flash_keys))
    add('<rect width="880" height="620" fill="url(#flash)"/>')
    add("</g>")

    for i, (main, branches) in enumerate(strike_bolts):
        vals, keys = pulse([STRIKE_TIMES[i]], BOLT_PULSE)
        add(f'<g class="strike" id="strike-bolt-{i}" opacity="0">')
        add(flicker(vals, keys))
        add('<g fill="none" stroke="url(#bolt)" stroke-linejoin="round" stroke-linecap="round" filter="url(#boltGlow)">')
        add(f'<path d="{main}" stroke-width="6" opacity=".5"/>')
        for d in branches:
            add(f'<path d="{d}" stroke-width="2.6" opacity=".32"/>')
        add("</g>")
        add('<g fill="none" stroke="#FFFFFF" stroke-linejoin="round" stroke-linecap="round">')
        add(f'<path d="{main}" stroke-width="1.8"/>')
        for d in branches:
            add(f'<path d="{d}" stroke-width="1" opacity=".8"/>')
        add("</g></g>")

    # a distant flicker on its own clock, so the rhythm stays uneven
    far_vals, far_keys = pulse([FAR_SLOT], FAR_PULSE, FAR_DUR)
    add('<g class="strike" id="strike-far" opacity="0">')
    add(flicker(far_vals, far_keys, FAR_DUR))
    add('<g fill="none" stroke="#BFE6FA" stroke-linejoin="round" stroke-linecap="round" filter="url(#boltGlow)">')
    for d, w, op in far_bolts:
        add(f'<path d="{d}" stroke-width="{w}" opacity="{op}"/>')
    add("</g></g>")

    txt(40, 26, "FlyPhantomFly", "#8B949E", 9.5, ls=2)
    txt(840, 26, "PARROT OS 7.4  /  CPH2487  /  ANDROID 16", "#8B949E", 8.5, anchor="end", ls=1.2)
    rule(38, op=.55)

    add("<g>")
    add('<animateTransform attributeName="transform" type="translate" values="0 0; 0 -4; 0 0" dur="6.8s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines="0.4 0 0.6 1;0.4 0 0.6 1"/>')
    add("<g>")
    add(f'<animateTransform attributeName="transform" type="rotate" values="-0.35 {cx} {cy}; 0.35 {cx} {cy}; -0.35 {cx} {cy}" dur="11s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines="0.4 0 0.6 1;0.4 0 0.6 1"/>')
    add(f'<g transform="translate({cx} {cy})">')
    add("<g>")
    add('<animateTransform attributeName="transform" type="scale" values="1 1; 1.012 1.025; 1 1" dur="3.6s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines="0.4 0 0.6 1;0.4 0 0.6 1"/>')
    add(f'<g transform="translate({-cx} {-cy})">')

    edge_chars = set("█▀▄")

    # the silhouette takes the hit; every strike knocks it another way
    add('<g id="phantom-jolt">')
    jolt_vals, jolt_keys = jolt(STRIKE_TIMES, strike_jolts)
    add(
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="{jolt_vals}" keyTimes="{jolt_keys}" dur="{CYCLE}s" '
        'repeatCount="indefinite"/>'
    )
    add(f'<g transform="translate({ax:.1f},{ay})">')
    add('<g fill="#1D5180" opacity=".65" filter="url(#soft)">')
    for i, line in enumerate(art):
        fill_line = "".join(ch if ch not in edge_chars and ch != " " else " " for ch in line)
        if fill_line.strip():
            add(
                f'<text x="0" y="{i * lh:.1f}" xml:space="preserve" '
                f'font-size="{fs}">{html.escape(fill_line, quote=False)}</text>'
            )
    add("</g>")
    add('<g fill="url(#art)" filter="url(#soft)">')
    for i, line in enumerate(art):
        edge_line = "".join(ch if ch in edge_chars else " " for ch in line)
        if edge_line.strip():
            add(
                f'<text x="0" y="{i * lh:.1f}" xml:space="preserve" '
                f'font-size="{fs}">{html.escape(edge_line, quote=False)}</text>'
            )
    add("</g>")

    # the same trace, lit solid white for a frame or two, on the timer;
    # kept inside the art translate so it lands exactly on the silhouette
    add('<g class="strike" id="strike-white" opacity="0">')
    add(flicker(flash_vals, flash_keys))
    add('<g fill="#E9D5FF" opacity=".7" filter="url(#soft)">')
    for i, line in enumerate(art):
        fill_line = "".join(ch if ch not in edge_chars and ch != " " else " " for ch in line)
        if fill_line.strip():
            add(
                f'<text x="0" y="{i * lh:.1f}" xml:space="preserve" '
                f'font-size="{fs}">{html.escape(fill_line, quote=False)}</text>'
            )
    add("</g>")
    add('<g fill="#FFFFFF" filter="url(#soft)">')
    for i, line in enumerate(art):
        edge_line = "".join(ch if ch in edge_chars else " " for ch in line)
        if edge_line.strip():
            add(
                f'<text x="0" y="{i * lh:.1f}" xml:space="preserve" '
                f'font-size="{fs}">{html.escape(edge_line, quote=False)}</text>'
            )
    add("</g></g>")
    add("</g>")

    add("<g>")
    add('<animate attributeName="opacity" values="1;1;0;1;1" keyTimes="0;.93;.945;.96;1" dur="6.4s" repeatCount="indefinite"/>')
    for gx, gy in ((50.8, 16.3), (72.9, 15.2)):
        ex = ax + gx * cw
        ey = ay + gy * lh
        add(
            f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="13" fill="url(#eye)" filter="url(#eyeGlow)">'
            '<animate attributeName="opacity" values=".7;1;.7" dur="3.2s" repeatCount="indefinite"/></circle>'
        )
        add(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="4.6" fill="#FBF0FF"/>')
    add("</g>")
    add("</g>")

    add('<ellipse cx="440" cy="366" rx="290" ry="86" fill="url(#scrim)"/>')

    # PhantomThreads arrives with each strike and cycles the five spots
    for i, strike_at in enumerate(STRIKE_TIMES):
        wx, wy, angle, size, spacing = word_placements[i % len(word_placements)]
        vals, keys = pulse([strike_at], WORD_PULSE)
        sw = round(size * 0.11, 1)
        add(f'<g class="strike" id="strike-word-{i}" opacity="0">')
        add(flicker(vals, keys))
        add(f'<g transform="rotate({angle} {wx} {wy})">')
        add(
            f'<text x="{wx}" y="{wy}" text-anchor="middle" font-size="{size}" '
            f'font-weight="bold" letter-spacing="{spacing}" fill="#A855F7" '
            f'opacity=".9" filter="url(#eyeGlow)">PhantomThreads</text>'
        )
        add(
            f'<text x="{wx}" y="{wy}" text-anchor="middle" font-size="{size}" '
            f'font-weight="bold" letter-spacing="{spacing}" fill="#FFFFFF" '
            f'stroke="#081831" stroke-width="{sw}" paint-order="stroke">'
            "PhantomThreads</text>"
        )
        add("</g></g>")

    txt(cx, 336, "FlyPhantomFly", "#E6EDF3", 36, anchor="middle", ls=-.5)
    txt(cx, 366, "i break android phones, mostly on purpose.", "#C9D1D9", 13, anchor="middle")
    txt(cx, 386, "KERNELSU / NEOZYGISK / VECTOR / SELINUX ENFORCING", "#8B949E", 8, anchor="middle", ls=1.5)
    add("</g></g></g></g></g>")

    rule(590)
    txt(40, 608, "$ adb shell getprop ro.build.version.release", "#2F789F", 9.5)
    txt(824, 608, "16", "#E6EDF3", 9.5, anchor="end")
    add(
        '<rect x="830" y="600" width="7" height="10" fill="#2F789F">'
        '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.49;.5;1" dur="1.1s" repeatCount="indefinite"/></rect>'
    )

    rule(640)
    label(668, "CURRENTLY", "FOUR THINGS ON THE BENCH")
    cols = [
        (40, "android-re-mcp", "97 tools for android re", "decompile · hook · trace · patch", "MCP SERVER"),
        (250, "jadx-emu", "dalvik in a jadx plugin", "strings · hidden dex · native", "JADX EXTENSION"),
        (460, "dexfile-cli", "dex surgery, from the cli", "info · patch · merge · validate", "CLI"),
        (670, "llm research", "small models, abliterated", "evals · ablation · injection", "SIDE QUEST"),
    ]
    for x, name, d1, d2, tag in cols:
        txt(x, 708, name, "#E6EDF3", 15)
        txt(x, 732, d1, "#C9D1D9", 9)
        txt(x, 747, d2, "#8B949E", 8.5)
        txt(x, 771, tag, "#2F789F", 7, ls=1.5)
    for x in (230, 440, 650):
        add(f'<line x1="{x}" y1="690" x2="{x}" y2="778" stroke="#1D5180" opacity=".3"/>')
    txt(40, 806, "also: pairip vm / dexprotector / packers that fight back", "#8B949E", 9)
    txt(840, 806, "sooner or later everything confesses", "#8B949E", 9, anchor="end")

    rule(840)
    label(880, "THE NUMBERS", "LAST 12 MONTHS / UPDATED NIGHTLY")
    nums = [
        (str(total), "CONTRIBUTIONS / 12 MO"),
        (str(repos), "PUBLIC REPOS"),
        (str(TOOLS), "MCP TOOLS"),
        (str(longest), "LONGEST STREAK"),
    ]
    for i, (n, lab) in enumerate(nums):
        x = 140 + i * 200
        add('<g opacity="1"><animate attributeName="opacity" values="0;1" dur=".7s" begin=".1s" fill="freeze"/>')
        txt(x, 952, n, "#E6EDF3", 42, anchor="middle", ls=-1)
        txt(x, 974, lab, "#8B949E", 8.5, anchor="middle", ls=1.2)
        add("</g>")
    for x in (240, 440, 640):
        add(f'<line x1="{x}" y1="912" x2="{x}" y2="984" stroke="#1D5180" opacity=".25"/>')
    txt(cx, 1002, f"{active} ACTIVE DAYS  /  {per_day} PER DAY  /  {len(langs)} LANGUAGES", "#8B949E", 8.5, anchor="middle", ls=1.2)
    rule(1016)

    label(1046, "CONTRIBUTION MATRIX", None)
    txt(740, 1046, "LESS", "#8B949E", 7.5, anchor="end", ls=1)
    for i, color in enumerate(["#0C1E33", "#12395A", "#1D5180", "#2F789F", "#6FA8C9"]):
        add(f'<rect x="{748 + i * 9}" y="1038" width="7" height="7" rx="1" fill="{color}"/>')
    txt(800, 1046, "MORE", "#8B949E", 7.5, ls=1)

    month_names = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    month_marks = []
    seen = set()
    last = -9
    for i, week in enumerate(weeks):
        day = week["contributionDays"][0]["date"]
        key = (int(day[:4]), int(day[5:7]))
        if key not in seen:
            seen.add(key)
            if i - last >= 4:
                month_marks.append((i, month_names[key[1] - 1]))
                last = i
    cell = 636 / len(weeks)
    for wi, name in month_marks:
        txt(124 + wi * cell, 1070, name.upper(), "#8B949E", 7.5, ls=1)

    for wi, week in enumerate(weeks):
        for di, day in enumerate(week["contributionDays"]):
            add(f'<rect x="{124 + wi * cell:.1f}" y="{1078 + di * cell:.1f}" width="{cell - 3:.1f}" height="{cell - 3:.1f}" rx="1.5" fill="{heat(day["contributionCount"])}"/>')

    for di, name in ((1, "mon"), (3, "wed"), (5, "fri")):
        txt(108, 1078 + di * cell + 8, name, "#8B949E", 7, anchor="end", ls=.5)

    lastx = 124 + (len(weeks) - 1) * cell - 1
    add(
        f'<rect x="{lastx:.1f}" y="1077" width="{cell + 1:.1f}" height="{7 * cell + 1:.1f}" fill="none" stroke="#2F789F" stroke-width="1" opacity=".85">'
        '<animate attributeName="opacity" values=".25;.9;.25" dur="3.8s" repeatCount="indefinite"/></rect>'
    )

    add('<g clip-path="url(#matrixclip)">')
    add('<rect x="-120" y="1078" width="120" height="86" fill="url(#sweep)">')
    add('<animateTransform attributeName="transform" type="translate" values="0 0; 760 0" dur="16s" repeatCount="indefinite"/>')
    add("</rect></g>")
    rule(1190)

    label(1220, "LANGUAGES / BY BYTES", f"{len(langs)} LANGUAGES")
    for i, (name, pct) in enumerate(langs):
        y = 1246 + i * 19
        txt(40, y + 4, name, "#C9D1D9", 9)
        add(f'<rect x="130" y="{y - 3}" width="580" height="6" fill="#0C1E33"/>')
        w = 580 * pct / top_pct
        add(
            f'<rect x="130" y="{y - 3}" width="{w:.1f}" height="6" fill="url(#bar)">'
            f'<animate attributeName="width" from="0" to="{w:.1f}" dur="1.1s" begin="{.1 + i * .08:.2f}s" fill="freeze"/></rect>'
        )
        txt(760, y + 4, f"{pct:.1f}%", "#8B949E", 8, anchor="end")
    rule(1370)

    txt(cx, 1394, "parrot os 7.4 on metal · the rebuild script is around here somewhere, if only i could find it.", "#8B949E", 8.5, anchor="middle")
    txt(40, 1428, "$ exit", "#2F789F", 18)
    add(
        '<rect x="108" y="1414" width="9" height="16" fill="#2F789F">'
        '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.49;.5;1" dur="1.1s" repeatCount="indefinite"/></rect>'
    )
    txt(cx, 1424, "my phone often hates me", "#C9D1D9", 8.5, anchor="middle")
    txt(840, 1424, "curiosity > warranty", "#C9D1D9", 8.5, anchor="end")
    add("</svg>")

    render_activity(days, total, active, per_day, longest)

    OUT_PATH.write_text("\n".join(svg) + "\n")
    print(f"wrote {OUT_PATH.relative_to(ROOT)} ({OUT_PATH.stat().st_size} bytes)")
    print(f"{total} contributions / {active} active days / {longest} longest / {repos} repos")
    print(", ".join(f"{name} {pct:.1f}%" for name, pct in langs))


if __name__ == "__main__":
    main()
