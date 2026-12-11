#!/usr/bin/env python3
"""
Live GitHub Profile Visual System Generator for @sirshivansh.

Fetches real-time user profile, avatar, repositories, byte-weighted language
distribution, pinned systems, and 52-week contribution calendar from the GitHub
REST + GraphQL APIs, then renders 5 high-contrast, large-type, static
obsidian-emerald-cyan SVGs and README.md with zero hardcoded values.
"""

import base64
import json
import math
import os
import re
import socket
import subprocess
import urllib.request
from datetime import datetime
from xml.sax.saxutils import escape

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
README_PATH = os.path.join(ROOT_DIR, "README.md")

USERNAME = (
    os.environ.get("GITHUB_PROFILE_USER")
    or os.environ.get("GITHUB_REPOSITORY_OWNER")
    or "sirshivansh"
)

FONT_SANS = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace"

LANG_COLORS = {
    "TypeScript": "#38BDF8",
    "HTML": "#FB923C",
    "Kotlin": "#C084FC",
    "Jupyter Notebook": "#FDBA74",
    "JavaScript": "#FDE047",
    "Java": "#F59E0B",
    "CSS": "#60A5FA",
    "Python": "#34D399",
    "Shell": "#4ADE80",
    "Dockerfile": "#22D3EE",
    "C++": "#F472B6",
    "C": "#94A3B8",
    "Go": "#22D3EE",
    "Rust": "#FB923C",
}

LANG_BADGES = {
    "TypeScript": "TS",
    "HTML": "&lt;/&gt;",
    "Kotlin": "KT",
    "Jupyter Notebook": "NB",
    "JavaScript": "JS",
    "Java": "JV",
    "CSS": "#",
    "Python": "PY",
    "Shell": "SH",
    "Dockerfile": "DK",
    "C++": "C+",
    "Go": "GO",
    "Rust": "RS",
}


def resolve_token():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


TOKEN = resolve_token()


def _force_ipv4_getaddrinfo():
    orig_getaddrinfo = socket.getaddrinfo

    def ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        return orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)

    socket.getaddrinfo = ipv4_getaddrinfo


_force_ipv4_getaddrinfo()


def http_get_bytes(url, headers=None):
    hdrs = {"User-Agent": f"{USERNAME}-profile-generator/4.0"}
    if headers:
        hdrs.update(headers)
    if TOKEN and "api.github.com" in url:
        hdrs["Authorization"] = f"Bearer {TOKEN}"
    try:
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=6) as resp:
            return resp.read()
    except Exception:
        curl_bin = "curl.exe" if os.name == "nt" else "curl"
        cmd = [curl_bin, "-4", "-sSL", "--max-time", "25"]
        for k, v in hdrs.items():
            cmd.extend(["-H", f"{k}: {v}"])
        cmd.append(url)
        res = subprocess.run(cmd, capture_output=True, timeout=30)
        if res.returncode != 0:
            raise RuntimeError(f"HTTP fetch failed for {url}: {res.stderr.decode(errors='ignore')}")
        return res.stdout


def http_post_json(url, payload):
    body = json.dumps(payload).encode("utf-8")
    hdrs = {
        "User-Agent": f"{USERNAME}-profile-generator/4.0",
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        hdrs["Authorization"] = f"Bearer {TOKEN}"
    try:
        req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
        with urllib.request.urlopen(req, timeout=6) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        curl_bin = "curl.exe" if os.name == "nt" else "curl"
        cmd = [curl_bin, "-4", "-sSL", "--max-time", "25", "-X", "POST"]
        for k, v in hdrs.items():
            cmd.extend(["-H", f"{k}: {v}"])
        cmd.extend(["-d", json.dumps(payload), url])
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=30)
        if res.returncode != 0:
            raise RuntimeError(f"GraphQL POST failed: {res.stderr}")
        return json.loads(res.stdout)


def fetch_live_github_data():
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN or gh auth token is required for live GraphQL queries.")

    query = """
    query($login: String!, $after: String) {
      user(login: $login) {
        login
        name
        bio
        location
        avatarUrl(size: 180)
        url
        followers { totalCount }
        following { totalCount }
        publicRepos: repositories(privacy: PUBLIC) { totalCount }
        ownedPublicRepos: repositories(first: 100, after: $after, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER, orderBy: {field: STARGAZERS, direction: DESC}) {
          pageInfo { hasNextPage endCursor }
          nodes {
            name
            description
            url
            stargazerCount
            forkCount
            isArchived
            pushedAt
            primaryLanguage { name color }
            languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        allPublicStars: repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER) {
          nodes {
            isFork
            stargazerCount
          }
        }
        pinnedItems(first: 6, types: REPOSITORY) {
          nodes {
            ... on Repository {
              name
              description
              url
              stargazerCount
              forkCount
              primaryLanguage { name color }
              languages(first: 4, orderBy: {field: SIZE, direction: DESC}) {
                edges {
                  size
                  node { name color }
                }
              }
            }
          }
        }
        contributionsCollection {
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
      }
    }
    """

    owned_nodes = []
    after = None
    user_payload = None
    while True:
        resp = http_post_json(
            "https://api.github.com/graphql",
            {"query": query, "variables": {"login": USERNAME, "after": after}},
        )
        if "errors" in resp:
            raise RuntimeError(f"GraphQL error: {resp['errors']}")
        u = resp["data"]["user"]
        if user_payload is None:
            user_payload = u
        owned_nodes.extend(u["ownedPublicRepos"]["nodes"])
        page_info = u["ownedPublicRepos"]["pageInfo"]
        if page_info["hasNextPage"]:
            after = page_info["endCursor"]
        else:
            break

    lang_bytes = {}
    lang_colors_api = {}
    lang_repo_counts = {}
    for repo in owned_nodes:
        seen_in_repo = set()
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            lsize = edge["size"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + lsize
            if edge["node"].get("color"):
                lang_colors_api[lname] = edge["node"]["color"]
            if lname not in seen_in_repo:
                lang_repo_counts[lname] = lang_repo_counts.get(lname, 0) + 1
                seen_in_repo.add(lname)

    avatar_bytes = http_get_bytes(user_payload["avatarUrl"])
    avatar_b64 = base64.b64encode(avatar_bytes).decode("ascii")

    all_public_nodes = user_payload["allPublicStars"]["nodes"]
    total_stars = sum(n["stargazerCount"] for n in all_public_nodes)
    owned_stars = sum(n["stargazerCount"] for n in owned_nodes)

    pinned = user_payload["pinnedItems"]["nodes"]
    if len(pinned) < 6:
        existing = {p["name"] for p in pinned}
        for repo in owned_nodes:
            if repo["name"] not in existing:
                pinned.append(repo)
                existing.add(repo["name"])
            if len(pinned) == 6:
                break

    cal = user_payload["contributionsCollection"]["contributionCalendar"]
    all_weeks = cal["weeks"]
    weeks_52 = all_weeks[-52:]
    days_52 = [d for w in weeks_52 for d in w["contributionDays"]]
    full_days = [d for w in all_weeks for d in w["contributionDays"]]

    active_days = sum(1 for d in days_52 if d["contributionCount"] > 0)
    peak_day = max(days_52, key=lambda d: d["contributionCount"])

    cur_streak = 0
    for d in reversed(full_days[:-1] if full_days and full_days[-1]["contributionCount"] == 0 else full_days):
        if d["contributionCount"] > 0:
            cur_streak += 1
        else:
            break

    best_streak = 0
    run = 0
    for d in full_days:
        if d["contributionCount"] > 0:
            run += 1
            best_streak = max(best_streak, run)
        else:
            run = 0

    start_dt = datetime.strptime(days_52[0]["date"], "%Y-%m-%d")
    end_dt = datetime.strptime(days_52[-1]["date"], "%Y-%m-%d")
    date_range_label = f"{start_dt.strftime('%b %Y').upper()} – {end_dt.strftime('%b %Y').upper()}"

    pushed_dates = [n["pushedAt"][:10] for n in owned_nodes if n.get("pushedAt")]
    last_active_date = max(
        [d["date"] for d in days_52 if d["contributionCount"] > 0] + pushed_dates,
        default=days_52[-1]["date"],
    )

    return {
        "login": user_payload["login"],
        "name": user_payload.get("name") or user_payload["login"],
        "bio": user_payload.get("bio") or "",
        "location": user_payload.get("location") or "",
        "url": user_payload["url"],
        "avatar_b64": avatar_b64,
        "followers": user_payload["followers"]["totalCount"],
        "following": user_payload["following"]["totalCount"],
        "total_repos": user_payload["publicRepos"]["totalCount"],
        "owned_repo_count": len(owned_nodes),
        "owned_stars": owned_stars,
        "total_stars": total_stars,
        "total_contributions": cal["totalContributions"],
        "weeks": weeks_52,
        "active_days": active_days,
        "total_days": len(days_52),
        "peak_day": peak_day,
        "cur_streak": cur_streak,
        "best_streak": best_streak,
        "date_range_label": date_range_label,
        "lang_bytes": lang_bytes,
        "lang_colors_api": lang_colors_api,
        "lang_repo_counts": lang_repo_counts,
        "owned_repos": owned_nodes,
        "pinned": pinned[:6],
        "last_active_date": last_active_date,
    }


def strip_non_ascii_emoji(text):
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def wrap_lines(text, max_chars=30, max_lines=2):
    clean = strip_non_ascii_emoji(text)
    if not clean:
        return ["Public repository"]
    words = clean.split(" ")
    lines = []
    cur = []
    cur_len = 0
    for word in words:
        add = len(word) + (1 if cur else 0)
        if cur_len + add > max_chars and cur:
            lines.append(" ".join(cur))
            if len(lines) == max_lines:
                lines[-1] = lines[-1][: max(1, max_chars - 1)].rstrip() + "…"
                return lines
            cur = [word]
            cur_len = len(word)
        else:
            cur.append(word)
            cur_len += add
    if cur:
        last = " ".join(cur)
        if len(last) > max_chars:
            last = last[: max_chars - 1].rstrip() + "…"
        lines.append(last)
    return lines


def truncate_text(text, max_chars=24):
    clean = strip_non_ascii_emoji(text)
    if not clean:
        return "Repository"
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 1].rstrip() + "…"


def write_svg(filename, content):
    os.makedirs(ASSETS_DIR, exist_ok=True)
    path = os.path.join(ASSETS_DIR, filename)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"Wrote {path} ({len(content)} bytes)")


def rect_perim(w, h, r):
    return 2.0 * (w + h) - (8.0 - 2.0 * math.pi) * r


def circle_perim(r):
    return 2.0 * math.pi * r


REVERSE_ANIMS = {
    "traceInner", "traceStarRing", "traceStrip",
    "traceOrbit2", "traceHub", "traceLegend", "tracePill1", "tracePill3",
}


def trace_keyframe(name, perim, reverse=False):
    return ""


def _fast_dur(duration):
    try:
        secs = float(str(duration).rstrip("s"))
        return f"{max(2.2, secs * 0.62):.2f}s"
    except Exception:
        return duration


def tracer_rect(x, y, w, h, rx, anim_name, color, duration="5s", delay="0s", stroke_width=1.6, dash_ratio=0.18, dual=False, opacity=0.92):
    p = rect_perim(w, h, rx)
    if dual:
        beam = p * dash_ratio
        gap = p * (0.5 - dash_ratio)
        dash = f"{beam:.2f} {gap:.2f}"
    else:
        beam = p * dash_ratio
        gap = p - beam
        dash = f"{beam:.2f} {gap:.2f}"
    end = p if anim_name in REVERSE_ANIMS else -p
    dur = _fast_dur(duration)
    anim = f'<animate attributeName="stroke-dashoffset" from="0" to="{end:.2f}" dur="{dur}" begin="{delay}" repeatCount="indefinite"/>'
    sw = max(2.0, stroke_width + 0.4)
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" '
        f'stroke="{color}" stroke-opacity="0.32" stroke-width="{sw + 2.4:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</rect>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" '
        f'stroke="{color}" stroke-opacity="{max(0.95, opacity)}" stroke-width="{sw:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</rect>'
    )


def tracer_circle(cx, cy, r, anim_name, color, duration="6s", delay="0s", stroke_width=1.6, dash_ratio=0.20, dual=False, opacity=0.88):
    p = circle_perim(r)
    if dual:
        beam = p * dash_ratio
        gap = p * (0.5 - dash_ratio)
        dash = f"{beam:.2f} {gap:.2f}"
    else:
        beam = p * dash_ratio
        gap = p - beam
        dash = f"{beam:.2f} {gap:.2f}"
    end = p if anim_name in REVERSE_ANIMS else -p
    dur = _fast_dur(duration)
    anim = f'<animate attributeName="stroke-dashoffset" from="0" to="{end:.2f}" dur="{dur}" begin="{delay}" repeatCount="indefinite"/>'
    sw = max(2.0, stroke_width + 0.4)
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
        f'stroke="{color}" stroke-opacity="0.30" stroke-width="{sw + 2.2:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</circle>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
        f'stroke="{color}" stroke-opacity="{max(0.92, opacity)}" stroke-width="{sw:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</circle>'
    )


def card_shell(w, h, grad_id="cardBg", glow_cx="18%", glow_cy="16%", extra_defs="", extra_css=""):
    """Luminous aurora-obsidian outer frame with active SMIL + CSS boundary tracers."""
    return f'''  <defs>
    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#093835"/>
      <stop offset="38%" stop-color="#091B26"/>
      <stop offset="75%" stop-color="#0A1020"/>
      <stop offset="100%" stop-color="#070910"/>
    </linearGradient>
    <linearGradient id="{grad_id}Rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#5EEAD4" stop-opacity="0.24"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#818CF8" stop-opacity="0.12"/>
    </linearGradient>
    <linearGradient id="{grad_id}Beam" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="45%" stop-color="#5EEAD4"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>
    <radialGradient id="{grad_id}GlowA" cx="{glow_cx}" cy="{glow_cy}" r="55%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.22"/>
      <stop offset="55%" stop-color="#0EA5E9" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#070910" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{grad_id}GlowB" cx="88%" cy="85%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.14"/>
      <stop offset="60%" stop-color="#6366F1" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#070910" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{grad_id}TopSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#5EEAD4" stop-opacity="0"/>
      <stop offset="30%" stop-color="#5EEAD4" stop-opacity="0.45"/>
      <stop offset="70%" stop-color="#38BDF8" stop-opacity="0.40"/>
      <stop offset="100%" stop-color="#38BDF8" stop-opacity="0"/>
    </linearGradient>{extra_defs}
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Aurora-Obsidian Card & Active Dual Perimeter Beams -->
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="url(#{grad_id})" stroke="url(#{grad_id}Rim)" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowA)"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowB)"/>
  {tracer_rect(0.75, 0.75, w - 1.5, h - 1.5, 16, "traceOuter", "#67E8F9", "10.5s", "0s", 2.0, 0.14, True, 0.95)}
  <!-- Top Specular Highlight Line -->
  <line x1="36" y1="1.5" x2="{w-36}" y2="1.5" stroke="url(#{grad_id}TopSheen)" stroke-width="1.2"/>
  <!-- Recessed Inner Glass Panel (Clean Static Border) -->
  <rect x="12" y="12" width="{w-24}" height="{h-24}" rx="12" fill="#070B13" fill-opacity="0.42" stroke="#ffffff" stroke-opacity="0.08"/>'''


def card_header(w, index_num, title, right_label, accent="#5EEAD4"):
    """Bold, high-contrast section header with clean static index badge."""
    return f'''  <!-- High-Contrast Card Header -->
  <rect x="28" y="25" width="34" height="22" rx="6" fill="#0F2E32" stroke="#5EEAD4" stroke-opacity="0.40"/>
  <text x="45" y="40" text-anchor="middle" class="mono" font-size="11.5" font-weight="700" fill="#5EEAD4">{index_num}</text>
  <circle cx="76" cy="36" r="3" fill="{accent}"/>
  <text x="88" y="41" class="sans" font-size="15.5" font-weight="700" fill="#FFFFFF" letter-spacing="1.4">{escape(title)}</text>
  <text x="{w-28}" y="40" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#94A3B8" letter-spacing="0.8">{escape(right_label)}</text>
  <line x1="28" y1="59" x2="{w-28}" y2="59" stroke="#ffffff" stroke-opacity="0.09" stroke-width="1"/>'''


# ---------------------------------------------------------------------------
# 1. hero-identity.svg (01 // IDENTITY BANNER — Bold Executive Telemetry)
# ---------------------------------------------------------------------------
def build_hero(ctx):
    w, h = 840, 326
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 194
    pills_svg = []
    for idx, (name, bcount) in enumerate(top4):
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#5EEAD4"
        pw = max(100, len(label) * 8 + 54)
        pills_svg.append(
            f'<rect x="{pill_x}" y="182" width="{pw}" height="28" rx="14" fill="#0B1922" stroke="{color}" stroke-opacity="0.45" stroke-width="1.2"/>'
            f'<circle cx="{pill_x + 14}" cy="196" r="3.5" fill="{color}"/>'
            f'<text x="{pill_x + 24}" y="200.5" class="mono" font-size="11.5" font-weight="600" fill="#F1F5F9">{escape(label)} <tspan fill="{color}">{pct:.0f}%</tspan></text>'
        )
        pill_x += pw + 10

    bio_lines = wrap_lines(ctx["bio"], max_chars=54, max_lines=2)
    bio_l1 = bio_lines[0] if len(bio_lines) > 0 else ""
    bio_l2 = bio_lines[1] if len(bio_lines) > 1 else ""
    loc_text = f" · {escape(ctx['location'])}" if ctx["location"] else ""

    if bio_l2:
        bio_l2_svg = (
            f'<path d="M199 144 L201 148.5 L205.5 150.5 L201 152.5 L199 157 L197 152.5 L192.5 150.5 L197 148.5 Z" fill="#5EEAD4"/>'
            f'<text x="212" y="155" class="sans" font-size="14" fill="#CBD5E1">{escape(bio_l2)}<tspan class="mono" font-size="12" font-weight="600" fill="#5EEAD4">{loc_text}</tspan></text>'
        )
    else:
        bio_l2_svg = f'<text x="194" y="155" class="mono" font-size="12.5" font-weight="600" fill="#5EEAD4">{escape(ctx["location"])}</text>'

    extra_defs = '''
    <clipPath id="avatarClip">
      <circle cx="104" cy="118" r="54"/>
    </clipPath>
    <radialGradient id="avatarHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.45"/>
      <stop offset="65%" stop-color="#38BDF8" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#070910" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="starGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="50%" stop-color="#5EEAD4"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>'''

    # 5 bottom metric cards (clean static glass borders)
    stats = [
        (str(ctx["owned_repo_count"]), "OWNED REPOS", "#FFFFFF"),
        (str(ctx["total_repos"]), "PUBLIC REPOS", "#E2E8F0"),
        (str(ctx["total_contributions"]), "52W CONTRIBS", "#5EEAD4"),
        (str(ctx["active_days"]), "ACTIVE DAYS", "#38BDF8"),
        (str(ctx["followers"]), "FOLLOWERS", "#FFFFFF"),
    ]
    stat_cards = []
    sw, sg = 148, 11
    sx0 = 28
    for i, (val, lbl, col) in enumerate(stats):
        sx = sx0 + i * (sw + sg)
        stat_cards.append(
            f'<rect x="{sx}" y="232" width="{sw}" height="66" rx="10" fill="#0B131E" stroke="#ffffff" stroke-opacity="0.10"/>'
            f'<text x="{sx + sw/2:.1f}" y="264" text-anchor="middle" class="sans" font-size="24" font-weight="800" fill="{col}">{val}</text>'
            f'<text x="{sx + sw/2:.1f}" y="284" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="#94A3B8" letter-spacing="1.0">{lbl}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
{card_shell(w, h, "heroBg", "14%", "20%", extra_defs)}

  <!-- Subtle Technical Grid Backdrop -->
  <path d="M180 60 Q360 18 540 62" fill="none" stroke="#5EEAD4" stroke-opacity="0.22" stroke-width="1.2"/>
  <circle cx="792" cy="84" r="3" fill="#38BDF8" fill-opacity="0.65"/>

  <!-- Top Telemetry Eyebrow -->
  <rect x="194" y="30" width="32" height="20" rx="5" fill="#0F2E32" stroke="#5EEAD4" stroke-opacity="0.45"/>
  <text x="210" y="44" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="#5EEAD4">01</text>
  <text x="236" y="44" class="mono" font-size="12" font-weight="700" fill="#5EEAD4" letter-spacing="0.8">@{escape(ctx['login'].upper())}<tspan font-size="11" font-weight="500" fill="#94A3B8"> · LIVE GITHUB TELEMETRY</tspan></text>

  <!-- Right Star & Impact Crest -->
  <circle cx="742" cy="116" r="64" fill="url(#avatarHalo)"/>
  <circle cx="742" cy="116" r="56" fill="#09131D" fill-opacity="0.85" stroke="#5EEAD4" stroke-opacity="0.35" stroke-width="1.2"/>
  <circle cx="742" cy="116" r="48" fill="none" stroke="#38BDF8" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="4 4"/>
  <text x="742" y="120" text-anchor="middle" class="sans" font-size="38" font-weight="800" fill="url(#starGrad)">{ctx['owned_stars']}</text>
  <text x="742" y="139" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="#E2E8F0" letter-spacing="1.4">OWNED STARS</text>
  <text x="742" y="155" text-anchor="middle" class="mono" font-size="9.5" fill="#5EEAD4">{ctx['total_stars']} TOTAL</text>

  <!-- Left Luminous Avatar Portrait (Active Orbital Ring Kept) -->
  <circle cx="104" cy="118" r="72" fill="url(#avatarHalo)"/>
  <circle cx="104" cy="118" r="61" fill="none" stroke="#38BDF8" stroke-opacity="0.24" stroke-width="1.2"/>
  {tracer_circle(104, 118, 61, "traceAvatarRing", "#38BDF8", "6s", "0s", 1.8, 0.18, True, 0.92)}
  <circle cx="104" cy="118" r="56" fill="#060B12" stroke="#5EEAD4" stroke-opacity="0.85" stroke-width="2"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="50" y="64" width="108" height="108" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>

  <!-- Avatar Live Pill -->
  <rect x="44" y="184" width="120" height="24" rx="12" fill="#0B1922" stroke="#34D399" stroke-opacity="0.45"/>
  <circle cx="59" cy="196" r="3.2" fill="#34D399"/>
  <text x="69" y="200" class="mono" font-size="10.5" font-weight="600" fill="#E2E8F0">@{escape(ctx['login'][:11])}</text>

  <!-- Big Display Identity -->
  <text x="194" y="100" class="sans" font-size="38" font-weight="800" fill="#FFFFFF" letter-spacing="-0.5">{escape(ctx['name'])}</text>
  <text x="194" y="130" class="sans" font-size="14.5" font-weight="500" fill="#E2E8F0">{escape(bio_l1)}</text>
  {bio_l2_svg}
  {"".join(pills_svg)}

  <!-- Bottom 5 Elevated Stat Cards -->
  {"".join(stat_cards)}
</svg>
'''
    write_svg("hero-identity.svg", svg)


# ---------------------------------------------------------------------------
# 2. tech-spectrum.svg (02 // TECHNOLOGY SPECTRUM — Clean One-Per-Line Rows)
# ---------------------------------------------------------------------------
def build_tech_spectrum(ctx):
    w, h = 840, 444
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:11]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    rows_svg = []
    extra_defs = []
    row_w, row_h = 784, 34
    start_x, start_y = 28, 76
    pitch = 42
    track_x, track_w = 278, 310

    for idx, (name, bcount) in enumerate(top_8):
        ry = start_y + idx * pitch
        pct = (bcount / total_bytes) * 100.0
        bar_w = max(8.0, (pct / 100.0) * track_w)
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#5EEAD4"
        badge = LANG_BADGES.get(name, escape(name[:2].upper()))
        kb_or_mb = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.0f} KB"
        rcnt = ctx["lang_repo_counts"].get(name, 0)
        rcnt_lbl = f"{rcnt} repo{'s' if rcnt != 1 else ''}"

        extra_defs.append(
            f'\n    <linearGradient id="barG{idx}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="{color}" stop-opacity="0.72"/>'
            f'<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.95"/>'
            f'</linearGradient>'
        )

        rows_svg.append(f'''  <g>
    <rect x="{start_x}" y="{ry}" width="{row_w}" height="{row_h}" rx="8" fill="#0B131E" stroke="{color}" stroke-opacity="0.22" stroke-width="1"/>
    <rect x="{start_x}" y="{ry+6}" width="3" height="22" rx="1.5" fill="{color}"/>
    <text x="{start_x+18}" y="{ry+21}" class="mono" font-size="10.5" font-weight="600" fill="#64748B">0{idx+1}</text>
    <rect x="{start_x+42}" y="{ry+7}" width="32" height="20" rx="5" fill="#111E2D" stroke="{color}" stroke-opacity="0.40"/>
    <text x="{start_x+58}" y="{ry+20.5}" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{color}">{badge}</text>
    <text x="{start_x+86}" y="{ry+21.5}" class="sans" font-size="14" font-weight="700" fill="#FFFFFF">{escape(name)}</text>

    <!-- Wide Horizontal Progress Bar -->
    <rect x="{track_x}" y="{ry+13}" width="{track_w}" height="8" rx="4" fill="#ffffff" fill-opacity="0.07"/>
    <rect x="{track_x}" y="{ry+13}" width="{bar_w:.2f}" height="8" rx="4" fill="url(#barG{idx})"/>

    <!-- Right-Aligned Metrics -->
    <text x="656" y="{ry+21}" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#94A3B8">{rcnt_lbl}</text>
    <text x="728" y="{ry+21}" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#94A3B8">{kb_or_mb}</text>
    <text x="798" y="{ry+22}" text-anchor="end" class="sans" font-size="14.5" font-weight="800" fill="{color}">{pct:.1f}%</text>
  </g>''')

    total_mb = total_bytes / (1024 * 1024)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
{card_shell(w, h, "specBg", "84%", "18%", "".join(extra_defs))}
{card_header(w, "02", "TECHNOLOGY SPECTRUM", f"{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB INDEXED", "#38BDF8")}

  <!-- 8 One-Per-Line Language Telemetry Rows -->
{chr(10).join(rows_svg)}

  <!-- Clean Footer -->
  <text x="28" y="425" class="mono" font-size="10" fill="#64748B">LIVE BYTE-WEIGHTED DISTRIBUTION (FORKS EXCLUDED)</text>
  <text x="812" y="425" text-anchor="end" class="mono" font-size="10" fill="#94A3B8">TAIL: {tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg)


# ---------------------------------------------------------------------------
# 3. project-constellation.svg (03 // A UNIVERSE OF WORK — Luminous Topology)
# ---------------------------------------------------------------------------
def build_constellation(ctx):
    w, h = 840, 564
    cx, cy = 420, 298

    # 3 concentric rings: r=74, r=126, r=178
    # Cards: 210x92px on left (x=24..234) and right (x=606..816)
    slots = [
        (315, 154, 24, 108, "left"),
        (294, 298, 24, 252, "left"),
        (315, 442, 24, 396, "left"),
        (525, 154, 606, 108, "right"),
        (546, 298, 606, 252, "right"),
        (525, 442, 606, 396, "right"),
    ]

    nodes_svg = []
    tethers_svg = []
    card_w, card_h = 210, 92

    for idx, (repo, (ox, oy, kx, ky, side)) in enumerate(zip(ctx["pinned"][:6], slots)):
        rname = repo["name"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        lcolor = LANG_COLORS.get(lang_name) or plang.get("color") or "#5EEAD4"
        desc_lines = wrap_lines(repo.get("description") or f"{lang_name} repository", max_chars=29, max_lines=2)
        d1 = desc_lines[0]
        d2 = desc_lines[1] if len(desc_lines) > 1 else ""

        card_edge_x = kx + card_w if side == "left" else kx
        card_mid_y = ky + card_h / 2

        tethers_svg.append(
            f'  <line x1="{cx}" y1="{cy}" x2="{ox}" y2="{oy}" stroke="{lcolor}" stroke-opacity="0.24" stroke-width="1.2" stroke-dasharray="4 4"/>\n'
            f'  <line x1="{ox}" y1="{oy}" x2="{card_edge_x}" y2="{card_mid_y:.0f}" stroke="{lcolor}" stroke-opacity="0.58" stroke-width="1.5"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="6" fill="#070B13" stroke="{lcolor}" stroke-width="1.8"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="2.6" fill="#FFFFFF"/>'
        )

        star_col = "#FDE047" if stars > 0 else "#94A3B8"
        d2_svg = f'<text x="{kx+14}" y="{ky+57}" class="sans" font-size="11.5" fill="#94A3B8">{escape(d2)}</text>' if d2 else ""
        nodes_svg.append(f'''  <g>
    <rect x="{kx}" y="{ky}" width="{card_w}" height="{card_h}" rx="12" fill="#0B131E" stroke="{lcolor}" stroke-opacity="0.32" stroke-width="1.2"/>
    <rect x="{kx+14}" y="{ky}" width="44" height="3" rx="1.5" fill="{lcolor}"/>
    <text x="{kx+14}" y="{ky+24}" class="sans" font-size="14.5" font-weight="700" fill="#FFFFFF">{escape(truncate_text(rname, 17))}</text>
    <rect x="{kx+card_w-54}" y="{ky+10}" width="40" height="20" rx="6" fill="#111E2D" stroke="#ffffff" stroke-opacity="0.10"/>
    <text x="{kx+card_w-34}" y="{ky+23.5}" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{star_col}">★ {stars}</text>
    <text x="{kx+14}" y="{ky+42}" class="sans" font-size="11.5" fill="#CBD5E1">{escape(d1)}</text>
    {d2_svg}
    <circle cx="{kx+19}" cy="{ky+75}" r="3.5" fill="{lcolor}"/>
    <text x="{kx+29}" y="{ky+79}" class="mono" font-size="11" font-weight="600" fill="#E2E8F0">{escape(lang_name)}</text>
    <text x="{kx+card_w-14}" y="{ky+79}" text-anchor="end" class="mono" font-size="10.5" fill="#94A3B8">⑂ {forks}</text>
  </g>''')

    extra_defs = '''
    <radialGradient id="hubHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.45"/>
      <stop offset="60%" stop-color="#38BDF8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#070910" stop-opacity="0"/>
    </radialGradient>'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Project constellation orbital map for {escape(ctx['login'])}">
{card_shell(w, h, "spaceBg", "50%", "54%", extra_defs)}
{card_header(w, "03", "A UNIVERSE OF WORK", f"{len(ctx['pinned'][:6])} PINNED SYSTEMS · ORBITAL MAP", "#38BDF8")}

  <!-- Axes & 3 Luminous Concentric Rings -->
  <line x1="{cx-192}" y1="{cy}" x2="{cx+192}" y2="{cy}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>
  <line x1="{cx}" y1="{cy-192}" x2="{cx}" y2="{cy+192}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="#5EEAD4" stroke-opacity="0.22" stroke-width="1.2"/>
  <circle cx="{cx}" cy="{cy}" r="126" fill="none" stroke="#38BDF8" stroke-opacity="0.16" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="178" fill="none" stroke="#ffffff" stroke-opacity="0.11" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy-74}" r="2.2" fill="#5EEAD4" fill-opacity="0.65"/>
  <circle cx="{cx}" cy="{cy+74}" r="2.2" fill="#5EEAD4" fill-opacity="0.65"/>

  <!-- Tethers & Orbital Anchors -->
{chr(10).join(tethers_svg)}

  <!-- Illuminated Center Hub -->
  <circle cx="{cx}" cy="{cy}" r="66" fill="url(#hubHalo)"/>
  <circle cx="{cx}" cy="{cy}" r="50" fill="none" stroke="#5EEAD4" stroke-opacity="0.34" stroke-width="1.2"/>
  <circle cx="{cx}" cy="{cy}" r="42" fill="#0B131E" stroke="#5EEAD4" stroke-opacity="0.65" stroke-width="1.5"/>
  <circle cx="{cx}" cy="{cy-15}" r="3" fill="#34D399"/>
  <text x="{cx}" y="{cy+4}" text-anchor="middle" class="mono" font-size="11.5" font-weight="700" fill="#FFFFFF">@{escape(ctx['login'][:11])}</text>
  <text x="{cx}" y="{cy+20}" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#5EEAD4" letter-spacing="1.2">CORE HUB</text>

  <!-- Orbiting Project Cards -->
{chr(10).join(nodes_svg)}

  <!-- Unified Footer Bar -->
  <rect x="24" y="510" width="792" height="34" rx="9" fill="#0B131E" stroke="#ffffff" stroke-opacity="0.09"/>
  <text x="42" y="531.5" class="mono" font-size="11" font-weight="600" fill="#94A3B8">CONSTELLATION · {len(ctx['pinned'][:6])} PINNED SYSTEMS</text>
  <text x="798" y="531.5" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#5EEAD4">{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} PUBLIC REPOS</text>
</svg>
'''
    write_svg("project-constellation.svg", svg)


# ---------------------------------------------------------------------------
# 4. contribution-city.svg (04 // CONTRIBUTION CITY — Glowing 3D Skyline)
# ---------------------------------------------------------------------------
def build_contribution_city(ctx):
    w, h = 840, 412
    origin_x, origin_y = 358.0, 124.0
    tw, th = 7.9, 4.0

    cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cells.append((c_idx, r_idx, day["contributionCount"]))
    cells.sort(key=lambda item: (item[0] + item[1], item[0]))

    peak_count = max(1, ctx["peak_day"]["contributionCount"])
    max_tower_px = 74.0
    scale_denom = (peak_count ** 0.72) or 1.0

    iso_polys = []
    for c_idx, r_idx, cnt in cells:
        sx = origin_x + (c_idx - r_idx) * tw
        sy = origin_y + (c_idx + r_idx) * th
        top_x, top_y = sx, sy - th
        right_x, right_y = sx + tw, sy
        bot_x, bot_y = sx, sy + th
        left_x, left_y = sx - tw, sy

        if cnt == 0:
            pts = f"{top_x:.1f},{top_y:.1f} {right_x:.1f},{right_y:.1f} {bot_x:.1f},{bot_y:.1f} {left_x:.1f},{left_y:.1f}"
            iso_polys.append(
                f'<polygon points="{pts}" fill="#0C2E32" fill-opacity="0.82" stroke="#1E6B6B" stroke-opacity="0.62" stroke-width="0.6"/>'
            )
        else:
            bh = 7.0 + ((cnt ** 0.72) / scale_denom) * max_tower_px
            ratio = cnt / peak_count
            if ratio >= 0.45:
                # Electric cyan-white glowing skyscrapers
                c_top, c_left, c_right = "#F0FDFA", "#67E8F9", "#0284C7"
            elif ratio >= 0.18:
                # Bright mint-cyan midrises
                c_top, c_left, c_right = "#CCFBF1", "#2DD4BF", "#0D9488"
            else:
                # Emerald lowrises
                c_top, c_left, c_right = "#99F6E4", "#14B8A6", "#0F766E"

            left_face = (
                f"{left_x:.1f},{left_y - bh:.1f} "
                f"{bot_x:.1f},{bot_y - bh:.1f} "
                f"{bot_x:.1f},{bot_y:.1f} "
                f"{left_x:.1f},{left_y:.1f}"
            )
            right_face = (
                f"{bot_x:.1f},{bot_y - bh:.1f} "
                f"{right_x:.1f},{right_y - bh:.1f} "
                f"{right_x:.1f},{right_y:.1f} "
                f"{bot_x:.1f},{bot_y:.1f}"
            )
            top_face = (
                f"{top_x:.1f},{top_y - bh:.1f} "
                f"{right_x:.1f},{right_y - bh:.1f} "
                f"{bot_x:.1f},{bot_y - bh:.1f} "
                f"{left_x:.1f},{left_y - bh:.1f}"
            )
            iso_polys.append(
                f'<polygon points="{left_face}" fill="{c_left}" stroke="#062328" stroke-opacity="0.45" stroke-width="0.45"/>'
                f'<polygon points="{right_face}" fill="{c_right}" stroke="#062328" stroke-opacity="0.45" stroke-width="0.45"/>'
                f'<polygon points="{top_face}" fill="{c_top}" stroke="#ffffff" stroke-opacity="0.35" stroke-width="0.45"/>'
            )

    density = (ctx["active_days"] / max(1, ctx["total_days"])) * 100.0
    extra_defs = '''
    <radialGradient id="cityHorizon" cx="68%" cy="56%" r="48%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.22"/>
      <stop offset="55%" stop-color="#2DD4BF" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#070910" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bigNumGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="55%" stop-color="#5EEAD4"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="3D Isometric Contribution City for {escape(ctx['login'])}">
{card_shell(w, h, "cityBg", "66%", "55%", extra_defs)}
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#cityHorizon)"/>
{card_header(w, "04", "CONTRIBUTION CITY", f"{escape(ctx['date_range_label'])} · 3D SKYLINE", "#5EEAD4")}

  <!-- Left Elevated Telemetry Panel -->
  <rect x="28" y="76" width="246" height="308" rx="12" fill="#0B131E" stroke="#5EEAD4" stroke-opacity="0.25" stroke-width="1.2"/>
  <text x="46" y="106" class="mono" font-size="11" font-weight="700" fill="#5EEAD4" letter-spacing="1.8">ANNUAL OUTPUT</text>
  <text x="46" y="158" class="sans" font-size="52" font-weight="800" fill="url(#bigNumGrad)">{ctx['total_contributions']}</text>
  <text x="46" y="180" class="sans" font-size="13.5" font-weight="500" fill="#CBD5E1">contributions in the last year</text>

  <line x1="46" y1="200" x2="256" y2="200" stroke="#ffffff" stroke-opacity="0.10"/>

  <text x="46" y="226" class="mono" font-size="11" font-weight="600" fill="#94A3B8">ACTIVE DAYS</text>
  <text x="256" y="226" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="#FFFFFF">{ctx['active_days']} ({density:.1f}%)</text>

  <text x="46" y="252" class="mono" font-size="11" font-weight="600" fill="#94A3B8">BUSIEST DAY</text>
  <text x="256" y="252" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="#67E8F9">{ctx['peak_day']['contributionCount']} / day</text>

  <text x="46" y="278" class="mono" font-size="11" font-weight="600" fill="#94A3B8">PEAK DATE</text>
  <text x="256" y="278" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#E2E8F0">{ctx['peak_day']['date']}</text>

  <text x="46" y="304" class="mono" font-size="11" font-weight="600" fill="#94A3B8">STREAKS</text>
  <text x="256" y="304" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#E2E8F0">{ctx['cur_streak']}d cur · {ctx['best_streak']}d max</text>

  <line x1="46" y1="320" x2="256" y2="320" stroke="#ffffff" stroke-opacity="0.10"/>
  <text x="46" y="340" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">ELEVATION</text>
  <rect x="130" y="331" width="12" height="10" rx="2" fill="#0C2E32" stroke="#1E6B6B"/>
  <rect x="148" y="331" width="12" height="10" rx="2" fill="#14B8A6"/>
  <rect x="166" y="331" width="12" height="10" rx="2" fill="#2DD4BF"/>
  <rect x="184" y="331" width="12" height="10" rx="2" fill="#67E8F9"/>
  <text x="256" y="340" text-anchor="end" class="mono" font-size="9.5" font-weight="600" fill="#5EEAD4">1–{ctx['peak_day']['contributionCount']}</text>
  <text x="46" y="366" class="mono" font-size="11.5" font-weight="700" fill="#5EEAD4">@{escape(ctx['login'])}</text>
  <text x="256" y="366" text-anchor="end" class="mono" font-size="10" fill="#94A3B8">{len(ctx['weeks'])}w × 7d</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>
</svg>
'''
    write_svg("contribution-city.svg", svg)


# ---------------------------------------------------------------------------
# 5. energy-field.svg (05 // MOMENTUM & CONTRIBUTION TRAIL — Vivid Matrix)
# ---------------------------------------------------------------------------
def build_energy_field(ctx):
    w, h = 840, 312
    start_x, start_y = 66, 102
    cell, gap = 11.4, 3.0
    pitch = cell + gap  # 14.4 * 51 + 11.4 -> ends cleanly at 811.8 (28px right pad)

    level_colors = {
        "NONE": "#111A27",
        "FIRST_QUARTILE": "#0F524C",
        "SECOND_QUARTILE": "#0D9488",
        "THIRD_QUARTILE": "#2DD4BF",
        "FOURTH_QUARTILE": "#67E8F9",
    }

    month_labels = []
    last_month = None
    for c_idx, week in enumerate(ctx["weeks"]):
        first_day = week["contributionDays"][0]["date"]
        dt = datetime.strptime(first_day, "%Y-%m-%d")
        m_abbr = dt.strftime("%b")
        if m_abbr != last_month and (c_idx == 0 or c_idx < 50):
            if c_idx == 0 and dt.day > 20:
                last_month = m_abbr
                continue
            mx = start_x + c_idx * pitch
            month_labels.append(f'<text x="{mx:.1f}" y="88" class="mono" font-size="11" font-weight="600" fill="#94A3B8">{m_abbr}</text>')
            last_month = m_abbr

    cells_svg = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx = start_x + c_idx * pitch
            cy = start_y + r_idx * pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, "#111A27")
            if lv == "NONE":
                cells_svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" stroke="#ffffff" stroke-opacity="0.05"/>'
                )
            else:
                cells_svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
                )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="52-week contribution energy field for {escape(ctx['login'])}">
{card_shell(w, h, "energyBg", "78%", "52%")}
{card_header(w, "05", "MOMENTUM & CONTRIBUTION TRAIL", f"{len(ctx['weeks'])}-WEEK MATRIX · {escape(ctx['date_range_label'])}", "#34D399")}

  <!-- Month Axis -->
  {"".join(month_labels)}

  <!-- Weekday Axis -->
  <text x="28" y="{start_y + 1*pitch + 10:.1f}" class="mono" font-size="11" font-weight="600" fill="#94A3B8">Mon</text>
  <text x="28" y="{start_y + 3*pitch + 10:.1f}" class="mono" font-size="11" font-weight="600" fill="#94A3B8">Wed</text>
  <text x="28" y="{start_y + 5*pitch + 10:.1f}" class="mono" font-size="11" font-weight="600" fill="#94A3B8">Fri</text>

  <!-- 52x7 Contribution Matrix -->
  <g>
    {"".join(cells_svg)}
  </g>

  <!-- Unified Footer Metrics & Legend -->
  <rect x="28" y="226" width="586" height="56" rx="10" fill="#0B131E" stroke="#ffffff" stroke-opacity="0.09"/>
  <text x="86" y="252" text-anchor="middle" class="sans" font-size="18" font-weight="800" fill="#5EEAD4">{ctx['total_contributions']}</text>
  <text x="86" y="270" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">CONTRIBS</text>
  <line x1="145" y1="236" x2="145" y2="272" stroke="#ffffff" stroke-opacity="0.08"/>

  <text x="204" y="252" text-anchor="middle" class="sans" font-size="18" font-weight="800" fill="#FFFFFF">{ctx['active_days']}</text>
  <text x="204" y="270" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">ACTIVE DAYS</text>
  <line x1="263" y1="236" x2="263" y2="272" stroke="#ffffff" stroke-opacity="0.08"/>

  <text x="321" y="252" text-anchor="middle" class="sans" font-size="18" font-weight="800" fill="#FFFFFF">{ctx['cur_streak']}d</text>
  <text x="321" y="270" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">CURRENT</text>
  <line x1="380" y1="236" x2="380" y2="272" stroke="#ffffff" stroke-opacity="0.08"/>

  <text x="438" y="252" text-anchor="middle" class="sans" font-size="18" font-weight="800" fill="#FFFFFF">{ctx['best_streak']}d</text>
  <text x="438" y="270" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">PEAK STREAK</text>
  <line x1="497" y1="236" x2="497" y2="272" stroke="#ffffff" stroke-opacity="0.08"/>

  <text x="556" y="252" text-anchor="middle" class="sans" font-size="18" font-weight="800" fill="#67E8F9">{ctx['peak_day']['contributionCount']}</text>
  <text x="556" y="270" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#94A3B8">BUSIEST DAY</text>

  <!-- Intensity Legend Pill -->
  <rect x="628" y="226" width="184" height="56" rx="10" fill="#0B131E" stroke="#ffffff" stroke-opacity="0.09"/>
  <text x="668" y="258" text-anchor="end" class="mono" font-size="10.5" font-weight="600" fill="#94A3B8">LESS</text>
  <rect x="676" y="247" width="13" height="13" rx="3" fill="#111A27" stroke="#ffffff" stroke-opacity="0.08"/>
  <rect x="694" y="247" width="13" height="13" rx="3" fill="#0F524C"/>
  <rect x="712" y="247" width="13" height="13" rx="3" fill="#0D9488"/>
  <rect x="730" y="247" width="13" height="13" rx="3" fill="#2DD4BF"/>
  <rect x="748" y="247" width="13" height="13" rx="3" fill="#67E8F9"/>
  <text x="770" y="258" class="mono" font-size="10.5" font-weight="600" fill="#94A3B8">MORE</text>
</svg>
'''
    write_svg("energy-field.svg", svg)


# ---------------------------------------------------------------------------
# 6. README.md
# ---------------------------------------------------------------------------
def build_readme(ctx):
    peak_dt = datetime.strptime(ctx["peak_day"]["date"], "%Y-%m-%d").strftime("%b %d, %Y")


    readme = f'''<p align="center">
  <img src="https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&left_text=PROFILE%20VIEWS&left_color=070B13&right_color=0D9488" alt="Profile Views" />
</p>

<p align="center">
  <a href="#about"><code>About</code></a> &nbsp;·&nbsp;
  <a href="#stack"><code>Stack</code></a> &nbsp;·&nbsp;
  <a href="#projects"><code>Projects</code></a> &nbsp;·&nbsp;
  <a href="#cloud"><code>Cloud</code></a> &nbsp;·&nbsp;
  <a href="#activity"><code>Activity</code></a>
</p>

<p align="center">
  <img src="./assets/hero-identity.svg" width="100%" alt="{ctx['name']} (@{ctx['login']}) — Live GitHub Profile Identity" />
</p>

<br />

<a id="about"></a>

## About

- **Background:** Final-year Computer Engineering student at the **University of Mumbai** (`{ctx['location']}`), focused on **Java**, **SQL**, **JavaScript/TypeScript**, **React**, and **Node.js**.
- **Cloud &amp; Systems:** Building cloud architecture foundations through **Capgemini AWS Cloud Computing training**, paired with `Docker`, `GitHub Actions`, and relational/NoSQL data modeling.
- **Builder Focus:** Hackathon builder shipping end-to-end software across AI workflows, civic crowd routing, EdTech OCR, and application security.

---

<a id="stack"></a>

## Tech Stack

<p align="center">
  <img src="./assets/tech-spectrum.svg" width="100%" alt="Technology Spectrum — Live Byte-Weighted Language Telemetry" />
</p>

<p align="center">
  <strong>Languages</strong><br />
  <img src="https://img.shields.io/badge/Java-0D1117?style=flat-square&amp;logo=openjdk&amp;logoColor=F89820" alt="Java" />
  <img src="https://img.shields.io/badge/TypeScript-0D1117?style=flat-square&amp;logo=typescript&amp;logoColor=3178C6" alt="TypeScript" />
  <img src="https://img.shields.io/badge/JavaScript-0D1117?style=flat-square&amp;logo=javascript&amp;logoColor=F7DF1E" alt="JavaScript" />
  <img src="https://img.shields.io/badge/SQL-0D1117?style=flat-square&amp;logo=mysql&amp;logoColor=38BDF8" alt="SQL" />
  <img src="https://img.shields.io/badge/Python-0D1117?style=flat-square&amp;logo=python&amp;logoColor=34D399" alt="Python" />
  <img src="https://img.shields.io/badge/Kotlin-0D1117?style=flat-square&amp;logo=kotlin&amp;logoColor=A78BFA" alt="Kotlin" />
  <img src="https://img.shields.io/badge/HTML5-0D1117?style=flat-square&amp;logo=html5&amp;logoColor=F97316" alt="HTML5" />
  <img src="https://img.shields.io/badge/CSS3-0D1117?style=flat-square&amp;logo=css3&amp;logoColor=38BDF8" alt="CSS3" />
</p>

<p align="center">
  <strong>Frontend &amp; Mobile</strong><br />
  <img src="https://img.shields.io/badge/React-0D1117?style=flat-square&amp;logo=react&amp;logoColor=61DAFB" alt="React" />
  <img src="https://img.shields.io/badge/Next.js-0D1117?style=flat-square&amp;logo=nextdotjs&amp;logoColor=E2E8F0" alt="Next.js" />
  <img src="https://img.shields.io/badge/Vite-0D1117?style=flat-square&amp;logo=vite&amp;logoColor=A78BFA" alt="Vite" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-0D1117?style=flat-square&amp;logo=tailwindcss&amp;logoColor=38BDF8" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/Jetpack_Compose-0D1117?style=flat-square&amp;logo=jetpackcompose&amp;logoColor=34D399" alt="Jetpack Compose" />
</p>

<p align="center">
  <strong>Backend &amp; Data</strong><br />
  <img src="https://img.shields.io/badge/Node.js-0D1117?style=flat-square&amp;logo=nodedotjs&amp;logoColor=34D399" alt="Node.js" />
  <img src="https://img.shields.io/badge/Express-0D1117?style=flat-square&amp;logo=express&amp;logoColor=E2E8F0" alt="Express" />
  <img src="https://img.shields.io/badge/Fastify-0D1117?style=flat-square&amp;logo=fastify&amp;logoColor=E2E8F0" alt="Fastify" />
  <img src="https://img.shields.io/badge/PostgreSQL-0D1117?style=flat-square&amp;logo=postgresql&amp;logoColor=38BDF8" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/MySQL-0D1117?style=flat-square&amp;logo=mysql&amp;logoColor=38BDF8" alt="MySQL" />
  <img src="https://img.shields.io/badge/MongoDB-0D1117?style=flat-square&amp;logo=mongodb&amp;logoColor=34D399" alt="MongoDB" />
  <img src="https://img.shields.io/badge/Redis-0D1117?style=flat-square&amp;logo=redis&amp;logoColor=F87171" alt="Redis" />
  <img src="https://img.shields.io/badge/Cloud_Firestore-0D1117?style=flat-square&amp;logo=firebase&amp;logoColor=FBBF24" alt="Cloud Firestore" />
</p>

<p align="center">
  <strong>Cloud, DevOps &amp; AI</strong><br />
  <img src="https://img.shields.io/badge/AWS_(Training)-0D1117?style=flat-square&amp;logo=amazonwebservices&amp;logoColor=FBBF24" alt="AWS Training" />
  <img src="https://img.shields.io/badge/Docker-0D1117?style=flat-square&amp;logo=docker&amp;logoColor=38BDF8" alt="Docker" />
  <img src="https://img.shields.io/badge/GitHub_Actions-0D1117?style=flat-square&amp;logo=githubactions&amp;logoColor=38BDF8" alt="GitHub Actions" />
  <img src="https://img.shields.io/badge/Linux-0D1117?style=flat-square&amp;logo=linux&amp;logoColor=E2E8F0" alt="Linux" />
  <img src="https://img.shields.io/badge/Anthropic_/_Gemini_SDK-0D1117?style=flat-square&amp;logo=googlegemini&amp;logoColor=5EEAD4" alt="Anthropic and Gemini SDK" />
  <img src="https://img.shields.io/badge/Hugging_Face-0D1117?style=flat-square&amp;logo=huggingface&amp;logoColor=FBBF24" alt="Hugging Face" />
</p>

---

<a id="projects"></a>

## Featured Projects

<p align="center">
  <img src="./assets/project-constellation.svg" width="100%" alt="A Universe of Work — Live Pinned Repository Topology" />
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <strong><a href="https://github.com/sirshivansh/brain-byte">brain-byte</a></strong><br />
      AI study assistant converting handwritten/digital notes into quizzes and flashcards.<br />
      <code>Next.js</code> <code>TypeScript</code> <code>Gemini API</code> <code>Firebase</code>
    </td>
    <td width="50%" valign="top">
      <strong><a href="https://github.com/sirshivansh/crowdsense-ai">crowdsense-ai</a></strong><br />
      Real-time crowd telemetry &amp; low-congestion routing for large public gatherings.<br />
      <code>React</code> <code>TypeScript</code> <code>Leaflet</code> <code>Firestore</code>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong><a href="https://github.com/sirshivansh/vote-route">vote-route</a></strong><br />
      Civic queue estimator and polling-booth locator using live traffic APIs.<br />
      <code>JavaScript</code> <code>React</code> <code>TomTom API</code> <code>Vite</code>
    </td>
    <td width="50%" valign="top">
      <strong><a href="https://github.com/sirshivansh/ExamAce">ExamAce</a></strong><br />
      Full-stack AI exam prep workspace with OCR, past-paper insights &amp; study plans.<br />
      <code>React</code> <code>Express</code> <code>Drizzle ORM</code> <code>Tesseract OCR</code>
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <strong><a href="https://github.com/sirshivansh/pomodoro-focus">pomodoro-focus</a></strong><br />
      Ambient study-timer web app featuring adaptive themes, playlists, and zero-backend persistence.<br />
      <code>HTML5</code> <code>CSS3</code> <code>JavaScript</code> <code>LocalStorage</code>
    </td>
  </tr>
</table>

<details>
<summary><strong>Additional Builds &amp; Java Systems</strong></summary>
<br />

- <a href="https://github.com/sirshivansh/payrecover-ai"><strong>payrecover-ai</strong></a> — AI-assisted failed-payment recovery monorepo (<code>Fastify</code> · <code>React</code> · <code>PostgreSQL 16</code> · <code>Redis 7</code> · <code>Kysely</code> · <code>Docker</code>).
- <a href="https://github.com/sirshivansh/smart_library_system"><strong>smart_library_system</strong></a> — Java 11 MVC/DAO library management system backed by <code>MySQL</code>, <code>JDBC</code>, and <code>JUnit 4</code>.
- <a href="https://github.com/sirshivansh/TwogetherApp"><strong>TwogetherApp</strong></a> — Offline-first native Android app built with <code>Kotlin</code>, <code>Jetpack Compose Material 3</code>, and <code>Cloud Firestore</code>.
- <a href="https://github.com/sirshivansh/AnudipAssignmentsAndProject"><strong>AnudipAssignmentsAndProject</strong></a> — Core Java, OOP, Data Structures &amp; Algorithms, and SQL/JDBC coursework.
- <a href="https://github.com/sirshivansh/AuraHealth-AI"><strong>AuraHealth-AI</strong></a> — Healthcare triage &amp; medical entity NLP prototype (<code>Python</code> · <code>Flask</code> · <code>spaCy</code>).

</details>

---

<a id="cloud"></a>

## Cloud &amp; Credentials

<details>
<summary><strong>AWS Capgemini Training Breakdown (Training vs. Hands-On Practice)</strong></summary>
<br />

| Focus Area | Capgemini AWS Training Scope | Applied Engineering Practice |
| :--- | :--- | :--- |
| **Identity &amp; Security (`IAM`)** | Least-privilege roles, policies, groups, MFA, service permissions | Role-based `firestore.rules`, JWT auth, Helmet rate-limiting |
| **Compute &amp; Serverless (`EC2`, `Lambda`)** | EC2 lifecycle, AMIs, security groups, event-driven Lambda flows | Multi-stage `Dockerfile` builds, Linux envs, serverless Cloud Functions |
| **Storage, CDN &amp; Data (`S3`, `CloudFront`, `RDS`)** | S3 policies/lifecycle, CloudFront edge caching/OAC, managed RDS | Managed PostgreSQL (`Neon`), Redis 7 caching, MySQL JDBC schemas |
| **Networking &amp; Ops (`VPC`, `CloudWatch`)** | Public/private subnets, route tables, IGW/NAT, logs &amp; alarms | Docker Compose multi-container networking, Pino logs, GitHub Actions |

</details>

<details>
<summary><strong>Training, Hackathons &amp; Certifications</strong></summary>
<br />

- **AWS Cloud Computing Training — Capgemini** *(In Progress)*: Core AWS architecture across `IAM`, `EC2`, `S3`, `VPC`, `Lambda`, `CloudFront`, `RDS`, and `CloudWatch`.
- **DeepTech Java Training Program — Anudip Foundation**: Core Java, OOP, DSA, MySQL, JDBC, and JUnit testing ([`AnudipAssignmentsAndProject`](https://github.com/sirshivansh/AnudipAssignmentsAndProject), [`smart_library_system`](https://github.com/sirshivansh/smart_library_system)).
- **Java Programming I &amp; II — University of Helsinki (MOOC.fi)**: Object-oriented problem solving in Java ([`moocfiJava`](https://github.com/sirshivansh/moocfiJava)).
- **Hackathons &amp; Build Sprints**: End-to-end systems shipped for [`crowdsense-ai`](https://github.com/sirshivansh/crowdsense-ai), [`vote-route`](https://github.com/sirshivansh/vote-route), [`brain-byte`](https://github.com/sirshivansh/brain-byte), [`AuraHealth-AI`](https://github.com/sirshivansh/AuraHealth-AI), and [`footprint-lens`](https://github.com/sirshivansh/footprint-lens).

</details>

---

<a id="activity"></a>

## Activity &amp; Momentum

<p align="center">
  <img src="./assets/contribution-city.svg" width="100%" alt="Contribution City — Live 3D Isometric Contribution Skyline for @{ctx['login']}" />
</p>

<p align="center">
  <sub>Trailing {len(ctx['weeks'])} weeks: <code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}.</sub>
</p>

<br />

<p align="center">
  <img src="./assets/energy-field.svg" width="100%" alt="Momentum & Contribution Trail — Live 52-Week Activity Matrix" />
</p>

<br />

<p align="center">
  <a href="https://personal-portfolio-shivansh.vercel.app"><img src="https://img.shields.io/badge/Portfolio-0D1117?style=for-the-badge&amp;logo=vercel&amp;logoColor=5EEAD4" alt="Portfolio" /></a>
  &nbsp;
  <a href="https://www.linkedin.com/in/shivanshconnection/"><img src="https://img.shields.io/badge/LinkedIn-0D1117?style=for-the-badge&amp;logo=linkedin&amp;logoColor=38BDF8" alt="LinkedIn" /></a>
  &nbsp;
  <a href="mailto:shivanshconnection@gmail.com"><img src="https://img.shields.io/badge/Email-0D1117?style=for-the-badge&amp;logo=gmail&amp;logoColor=5EEAD4" alt="Email" /></a>
  <br /><br />
  <sub><code>{ctx['location']}</code> &nbsp;·&nbsp; <code>Latest Activity: {ctx['last_active_date']}</code></sub>
</p>
'''
    with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(f"Wrote {README_PATH} ({len(readme)} bytes)")


def main():
    ctx = fetch_live_github_data()
    build_hero(ctx)
    build_contribution_city(ctx)
    build_tech_spectrum(ctx)
    build_constellation(ctx)
    build_energy_field(ctx)
    build_readme(ctx)


if __name__ == "__main__":
    main()
