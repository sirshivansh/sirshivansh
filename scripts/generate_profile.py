#!/usr/bin/env python3
"""
Live GitHub Profile Visual System Generator for @sirshivansh.

Fetches real-time user profile, avatar, repositories, byte-weighted language
distribution, pinned systems, and 52-week contribution calendar from the GitHub
REST + GraphQL APIs, then renders 5 unified, static, self-contained
obsidian-emerald SVGs and README.md with zero hardcoded metrics or animations.
"""

import base64
import json
import os
import re
import socket
import subprocess
import urllib.request
from datetime import datetime, timezone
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
    "HTML": "#F97316",
    "Kotlin": "#A78BFA",
    "Jupyter Notebook": "#FB923C",
    "JavaScript": "#FACC15",
    "Java": "#F59E0B",
    "CSS": "#60A5FA",
    "Python": "#34D399",
    "Shell": "#4ADE80",
    "Dockerfile": "#38BDF8",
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
    hdrs = {"User-Agent": f"{USERNAME}-profile-generator/3.0"}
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
        "User-Agent": f"{USERNAME}-profile-generator/3.0",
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
        avatarUrl(size: 160)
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
        "synced_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def strip_non_ascii_emoji(text):
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def wrap_lines(text, max_chars=32, max_lines=2):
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
                # Append ellipsis if text remains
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


def truncate_text(text, max_chars=34):
    clean = strip_non_ascii_emoji(text)
    if not clean:
        return "Public repository"
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 1].rstrip() + "…"


def write_svg(filename, content):
    os.makedirs(ASSETS_DIR, exist_ok=True)
    path = os.path.join(ASSETS_DIR, filename)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"Wrote {path} ({len(content)} bytes)")


def card_shell(w, h, grad_id="cardBg", glow_cx="18%", glow_cy="16%", extra_defs=""):
    """Shared obsidian-emerald outer shell for 100% visual cohesion across all 5 SVGs."""
    return f'''  <defs>
    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#072826"/>
      <stop offset="42%" stop-color="#09161B"/>
      <stop offset="100%" stop-color="#090A0F"/>
    </linearGradient>
    <radialGradient id="{grad_id}Glow" cx="{glow_cx}" cy="{glow_cy}" r="58%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.11"/>
      <stop offset="65%" stop-color="#0F766E" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>{extra_defs}
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Unified Obsidian-Emerald Shell -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="url(#{grad_id})" stroke="#2DD4BF" stroke-opacity="0.26"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#{grad_id}Glow)"/>
  <rect x="12" y="12" width="{w-24}" height="{h-24}" rx="11" fill="#090A0F" fill-opacity="0.30" stroke="#ffffff" stroke-opacity="0.05"/>'''


def card_header(w, index_num, title, right_label, dot_color="#2DD4BF"):
    """Unified header bar used across cards 02-05."""
    return f'''  <!-- Unified Card Header -->
  <rect x="28" y="25" width="28" height="18" rx="4" fill="#0B1F22" stroke="#2DD4BF" stroke-opacity="0.30"/>
  <text x="42" y="37" text-anchor="middle" class="mono" font-size="9.5" font-weight="600" fill="#5EEAD4">{index_num}</text>
  <circle cx="68" cy="34" r="2.3" fill="{dot_color}"/>
  <text x="78" y="38" class="mono" font-size="11" font-weight="600" fill="#E2E8F0" letter-spacing="2.2">{escape(title)}</text>
  <text x="{w-28}" y="38" text-anchor="end" class="mono" font-size="9.5" fill="#64748B" letter-spacing="1.0">{escape(right_label)}</text>
  <line x1="28" y1="54" x2="{w-28}" y2="54" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>'''


# ---------------------------------------------------------------------------
# 1. hero-identity.svg (01 // PROFILE IDENTITY)
# ---------------------------------------------------------------------------
def build_hero(ctx):
    w, h = 880, 276
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 186
    pills_svg = []
    for name, bcount in top4:
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#5EEAD4"
        pw = max(92, len(label) * 7 + 50)
        pills_svg.append(
            f'<rect x="{pill_x}" y="172" width="{pw}" height="24" rx="12" fill="#0B1519" stroke="#2DD4BF" stroke-opacity="0.28" stroke-width="1"/>'
            f'<circle cx="{pill_x + 12}" cy="184" r="2.5" fill="{color}"/>'
            f'<text x="{pill_x + 20}" y="187.5" class="mono" font-size="10" fill="#CBD5E1">{escape(label)} <tspan fill="#5EEAD4">{pct:.0f}%</tspan></text>'
        )
        pill_x += pw + 8

    bio_lines = wrap_lines(ctx["bio"], max_chars=66, max_lines=2)
    bio_l1 = bio_lines[0] if len(bio_lines) > 0 else ""
    bio_l2 = bio_lines[1] if len(bio_lines) > 1 else ""
    loc_text = f" · {escape(ctx['location'])}" if ctx["location"] else ""

    if bio_l2:
        bio_l2_svg = (
            f'<path d="M191 132 L192.5 136 L196.5 137.5 L192.5 139 L191 143 L189.5 139 L185.5 137.5 L189.5 136 Z" fill="#2DD4BF"/>'
            f'<text x="203" y="141" class="sans" font-size="12.5" fill="#94A3B8">{escape(bio_l2)}<tspan class="mono" font-size="10.5" fill="#5EEAD4">{loc_text}</tspan></text>'
        )
    else:
        bio_l2_svg = f'<text x="186" y="141" class="mono" font-size="11" fill="#5EEAD4">{escape(ctx["location"])}</text>'

    avatar_clip = '\n    <clipPath id="avatarClip">\n      <circle cx="98" cy="116" r="50"/>\n    </clipPath>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
{card_shell(w, h, "heroBg", "14%", "20%", avatar_clip)}

  <!-- Subtle Orbital Arc & Star Ring -->
  <path d="M172 60 Q334 26 496 66" fill="none" stroke="#2DD4BF" stroke-opacity="0.16" stroke-width="1"/>
  <circle cx="828" cy="98" r="2.2" fill="#5EEAD4" fill-opacity="0.55"/>

  <!-- Top Telemetry Eyebrow -->
  <rect x="186" y="34" width="28" height="17" rx="4" fill="#0B1F22" stroke="#2DD4BF" stroke-opacity="0.30"/>
  <text x="200" y="45.5" text-anchor="middle" class="mono" font-size="9" font-weight="600" fill="#5EEAD4">01</text>
  <text x="222" y="46" class="mono" font-size="10.5" font-weight="600" fill="#5EEAD4" letter-spacing="0.8">@{escape(ctx['login'].upper())}<tspan font-size="9.5" font-weight="400" fill="#64748B"> · LIVE GITHUB TELEMETRY</tspan></text>

  <!-- Right Star Telemetry Ring -->
  <circle cx="766" cy="108" r="56" fill="none" stroke="#2DD4BF" stroke-opacity="0.18" stroke-width="1"/>
  <circle cx="766" cy="108" r="42" fill="#0B1318" fill-opacity="0.72" stroke="#ffffff" stroke-opacity="0.07" stroke-width="1"/>
  <text x="766" y="112" text-anchor="middle" class="sans" font-size="30" font-weight="700" fill="#5EEAD4">{ctx['owned_stars']}</text>
  <text x="766" y="129" text-anchor="middle" class="mono" font-size="8.5" font-weight="600" fill="#CBD5E1" letter-spacing="1.6">OWNED STARS</text>
  <text x="766" y="160" text-anchor="middle" class="mono" font-size="8.5" fill="#64748B">{ctx['total_stars']} TOTAL PUBLIC</text>

  <!-- Left Avatar Portrait -->
  <circle cx="98" cy="116" r="58" fill="none" stroke="#2DD4BF" stroke-opacity="0.30" stroke-width="1"/>
  <circle cx="98" cy="116" r="52" fill="#090A0F" stroke="#5EEAD4" stroke-opacity="0.60" stroke-width="1.5"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="48" y="66" width="100" height="100" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>

  <!-- Avatar Tag -->
  <rect x="44" y="176" width="108" height="20" rx="10" fill="#0B1519" stroke="#2DD4BF" stroke-opacity="0.22"/>
  <circle cx="57" cy="186" r="2.5" fill="#34D399"/>
  <text x="65" y="189.5" class="mono" font-size="8.5" fill="#94A3B8" letter-spacing="0.5">@{escape(ctx['login'][:11])}</text>

  <!-- Main Title & Bio -->
  <text x="186" y="92" class="sans" font-size="31" font-weight="700" fill="#F8FAFC" letter-spacing="-0.3">{escape(ctx['name'])}</text>
  <text x="186" y="119" class="sans" font-size="12.5" fill="#CBD5E1">{escape(bio_l1)}</text>
  {bio_l2_svg}
  {"".join(pills_svg)}

  <!-- Bottom Unified Metrics Bar -->
  <rect x="28" y="214" width="824" height="34" rx="8" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="110" y="235" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['owned_repo_count']}</tspan><tspan fill="#64748B"> owned repos</tspan></text>
  <line x1="192" y1="222" x2="192" y2="240" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="274" y="235" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['total_repos']}</tspan><tspan fill="#64748B"> public</tspan></text>
  <line x1="356" y1="222" x2="356" y2="240" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="442" y="235" text-anchor="middle" class="mono" font-size="11"><tspan fill="#5EEAD4" font-weight="600">{ctx['total_contributions']}</tspan><tspan fill="#64748B"> contributions</tspan></text>
  <line x1="528" y1="222" x2="528" y2="240" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="610" y="235" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['active_days']}</tspan><tspan fill="#64748B"> active days</tspan></text>
  <line x1="692" y1="222" x2="692" y2="240" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="772" y="235" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['followers']}</tspan><tspan fill="#64748B"> followers</tspan></text>
</svg>
'''
    write_svg("hero-identity.svg", svg)


# ---------------------------------------------------------------------------
# 2. tech-spectrum.svg (02 // TECHNOLOGY SPECTRUM)
# ---------------------------------------------------------------------------
def build_tech_spectrum(ctx):
    w, h = 880, 384
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:11]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    tiles_svg = []
    tile_w, tile_h = 194, 112
    gap_x, gap_y = 16, 16
    start_x, start_y = 28, 72
    track_w = 162

    for idx, (name, bcount) in enumerate(top_8):
        col = idx % 4
        row = idx // 4
        tx = start_x + col * (tile_w + gap_x)
        ty = start_y + row * (tile_h + gap_y)
        pct = (bcount / total_bytes) * 100.0
        bar_w = max(4.0, (pct / 100.0) * track_w)
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#2DD4BF"
        badge = LANG_BADGES.get(name, escape(name[:2].upper()))
        kb_or_mb = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.0f} KB"
        rcnt = ctx["lang_repo_counts"].get(name, 0)
        rcnt_lbl = f"{rcnt} repo{'s' if rcnt != 1 else ''}"

        tiles_svg.append(f'''  <g>
    <rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="10" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
    <rect x="{tx+16}" y="{ty+14}" width="28" height="24" rx="6" fill="#131C24" stroke="#ffffff" stroke-opacity="0.07"/>
    <text x="{tx+30}" y="{ty+29.5}" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="{color}">{badge}</text>
    <text x="{tx+tile_w-16}" y="{ty+29}" text-anchor="end" class="mono" font-size="9.5" fill="#64748B">{rcnt_lbl}</text>
    <text x="{tx+16}" y="{ty+60}" class="sans" font-size="13" font-weight="600" fill="#F8FAFC">{escape(name)}</text>
    <text x="{tx+16}" y="{ty+79}" class="mono" font-size="11.5" font-weight="600" fill="#5EEAD4">{pct:.2f}%</text>
    <text x="{tx+tile_w-16}" y="{ty+79}" text-anchor="end" class="mono" font-size="9.5" fill="#64748B">{kb_or_mb}</text>
    <rect x="{tx+16}" y="{ty+93}" width="{track_w}" height="3" rx="1.5" fill="#ffffff" fill-opacity="0.06"/>
    <rect x="{tx+16}" y="{ty+93}" width="{bar_w:.2f}" height="3" rx="1.5" fill="{color}" fill-opacity="0.92"/>
  </g>''')

    total_mb = total_bytes / (1024 * 1024)
    # Build live 3-tier summary from actual top 6 languages
    t1 = " · ".join(f"{n} {(b/total_bytes)*100:.1f}%" for n, b in ranked[:2])
    t2 = " · ".join(f"{n} {(b/total_bytes)*100:.1f}%" for n, b in ranked[2:4])
    t3 = " · ".join(f"{n} {(b/total_bytes)*100:.1f}%" for n, b in ranked[4:6])

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
{card_shell(w, h, "specBg", "84%", "18%")}
{card_header(w, "02", "TECHNOLOGY SPECTRUM", f"{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB INDEXED", "#2DD4BF")}

  <!-- 4x2 Language Grid -->
{chr(10).join(tiles_svg)}

  <!-- Live Distribution Summary Strip -->
  <rect x="28" y="324" width="824" height="34" rx="8" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="165" y="345" text-anchor="middle" class="mono" font-size="10" fill="#94A3B8"><tspan fill="#5EEAD4">TIER 1</tspan> · {escape(t1)}</text>
  <line x1="302" y1="332" x2="302" y2="350" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="440" y="345" text-anchor="middle" class="mono" font-size="10" fill="#94A3B8"><tspan fill="#5EEAD4">TIER 2</tspan> · {escape(t2)}</text>
  <line x1="578" y1="332" x2="578" y2="350" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="715" y="345" text-anchor="middle" class="mono" font-size="10" fill="#94A3B8"><tspan fill="#5EEAD4">TIER 3</tspan> · {escape(t3)}</text>

  <text x="852" y="370" text-anchor="end" class="mono" font-size="8.5" fill="#475569">LONG TAIL: {tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg)


# ---------------------------------------------------------------------------
# 3. project-constellation.svg (03 // A UNIVERSE OF WORK)
# ---------------------------------------------------------------------------
def build_constellation(ctx):
    w, h = 880, 496
    cx, cy = 440, 272

    slots = [
        (275, 159, 28, 124, "left"),
        (302, 272, 28, 237, "left"),
        (275, 385, 28, 350, "left"),
        (605, 159, 646, 124, "right"),
        (578, 272, 646, 237, "right"),
        (605, 385, 646, 350, "right"),
    ]

    nodes_svg = []
    tethers_svg = []
    card_w, card_h = 206, 70

    for idx, repo in enumerate(ctx["pinned"][:6]):
        ox, oy, kx, ky, side = slots[idx]
        rname = repo["name"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        lcolor = LANG_COLORS.get(lang_name) or plang.get("color") or "#94A3B8"
        desc_lines = wrap_lines(repo.get("description") or f"{lang_name} repository", max_chars=32, max_lines=2)
        d1 = desc_lines[0]
        d2 = desc_lines[1] if len(desc_lines) > 1 else ""

        card_edge_x = kx + card_w if side == "left" else kx
        card_mid_y = ky + card_h / 2

        tethers_svg.append(
            f'  <line x1="{cx}" y1="{cy}" x2="{ox}" y2="{oy}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1" stroke-dasharray="3 4"/>\n'
            f'  <line x1="{ox}" y1="{oy}" x2="{card_edge_x}" y2="{card_mid_y:.0f}" stroke="{lcolor}" stroke-opacity="0.34" stroke-width="1"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="4.5" fill="#090A0F" stroke="{lcolor}" stroke-opacity="0.88" stroke-width="1.2"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="2" fill="{lcolor}"/>'
        )

        star_fill = "#5EEAD4" if stars > 0 else "#475569"
        d2_svg = f'<text x="{kx+14}" y="{ky+48}" class="sans" font-size="9.5" fill="#64748B">{escape(d2)}</text>' if d2 else ""
        nodes_svg.append(f'''  <g>
    <rect x="{kx}" y="{ky}" width="{card_w}" height="{card_h}" rx="10" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.07"/>
    <text x="{kx+14}" y="{ky+20}" class="sans" font-size="12.5" font-weight="600" fill="#F8FAFC">{escape(truncate_text(rname, 20))}</text>
    <text x="{kx+card_w-14}" y="{ky+20}" text-anchor="end" class="mono" font-size="10" fill="{star_fill}">★ {stars}</text>
    <text x="{kx+14}" y="{ky+35}" class="sans" font-size="9.5" fill="#94A3B8">{escape(d1)}</text>
    {d2_svg}
    <circle cx="{kx+18}" cy="{ky+59}" r="2.8" fill="{lcolor}"/>
    <text x="{kx+26}" y="{ky+62}" class="mono" font-size="9" fill="#CBD5E1">{escape(lang_name)}</text>
    <text x="{kx+card_w-14}" y="{ky+62}" text-anchor="end" class="mono" font-size="8.5" fill="#475569">⑂ {forks}</text>
  </g>''')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Project constellation orbital map for {escape(ctx['login'])}">
{card_shell(w, h, "spaceBg", "50%", "54%")}
{card_header(w, "03", "A UNIVERSE OF WORK", f"{len(ctx['pinned'][:6])} PINNED SYSTEMS · ORBITAL TOPOLOGY", "#38BDF8")}

  <!-- Axes & 3 Ultra-thin Concentric Rings -->
  <line x1="{cx-215}" y1="{cy}" x2="{cx+215}" y2="{cy}" stroke="#ffffff" stroke-opacity="0.04" stroke-width="1"/>
  <line x1="{cx}" y1="{cy-202}" x2="{cx}" y2="{cy+202}" stroke="#ffffff" stroke-opacity="0.04" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="76" fill="none" stroke="#2DD4BF" stroke-opacity="0.10" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="138" fill="none" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="200" fill="none" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy-76}" r="1.6" fill="#5EEAD4" fill-opacity="0.35"/>
  <circle cx="{cx}" cy="{cy+76}" r="1.6" fill="#5EEAD4" fill-opacity="0.35"/>

  <!-- Tethers & Orbital Anchors -->
{chr(10).join(tethers_svg)}

  <!-- Center Hub -->
  <circle cx="{cx}" cy="{cy}" r="48" fill="none" stroke="#2DD4BF" stroke-opacity="0.22" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="40" fill="#0D1318" stroke="#2DD4BF" stroke-opacity="0.36" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy-14}" r="2.2" fill="#34D399"/>
  <text x="{cx}" y="{cy+3}" text-anchor="middle" class="mono" font-size="10.5" font-weight="600" fill="#F8FAFC">@{escape(ctx['login'])}</text>
  <text x="{cx}" y="{cy+17}" text-anchor="middle" class="mono" font-size="8" fill="#5EEAD4" letter-spacing="1.4">HUB</text>

  <!-- Orbiting Project Cards -->
{chr(10).join(nodes_svg)}

  <!-- Unified Footer Bar -->
  <rect x="28" y="446" width="824" height="28" rx="7" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="44" y="464" class="mono" font-size="9.5" fill="#64748B">ORBITAL TOPOLOGY · {len(ctx['pinned'][:6])} PINNED REPOSITORIES</text>
  <text x="836" y="464" text-anchor="end" class="mono" font-size="9.5" fill="#5EEAD4">{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} PUBLIC REPOS</text>
</svg>
'''
    write_svg("project-constellation.svg", svg)


# ---------------------------------------------------------------------------
# 4. contribution-city.svg (04 // CONTRIBUTION CITY — 3D Isometric Skyline)
# ---------------------------------------------------------------------------
def build_contribution_city(ctx):
    w, h = 880, 368
    origin_x, origin_y = 352.0, 88.0
    tw, th = 8.2, 4.2

    cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cells.append((c_idx, r_idx, day["contributionCount"]))
    cells.sort(key=lambda item: (item[0] + item[1], item[0]))

    peak_count = max(1, ctx["peak_day"]["contributionCount"])
    max_tower_px = 68.0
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
                f'<polygon points="{pts}" fill="#0B2E2B" fill-opacity="0.72" stroke="#185C55" stroke-opacity="0.50" stroke-width="0.55"/>'
            )
        else:
            bh = 5.5 + ((cnt ** 0.72) / scale_denom) * max_tower_px
            ratio = cnt / peak_count
            if ratio >= 0.45:
                c_top, c_left, c_right = "#CCFBF1", "#5EEAD4", "#14B8A6"
            elif ratio >= 0.18:
                c_top, c_left, c_right = "#99F6E4", "#2DD4BF", "#0F766E"
            else:
                c_top, c_left, c_right = "#5EEAD4", "#14B8A6", "#115E59"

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
                f'<polygon points="{left_face}" fill="{c_left}" stroke="#062321" stroke-opacity="0.35" stroke-width="0.45"/>'
                f'<polygon points="{right_face}" fill="{c_right}" stroke="#062321" stroke-opacity="0.35" stroke-width="0.45"/>'
                f'<polygon points="{top_face}" fill="{c_top}" stroke="#ffffff" stroke-opacity="0.22" stroke-width="0.45"/>'
            )

    density = (ctx["active_days"] / max(1, ctx["total_days"])) * 100.0
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="3D Isometric Contribution City for {escape(ctx['login'])}">
{card_shell(w, h, "cityBg", "66%", "55%")}
{card_header(w, "04", "CONTRIBUTION CITY", f"{escape(ctx['date_range_label'])} · ISOMETRIC SKYLINE", "#5EEAD4")}

  <!-- Left Telemetry Panel -->
  <rect x="28" y="72" width="232" height="268" rx="10" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="44" y="100" class="mono" font-size="9.5" font-weight="600" fill="#5EEAD4" letter-spacing="1.8">ANNUAL OUTPUT</text>
  <text x="44" y="144" class="sans" font-size="40" font-weight="700" fill="#F8FAFC">{ctx['total_contributions']}</text>
  <text x="44" y="164" class="sans" font-size="12" fill="#99F6E4" fill-opacity="0.88">contributions in the last year</text>

  <line x1="44" y1="182" x2="244" y2="182" stroke="#ffffff" stroke-opacity="0.06"/>

  <text x="44" y="206" class="mono" font-size="10.5" fill="#64748B">ACTIVE DAYS</text>
  <text x="244" y="206" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#F8FAFC">{ctx['active_days']} ({density:.1f}%)</text>

  <text x="44" y="228" class="mono" font-size="10.5" fill="#64748B">BUSIEST DAY</text>
  <text x="244" y="228" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="#5EEAD4">{ctx['peak_day']['contributionCount']} / day</text>

  <text x="44" y="250" class="mono" font-size="10.5" fill="#64748B">PEAK DATE</text>
  <text x="244" y="250" text-anchor="end" class="mono" font-size="10.5" fill="#CBD5E1">{ctx['peak_day']['date']}</text>

  <text x="44" y="272" class="mono" font-size="10.5" fill="#64748B">STREAK</text>
  <text x="244" y="272" text-anchor="end" class="mono" font-size="10.5" fill="#CBD5E1">{ctx['cur_streak']}d cur · {ctx['best_streak']}d max</text>

  <line x1="44" y1="292" x2="244" y2="292" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="44" y="314" class="mono" font-size="10" font-weight="600" fill="#5EEAD4">@{escape(ctx['login'])}</text>
  <text x="44" y="328" class="mono" font-size="8.5" fill="#64748B">52w × 7d Isometric Elevation</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>
</svg>
'''
    write_svg("contribution-city.svg", svg)


# ---------------------------------------------------------------------------
# 5. energy-field.svg (05 // MOMENTUM & CONTRIBUTION TRAIL)
# ---------------------------------------------------------------------------
def build_energy_field(ctx):
    w, h = 880, 276
    start_x, start_y = 62, 92
    cell, gap = 11, 4
    pitch = cell + gap

    level_colors = {
        "NONE": "#121820",
        "FIRST_QUARTILE": "#134E4A",
        "SECOND_QUARTILE": "#0F766E",
        "THIRD_QUARTILE": "#14B8A6",
        "FOURTH_QUARTILE": "#5EEAD4",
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
            month_labels.append(f'<text x="{mx}" y="80" class="mono" font-size="9.5" fill="#64748B">{m_abbr}</text>')
            last_month = m_abbr

    cells_svg = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx = start_x + c_idx * pitch
            cy = start_y + r_idx * pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, "#121820")
            if lv == "NONE":
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" stroke="#ffffff" stroke-opacity="0.03"/>'
                )
            else:
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
                )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="52-week contribution energy field for {escape(ctx['login'])}">
{card_shell(w, h, "energyBg", "78%", "52%")}
{card_header(w, "05", "MOMENTUM & CONTRIBUTION TRAIL", f"{len(ctx['weeks'])}-WEEK MATRIX · {escape(ctx['date_range_label'])}", "#34D399")}

  <!-- Month Axis -->
  {"".join(month_labels)}

  <!-- Weekday Axis -->
  <text x="30" y="{start_y + 1*pitch + 9}" class="mono" font-size="9" fill="#64748B">Mon</text>
  <text x="30" y="{start_y + 3*pitch + 9}" class="mono" font-size="9" fill="#64748B">Wed</text>
  <text x="30" y="{start_y + 5*pitch + 9}" class="mono" font-size="9" fill="#64748B">Fri</text>

  <!-- 52x7 Contribution Matrix -->
  <g>
    {"".join(cells_svg)}
  </g>

  <!-- Unified Footer Metrics & Legend -->
  <rect x="28" y="216" width="624" height="34" rx="8" fill="#0D1318" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="46" y="237" class="mono" font-size="11"><tspan fill="#34D399" font-weight="600">{ctx['total_contributions']}</tspan><tspan fill="#64748B"> contribs</tspan></text>
  <line x1="160" y1="224" x2="160" y2="242" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="176" y="237" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['active_days']}</tspan><tspan fill="#64748B"> active days</tspan></text>
  <line x1="296" y1="224" x2="296" y2="242" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="312" y="237" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['cur_streak']}d</tspan><tspan fill="#64748B"> current</tspan></text>
  <line x1="406" y1="224" x2="406" y2="242" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="422" y="237" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['best_streak']}d</tspan><tspan fill="#64748B"> peak</tspan></text>
  <line x1="510" y1="224" x2="510" y2="242" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="526" y="237" class="mono" font-size="11"><tspan fill="#5EEAD4" font-weight="600">{ctx['peak_day']['contributionCount']}</tspan><tspan fill="#64748B"> busiest day</tspan></text>

  <!-- Intensity Legend -->
  <text x="734" y="236" text-anchor="end" class="mono" font-size="9.5" fill="#64748B">LESS</text>
  <rect x="744" y="227" width="10" height="10" rx="2" fill="#121820" stroke="#ffffff" stroke-opacity="0.05"/>
  <rect x="758" y="227" width="10" height="10" rx="2" fill="#134E4A"/>
  <rect x="772" y="227" width="10" height="10" rx="2" fill="#0F766E"/>
  <rect x="786" y="227" width="10" height="10" rx="2" fill="#14B8A6"/>
  <rect x="800" y="227" width="10" height="10" rx="2" fill="#5EEAD4"/>
  <text x="820" y="236" class="mono" font-size="9.5" fill="#64748B">MORE</text>
</svg>
'''
    write_svg("energy-field.svg", svg)


# ---------------------------------------------------------------------------
# 6. README.md (Cohesive, Non-Redundant, Editorial UI/UX)
# ---------------------------------------------------------------------------
def build_readme(ctx):
    pinned_rows = []
    for repo in ctx["pinned"]:
        rname = repo["name"]
        rurl = repo["url"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        lang_edges = [e["node"]["name"] for e in (repo.get("languages") or {}).get("edges", [])[:3]]
        if not lang_edges and repo.get("primaryLanguage"):
            lang_edges = [repo["primaryLanguage"]["name"]]
        stack_str = " · ".join(f"`{l}`" for l in lang_edges) if lang_edges else "`Code`"
        desc = (repo.get("description") or "Public repository.").replace("\n", " ").replace("|", "\\|").strip()
        pinned_rows.append(f"| [`{rname}`]({rurl}) | {stack_str} | {desc} | `★ {stars}` `⑂ {forks}` |")
    pinned_table = "\n".join(pinned_rows)

    peak_dt = datetime.strptime(ctx["peak_day"]["date"], "%Y-%m-%d").strftime("%b %d, %Y")

    readme = f'''<p align="center">
  <img src="https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&left_text=PROFILE%20VIEWS&left_color=090A0F&right_color=0F766E" alt="Profile Views" />
</p>

<p align="center">
  <sub>
    <a href="#01--identity">Identity</a> &nbsp;·&nbsp;
    <a href="#02--technology-spectrum">Tech Spectrum</a> &nbsp;·&nbsp;
    <a href="#03--pinned-systems">Pinned Systems</a> &nbsp;·&nbsp;
    <a href="#04--the-city-i-built-this-year">3D City</a> &nbsp;·&nbsp;
    <a href="#05--momentum--contribution-trail">Momentum</a> &nbsp;·&nbsp;
    <a href="#connect">Connect</a>
  </sub>
</p>

<a id="01--identity"></a>

<p align="center">
  <img src="./assets/hero-identity.svg" width="100%" alt="{ctx['name']} (@{ctx['login']}) — Live GitHub Profile Identity" />
</p>

<p align="center"><sub>✦</sub></p>

<a id="02--technology-spectrum"></a>

<p align="center">
  <img src="./assets/tech-spectrum.svg" width="100%" alt="Technology Spectrum — Live Byte-Weighted Language Telemetry" />
</p>

<p align="center"><sub>✦</sub></p>

<a id="03--pinned-systems"></a>

<p align="center">
  <img src="./assets/project-constellation.svg" width="100%" alt="A Universe of Work — Live Pinned Repository Topology" />
</p>

<details>
<summary><sub>Inspect Pinned Repository Architecture &amp; Direct Links</sub></summary>
<br />

| Repository | Stack | Architecture &amp; Description | Metrics |
| :--- | :--- | :--- | :---: |
{pinned_table}

</details>

<p align="center"><sub>✦</sub></p>

<a id="04--the-city-i-built-this-year"></a>

<p align="center">
  <img src="./assets/contribution-city.svg" width="100%" alt="Contribution City — Live 3D Isometric Contribution Skyline for @{ctx['login']}" />
</p>

<p align="center">
  <sub>Every isometric tower represents one calendar day across the trailing {len(ctx['weeks'])} weeks (<code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}).</sub>
</p>

<p align="center"><sub>✦</sub></p>

<a id="05--momentum--contribution-trail"></a>

<p align="center">
  <img src="./assets/energy-field.svg" width="100%" alt="Momentum & Contribution Trail — Live 52-Week Activity Matrix" />
</p>

<p align="center"><sub>✦</sub></p>

<a id="connect"></a>

<p align="center">
  <sub>
    <a href="{ctx['url']}">GitHub</a> &nbsp;·&nbsp;
    <a href="https://www.linkedin.com/in/shivanshconnection/">LinkedIn</a> &nbsp;·&nbsp;
    <a href="mailto:shivanshconnection@gmail.com">Email</a> &nbsp;·&nbsp;
    <code>{ctx['location']}</code> &nbsp;·&nbsp;
    <code>Synced {ctx['synced_utc']}</code>
  </sub>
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
