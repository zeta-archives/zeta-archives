import base64
import hashlib
import html
import math
import os
from datetime import datetime, timezone
from io import BytesIO

import requests
from PIL import Image, ImageEnhance, ImageOps

GH_USERNAME = os.environ["GH_USERNAME"]
GH_TOKEN = os.environ["GH_TOKEN"]

# Pick your avatar style (change this one word and re-run the workflow):
#   "green_hd"    -> High-res 38x38 Commit Grid green mosaic (sharper & contrast-balanced)
#   "color_pixel" -> High-res 38x38 square mosaic using your avatar's real colors
#   "crisp_ring"  -> Crisp original HD avatar inside an animated green commit-square ring
AVATAR_MODE = "color_pixel"

GREENS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
WAFFLE_COLORS = ["#39d353", "#26a641", "#006d32", "#0e4429", "#8b949e"]
BG = "#0b100d"
BORDER = "#1b2e22"
FONT = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

BAYER_4X4 = [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5],
]

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
}

COMMON_STYLE = """
<style>
  @keyframes popIn {
    0% { opacity: 0; transform: scale(0.45); }
    100% { opacity: 1; transform: scale(1); }
  }
  @keyframes fadeSlide {
    0% { opacity: 0; transform: translateY(4px); }
    100% { opacity: 1; transform: translateY(0); }
  }
  .pop { opacity: 0; transform-box: fill-box; transform-origin: center; animation: popIn 0.55s ease-out both; }
  .line { opacity: 0; animation: fadeSlide 0.6s ease-out both; }
</style>
"""

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    bio
    location
    company
    avatarUrl(size: 320)
    websiteUrl
    socialAccounts(first: 4) {
      nodes {
        provider
        url
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
    pinnedItems(first: 4, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          stargazerCount
          primaryLanguage { name color }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
    }
  }
}
"""


def esc(s):
    return html.escape(str(s or ""), quote=True)


def fmt_num(n):
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def truncate(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def short_hash(seed):
    return hashlib.sha1(seed.encode()).hexdigest()[:7]


def fetch_github_data():
    resp = requests.post(
        "https://api.github.com/graphql",
        json={"query": GRAPHQL_QUERY, "variables": {"login": GH_USERNAME}},
        headers={"Authorization": f"bearer {GH_TOKEN}"},
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()
    if "errors" in payload:
        raise RuntimeError(f"GitHub GraphQL error: {payload['errors']}")
    return payload["data"]["user"]


def fetch_avatar(url):
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        return Image.open(BytesIO(r.content)).convert("RGB")
    except Exception:
        return Image.new("RGB", (200, 200), color=(38, 166, 65))


def compute_streaks(weeks):
    days = [
        (d["date"], d["contributionCount"])
        for w in weeks
        for d in w["contributionDays"]
    ]
    longest, l_start, l_end = 0, None, None
    cur, c_start, c_end = 0, None, None
    for d_str, cnt in days:
        if cnt > 0:
            if cur == 0:
                c_start = d_str
            cur += 1
            c_end = d_str
            if cur > longest:
                longest, l_start, l_end = cur, c_start, c_end
        else:
            cur, c_start, c_end = 0, None, None

    active, a_start, a_end = 0, None, None
    if days:
        idx = len(days) - 1
        if days[idx][1] == 0 and idx > 0 and days[idx - 1][1] > 0:
            idx -= 1
        if days[idx][1] > 0:
            a_end = days[idx][0]
            while idx >= 0 and days[idx][1] > 0:
                a_start = days[idx][0]
                active += 1
                idx -= 1

    def fmt_range(s, e):
        if not s or not e:
            return "No active streak"
        ds = datetime.strptime(s, "%Y-%m-%d").strftime("%b %d")
        de = datetime.strptime(e, "%Y-%m-%d").strftime("%b %d, %Y")
        return f"{ds} – {de}"

    return (active, fmt_range(a_start, a_end)), (longest, fmt_range(l_start, l_end))


def mini_grid_icon(x, y, size=4, gap=1.5):
    shades = [4, 2, 3, 1, 4, 2, 3, 1, 4]
    out = []
    for i in range(9):
        r, c = divmod(i, 3)
        out.append(
            f'<rect x="{x + c * (size + gap):.1f}" y="{y + r * (size + gap):.1f}" '
            f'width="{size}" height="{size}" rx="1" fill="{GREENS[shades[i]]}"/>'
        )
    return "".join(out)


def header_progress_bar(x, y, count=18, size=6, gap=3, base_delay=0.0):
    out = []
    for i in range(count):
        col = GREENS[1 + (i % 4)] if i < count - 2 else GREENS[4]
        delay = base_delay + i * 0.05
        out.append(
            f'<rect x="{x + i * (size + gap)}" y="{y}" width="{size}" height="{size}" rx="1.5" '
            f'fill="{col}" class="pop" style="animation-delay:{delay:.2f}s"/>'
        )
    return "".join(out)


def legend_squares(x, y):
    out = [f'<text x="{x}" y="{y + 7}" fill="#7d8590" font-size="9" font-family="{FONT}">Less</text>']
    for i, c in enumerate(GREENS):
        out.append(f'<rect x="{x + 28 + i * 10}" y="{y}" width="8" height="8" rx="1.5" fill="{c}"/>')
    out.append(f'<text x="{x + 82}" y="{y + 7}" fill="#7d8590" font-size="9" font-family="{FONT}">More</text>')
    return "".join(out)


def render_avatar_svg(avatar_img, mode=AVATAR_MODE, grid=38):
    if mode == "crisp_ring":
        hd = avatar_img.convert("RGB").resize((220, 220), Image.Resampling.LANCZOS)
        buf = BytesIO()
        hd.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        ring = []
        cx, cy, radius = 135.0, 127.0, 99.0
        for i in range(36):
            ang = (2 * math.pi * i) / 36 - math.pi / 2
            x = cx + radius * math.cos(ang) - 4.0
            y = cy + radius * math.sin(ang) - 4.0
            ring.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="8" height="8" rx="2" '
                f'fill="{GREENS[1 + (i % 4)]}" class="pop" style="animation-delay:{i * 0.025:.2f}s"/>'
            )
        return (
            '<defs><clipPath id="avClip"><circle cx="135" cy="127" r="90"/></clipPath></defs>'
            + "".join(ring)
            + f'<image href="data:image/png;base64,{b64}" x="45" y="37" width="180" height="180" '
              'clip-path="url(#avClip)" preserveAspectRatio="xMidYMid slice"/>'
            + '<circle cx="135" cy="127" r="90" fill="none" stroke="#39d353" stroke-width="1.5" stroke-opacity="0.45"/>'
        )

    img = avatar_img.convert("RGB")
    cx = cy = (grid - 1) / 2.0
    r_max = grid / 2.0 - 0.1
    total_px = 200.0
    step = total_px / grid
    gap = max(0.55, step * 0.13)
    cell = step - gap
    ax0, ay0 = 35.0, 27.0
    rects = []

    if mode == "color_pixel":
        img = ImageEnhance.Contrast(img).enhance(1.12)
        img = ImageEnhance.Sharpness(img).enhance(1.4)
        small = img.resize((grid, grid), Image.Resampling.LANCZOS)
        px = small.load()
        for r in range(grid):
            for c in range(grid):
                if math.hypot(c - cx, r - cy) > r_max:
                    continue
                R, G, B = px[c, r]
                delay = (r + c) * 0.015
                rects.append(
                    f'<rect x="{ax0 + c * step:.1f}" y="{ay0 + r * step:.1f}" '
                    f'width="{cell:.1f}" height="{cell:.1f}" rx="1.1" fill="#{R:02x}{G:02x}{B:02x}" '
                    f'class="pop" style="animation-delay:{delay:.2f}s"/>'
                )
        return "".join(rects)

    # Default: "green_hd" (38x38 adaptive-contrast GitHub-green mosaic with light Bayer dithering)
    img = ImageOps.autocontrast(img, cutoff=1)
    img = ImageEnhance.Contrast(img).enhance(1.25)
    img = ImageEnhance.Sharpness(img).enhance(1.6)
    gray = img.convert("L").resize((grid, grid), Image.Resampling.LANCZOS)
    px = gray.load()
    vals = sorted(
        px[c, r] for r in range(grid) for c in range(grid) if math.hypot(c - cx, r - cy) <= r_max
    )
    n = len(vals)
    cuts = [vals[int(n * p)] for p in (0.16, 0.36, 0.58, 0.80)]
    for i in range(1, 4):
        if cuts[i] <= cuts[i - 1]:
            cuts[i] = min(254, cuts[i - 1] + 1)

    for r in range(grid):
        for c in range(grid):
            if math.hypot(c - cx, r - cy) > r_max:
                continue
            dither = (BAYER_4X4[r % 4][c % 4] / 16.0 - 0.5) * 14.0
            v = px[c, r] + dither
            lvl = sum(1 for t in cuts if v > t)
            delay = (r + c) * 0.015
            rects.append(
                f'<rect x="{ax0 + c * step:.1f}" y="{ay0 + r * step:.1f}" '
                f'width="{cell:.1f}" height="{cell:.1f}" rx="1.1" fill="{GREENS[lvl]}" '
                f'class="pop" style="animation-delay:{delay:.2f}s"/>'
            )
    return "".join(rects)


def build_hero(user, avatar_img):
    W, H = 850, 260
    avatar_svg = render_avatar_svg(avatar_img, mode=AVATAR_MODE)

    display_name = (user["name"] or user["login"]).upper()
    cols = []
    for ch in display_name:
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for c_idx in range(len(glyph[0])):
            cols.append([glyph[r_idx][c_idx] == "1" for r_idx in range(7)])
        cols.append([False] * 7)
    if cols:
        cols.pop()

    nx0, ny0, max_w = 290, 62, 520
    step = min(9.0, max_w / max(len(cols), 1))
    sq = max(2.5, step - 1.5)
    name_rects = []
    for ci, col_bits in enumerate(cols):
        for ri, on in enumerate(col_bits):
            x, y = nx0 + ci * step, ny0 + ri * step
            if on:
                shade = GREENS[2 + ((ci * 3 + ri) % 3)]
                delay = 0.2 + ci * 0.025 + ri * 0.02
                name_rects.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{sq:.1f}" height="{sq:.1f}" rx="1.2" '
                    f'fill="{shade}" class="pop" style="animation-delay:{delay:.2f}s"/>'
                )
            else:
                name_rects.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{sq:.1f}" height="{sq:.1f}" rx="1.2" fill="#121c15"/>'
                )

    bio = truncate(user["bio"] or "Developer building on GitHub", 56)
    loc = truncate(user["location"] or "", 36)
    login = user["login"]
    loc_svg = f'<text x="290" y="198" fill="#8b949e" font-size="13" font-family="{FONT}">⌖ {esc(loc)}</text>' if loc else ""
    handle_y = 222 if loc else 202

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  <circle cx="135" cy="127" r="102" fill="#0d1510" stroke="#182a1e" stroke-width="1"/>
  {avatar_svg}
  <text x="290" y="45" fill="#7d8590" font-size="13" font-family="{FONT}">~/{esc(login)} $ whoami</text>
  {"".join(name_rects)}
  {legend_squares(705, 134)}
  <text x="290" y="172" fill="#e6edf3" font-size="18" font-weight="700" font-family="{FONT}">{esc(bio)}</text>
  {loc_svg}
  <text x="290" y="{handle_y}" fill="#26a641" font-size="13" font-family="{FONT}">@{esc(login)}</text>
</svg>'''


def build_about(user, top_langs, total_contribs, repo_count):
    W, H = 850, 215
    lang_str = ", ".join(l[0] for l in top_langs[:3]) or "Code"
    bio_line = truncate(user["bio"] or f"Building open-source projects as @{user['login']}", 64)
    work_line = f"Working at {user['company'].strip()}" if user.get("company") else f"Maintaining {repo_count} public repositories"
    year = datetime.now(timezone.utc).year
    commits = [
        (short_hash(user["login"] + "head"), "(HEAD -> main) ", bio_line, "now"),
        (short_hash(user["login"] + lang_str), "", f"Writing {lang_str}", str(year)),
        (short_hash(user["login"] + work_line), "", truncate(work_line, 64), "work"),
        (short_hash(user["login"] + str(total_contribs)), "", f"{total_contribs:,} contributions in the last year", "last 12 months"),
    ]
    rows = []
    for idx, (h, branch, msg, meta) in enumerate(commits):
        y = 112 + idx * 27
        delay = 0.2 + idx * 0.2
        line_seg = f'<line x1="36" y1="{y + 5}" x2="36" y2="{y + 22}" stroke="#1f3b27" stroke-width="1.5"/>' if idx < 3 else ""
        branch_tspan = f'<tspan fill="#39d353" font-weight="600">{esc(branch)}</tspan>' if branch else ""
        rows.append(f'''<g class="line" style="animation-delay:{delay:.2f}s">
      <circle cx="36" cy="{y - 4}" r="3.5" fill="{GREENS[4 if idx == 0 else 3]}"/>
      {line_seg}
      <text x="54" y="{y}" font-size="13" font-family="{FONT}">
        <tspan fill="#26a641">{h}</tspan>
        <tspan fill="#e6edf3"> </tspan>{branch_tspan}<tspan fill="#e6edf3">{esc(msg)}</tspan>
      </text>
      <text x="822" y="{y}" text-anchor="end" fill="#6e7681" font-size="12" font-family="{FONT}">{esc(meta)}</text>
    </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(24, 21)}
  <text x="48" y="34" fill="#e6edf3" font-size="15" font-weight="700" font-family="{FONT}">About</text>
  <text x="108" y="34" fill="#6e7681" font-size="13" font-family="{FONT}">git log --graph</text>
  {header_progress_bar(660, 26, 18, 6, 3, 0.1)}
  <line x1="20" y1="52" x2="830" y2="52" stroke="{BORDER}"/>
  <text x="28" y="79" fill="#6e7681" font-size="12" font-family="{FONT}">$ git log --graph --oneline --decorate</text>
  {"".join(rows)}
</svg>'''


def build_stats(stats):
    W, H = 418, 290
    items = [
        ("Commits", stats["commits"]),
        ("PRs", stats["prs"]),
        ("Issues", stats["issues"]),
        ("Stars", stats["stars"]),
        ("Repos", stats["repos"]),
    ]
    max_log = max([math.log10(v + 1) for _, v in items] + [1.0])
    bars = []
    base_y, sq, gap, max_rows = 240, 10, 2.5, 12
    for idx, (label, val) in enumerate(items):
        bx = 34 + idx * 75
        rows_count = max(1, int(round((math.log10(val + 1) / max_log) * max_rows))) if val > 0 else 1
        for r in range(rows_count):
            y = base_y - (r + 1) * (sq + gap)
            shade_idx = min(4, 1 + int((r / max(rows_count - 1, 1)) * 3))
            for c in range(3):
                delay = 0.15 + idx * 0.12 + r * 0.04
                bars.append(
                    f'<rect x="{bx + c * (sq + gap):.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" '
                    f'fill="{GREENS[shade_idx]}" class="pop" style="animation-delay:{delay:.2f}s"/>'
                )
        top_y = base_y - rows_count * (sq + gap) - 8
        bars.append(
            f'<text x="{bx + 17:.1f}" y="{top_y:.1f}" text-anchor="middle" fill="#e6edf3" '
            f'font-size="13" font-weight="700" font-family="{FONT}">{fmt_num(val)}</text>'
        )
        bars.append(
            f'<text x="{bx + 17:.1f}" y="258" text-anchor="middle" fill="#7d8590" '
            f'font-size="11" font-family="{FONT}">{label}</text>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(22, 20)}
  <text x="46" y="33" fill="#e6edf3" font-size="15" font-weight="700" font-family="{FONT}">Stats</text>
  <text x="102" y="33" fill="#6e7681" font-size="12" font-family="{FONT}">last 12 months</text>
  <line x1="20" y1="50" x2="398" y2="50" stroke="{BORDER}"/>
  {"".join(bars)}
  <text x="209" y="278" text-anchor="middle" fill="#484f58" font-size="10" font-family="{FONT}">log scale</text>
</svg>'''


def build_languages(top_langs):
    W, H = 418, 290
    if not top_langs:
        top_langs = [("Markdown", 100)]
    counts = [v for _, v in top_langs[:5]]
    total = sum(counts) or 1
    raw = [c * 100 / total for c in counts]
    pcts = [int(math.floor(x)) for x in raw]
    rem = 100 - sum(pcts)
    for i in sorted(range(len(counts)), key=lambda k: raw[k] - pcts[k], reverse=True)[:rem]:
        pcts[i] += 1

    cell_colors = []
    for i, p in enumerate(pcts):
        cell_colors.extend([WAFFLE_COLORS[i % len(WAFFLE_COLORS)]] * p)

    waffle = []
    wx0, wy0, sq, gap = 26, 74, 15, 3
    for idx in range(100):
        col, row = divmod(idx, 10)
        delay = 0.12 + (col * 10 + row) * 0.012
        waffle.append(
            f'<rect x="{wx0 + col * (sq + gap)}" y="{wy0 + row * (sq + gap)}" width="{sq}" height="{sq}" rx="2.5" '
            f'fill="{cell_colors[idx]}" class="pop" style="animation-delay:{delay:.2f}s"/>'
        )

    legend = []
    for i, ((name, _), pct) in enumerate(zip(top_langs[:5], pcts)):
        ly = 88 + i * 32
        legend.append(f'''<g>
      <rect x="224" y="{ly - 10}" width="11" height="11" rx="2" fill="{WAFFLE_COLORS[i]}"/>
      <text x="243" y="{ly}" fill="#e6edf3" font-size="12" font-family="{FONT}">{esc(truncate(name, 13))}</text>
      <text x="394" y="{ly}" text-anchor="end" fill="#8b949e" font-size="12" font-family="{FONT}">{pct}%</text>
    </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(22, 20)}
  <text x="46" y="33" fill="#e6edf3" font-size="15" font-weight="700" font-family="{FONT}">Languages</text>
  <text x="142" y="33" fill="#6e7681" font-size="12" font-family="{FONT}">by repository</text>
  <line x1="20" y1="50" x2="398" y2="50" stroke="{BORDER}"/>
  {"".join(waffle)}
  {"".join(legend)}
  <text x="26" y="274" fill="#484f58" font-size="10" font-family="{FONT}">1 square = 1%</text>
</svg>'''


def build_contributions(weeks, total_contribs, streaks):
    W, H = 850, 252
    (cur_days, cur_range), (long_days, long_range) = streaks
    gx0, gy0, sq, gap = 26, 92, 9, 2.2
    cells, months = [], []
    seen_month, first_date = None, None
    lvl_map = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    for wi, week in enumerate(weeks[-53:]):
        for di, day in enumerate(week["contributionDays"]):
            d_str = day["date"]
            if not first_date:
                first_date = d_str
            if di == 0:
                m_lbl = datetime.strptime(d_str, "%Y-%m-%d").strftime("%b")
                if m_lbl != seen_month:
                    months.append(f'<text x="{gx0 + wi * (sq + gap):.1f}" y="82" fill="#7d8590" font-size="10" font-family="{FONT}">{m_lbl}</text>')
                    seen_month = m_lbl
            lvl = lvl_map.get(day["contributionLevel"], 0)
            delay = 0.08 + wi * 0.025 + di * 0.012
            cells.append(
                f'<rect x="{gx0 + wi * (sq + gap):.1f}" y="{gy0 + di * (sq + gap):.1f}" width="{sq}" height="{sq}" rx="2" '
                f'fill="{GREENS[lvl]}" class="pop" style="animation-delay:{delay:.2f}s"/>'
            )

    span_str = f"{datetime.strptime(first_date, '%Y-%m-%d').strftime('%b %d, %Y')} – Present" if first_date else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(24, 20)}
  <text x="48" y="33" fill="#e6edf3" font-size="15" font-weight="700" font-family="{FONT}">Contributions</text>
  <text x="176" y="33" fill="#6e7681" font-size="12" font-family="{FONT}">last 12 months</text>
  {header_progress_bar(660, 26, 18, 6, 3, 0.2)}
  <line x1="20" y1="50" x2="830" y2="50" stroke="{BORDER}"/>
  {"".join(months)}
  {"".join(cells)}
  <rect x="26" y="186" width="8" height="8" rx="1.5" fill="#39d353"/>
  <text x="40" y="194" fill="#7d8590" font-size="10" font-family="{FONT}">longest streak</text>
  {legend_squares(508, 186)}
  <text x="26" y="226" fill="#8b949e" font-size="12" font-family="{FONT}">{total_contribs:,} contributions in the last year</text>
  <line x1="646" y1="68" x2="646" y2="232" stroke="{BORDER}"/>
  <text x="668" y="88" fill="#7d8590" font-size="11" font-family="{FONT}">Total contributions</text>
  <text x="668" y="112" fill="#e6edf3" font-size="22" font-weight="700" font-family="{FONT}">{total_contribs:,}</text>
  <text x="668" y="126" fill="#484f58" font-size="10" font-family="{FONT}">{esc(span_str)}</text>
  <text x="668" y="150" fill="#7d8590" font-size="11" font-family="{FONT}">Current streak</text>
  <text x="668" y="172" fill="#e6edf3" font-size="19" font-weight="700" font-family="{FONT}">{cur_days} days</text>
  <text x="668" y="185" fill="#484f58" font-size="10" font-family="{FONT}">{esc(cur_range)}</text>
  <text x="668" y="208" fill="#7d8590" font-size="11" font-family="{FONT}">Longest streak</text>
  <text x="668" y="229" fill="#e6edf3" font-size="19" font-weight="700" font-family="{FONT}">{long_days} days</text>
  <text x="668" y="242" fill="#484f58" font-size="10" font-family="{FONT}">{esc(long_range)}</text>
</svg>'''


def build_projects_header():
    W, H = 850, 56
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(24, 20)}
  <text x="48" y="33" fill="#e6edf3" font-size="15" font-weight="700" font-family="{FONT}">Projects</text>
  <text x="132" y="33" fill="#6e7681" font-size="12" font-family="{FONT}">click a card to open it</text>
  {header_progress_bar(660, 25, 18, 6, 3, 0.25)}
</svg>'''


def build_project_card(repo, login, idx):
    W, H = 418, 138
    name = truncate(repo["name"], 28)
    desc = truncate(repo["description"] or "No description provided.", 50)
    lang = (repo.get("primaryLanguage") or {}).get("name") or "Code"
    lang_color = (repo.get("primaryLanguage") or {}).get("color") or "#39d353"
    stars = fmt_num(repo.get("stargazerCount", 0))
    delay = 0.12 + idx * 0.12
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  <g class="line" style="animation-delay:{delay:.2f}s">
    <text x="24" y="34" fill="#e6edf3" font-size="16" font-weight="700" font-family="{FONT}">{esc(name)}</text>
    <text x="24" y="51" fill="#26a641" font-size="11" font-family="{FONT}">github.com/{esc(login)}/{esc(name)}</text>
    {mini_grid_icon(372, 20, size=5.5, gap=2)}
    <text x="24" y="84" fill="#c9d1d9" font-size="12" font-family="{FONT}">{esc(desc)}</text>
    <line x1="24" y1="104" x2="394" y2="104" stroke="#152219"/>
    <circle cx="30" cy="120" r="4" fill="{esc(lang_color)}"/>
    <text x="41" y="124" fill="#8b949e" font-size="11" font-family="{FONT}">{esc(lang)}</text>
    <text x="394" y="124" text-anchor="end" fill="#8b949e" font-size="11" font-family="{FONT}">★ {stars}</text>
  </g>
</svg>'''


def build_link_button(label, idx):
    W, H = 360, 74
    arrow_pts = [(1, 0), (2, 0), (3, 0), (4, 0), (4, 1), (3, 1), (4, 2), (2, 2), (4, 3), (1, 3), (0, 4)]
    arrow = [
        f'<rect x="{298 + c * 6}" y="{22 + r * 6}" width="4.5" height="4.5" rx="1" '
        f'fill="{GREENS[3 if (c + r) % 2 == 0 else 4]}" class="pop" style="animation-delay:{0.15 + idx * 0.12 + c * 0.035:.2f}s"/>'
        for c, r in arrow_pts
    ]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  {mini_grid_icon(24, 21, size=8.5, gap=2.5)}
  <text x="72" y="43" fill="#e6edf3" font-size="18" font-weight="700" font-family="{FONT}">{esc(label)}</text>
  {"".join(arrow)}
</svg>'''


def build_footer(login):
    W, H = 850, 128
    bar = [
        f'<rect x="{26 + i * 18.1:.1f}" y="58" width="13" height="13" rx="2.5" '
        f'fill="{GREENS[2 + (i % 3)] if i < 42 else GREENS[4]}" class="pop" style="animation-delay:{0.1 + i * 0.035:.2f}s"/>'
        for i in range(44)
    ]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  {COMMON_STYLE}
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
  <text x="26" y="38" fill="#8b949e" font-size="13" font-family="{FONT}">$ git push origin main</text>
  {"".join(bar)}
  <text x="26" y="106" fill="#26a641" font-size="13" font-family="{FONT}">Everything up-to-date</text>
  <text x="824" y="106" text-anchor="end" fill="#6e7681" font-size="12" font-family="{FONT}">github.com/{esc(login)}</text>
</svg>'''


def main():
    os.makedirs("assets", exist_ok=True)
    user = fetch_github_data()
    avatar = fetch_avatar(user["avatarUrl"])

    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    total_contribs = cal["totalContributions"]
    streaks = compute_streaks(weeks)

    repos = user["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    repo_count = user["repositories"]["totalCount"]

    lang_totals = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_totals[lname] = lang_totals.get(lname, 0) + edge["size"]
    top_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)

    stats = {
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "stars": total_stars,
        "repos": repo_count,
    }

    pinned = [n for n in user["pinnedItems"]["nodes"] if n]
    featured_repos = pinned[:4] if pinned else [r for r in repos if r["name"].lower() != GH_USERNAME.lower()][:4]

    links = [("GitHub", f"https://github.com/{user['login']}")]
    if user.get("websiteUrl"):
        w_url = user["websiteUrl"].strip()
        if not w_url.startswith(("http://", "https://")):
            w_url = "https://" + w_url
        links.append(("Website", w_url))
    for sa in user.get("socialAccounts", {}).get("nodes", []):
        if len(links) >= 3:
            break
        label = sa["provider"].replace("_", " ").title()
        links.append((label, sa["url"]))

    files = {
        "assets/hero.svg": build_hero(user, avatar),
        "assets/about.svg": build_about(user, top_langs, total_contribs, repo_count),
        "assets/stats.svg": build_stats(stats),
        "assets/languages.svg": build_languages(top_langs),
        "assets/contributions.svg": build_contributions(weeks, total_contribs, streaks),
        "assets/projects_header.svg": build_projects_header(),
        "assets/footer.svg": build_footer(user["login"]),
    }

    for i, repo in enumerate(featured_repos):
        files[f"assets/project_{i + 1}.svg"] = build_project_card(repo, user["login"], i)

    for i, (label, _) in enumerate(links):
        files[f"assets/link_{i + 1}.svg"] = build_link_button(label, i)

    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    proj_rows = []
    for i in range(0, len(featured_repos), 2):
        row_items = []
        for j in range(i, min(i + 2, len(featured_repos))):
            row_items.append(
                f'<a href="{featured_repos[j]["url"]}"><img src="./assets/project_{j + 1}.svg" width="49%" alt="{esc(featured_repos[j]["name"])}" /></a>'
            )
        proj_rows.append("  <p>\n    " + "\n    ".join(row_items) + "\n  </p>")

    link_rows = [
        f'  <p><a href="{url}"><img src="./assets/link_{i + 1}.svg" width="42%" alt="{esc(label)}" /></a></p>'
        for i, (label, url) in enumerate(links)
    ]

    projects_block = ""
    if featured_repos:
        projects_block = (
            '  <p><img src="./assets/projects_header.svg" width="100%" alt="Projects" /></p>\n'
            + "\n".join(proj_rows)
            + "\n"
        )

    readme = f"""<div align="center">

  <p><img src="./assets/hero.svg" width="100%" alt="Profile Header" /></p>

  <p><img src="./assets/about.svg" width="100%" alt="About Git Log" /></p>

  <p>
    <img src="./assets/stats.svg" width="49%" alt="Stats" />
    <img src="./assets/languages.svg" width="49%" alt="Languages" />
  </p>

  <p><img src="./assets/contributions.svg" width="100%" alt="Contributions" /></p>

{projects_block}
{chr(10).join(link_rows)}

  <p><img src="./assets/footer.svg" width="100%" alt="Footer" /></p>

</div>
"""
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(readme)


if __name__ == "__main__":
    main()
