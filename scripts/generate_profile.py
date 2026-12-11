#!/usr/bin/env python3
"""
Live GitHub Profile Visual System Generator for @sirshivansh.

Fetches real-time user profile, avatar, repositories, byte-weighted language
distribution, pinned systems, and 52-week contribution calendar from the GitHub
REST + GraphQL APIs, then renders 5 static, self-contained obsidian-emerald SVGs
and README.md with zero hardcoded metrics or CSS animations.
"""

import base64
import json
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
    hdrs = {"User-Agent": f"{USERNAME}-profile-generator/2.0"}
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
        "User-Agent": f"{USERNAME}-profile-generator/2.0",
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
            repositoryTopics(first: 8) {
              nodes { topic { name } }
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

    # Aggregate byte-weighted language totals across owned public non-fork repos
    lang_bytes = {}
    lang_colors_api = {}
    topics_set = []
    for repo in owned_nodes:
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            lsize = edge["size"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + lsize
            if edge["node"].get("color"):
                lang_colors_api[lname] = edge["node"]["color"]
        for t in repo["repositoryTopics"]["nodes"]:
            tname = t["topic"]["name"]
            if tname not in topics_set:
                topics_set.append(tname)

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
        "owned_repos": owned_nodes,
        "pinned": pinned[:6],
        "topics": topics_set,
    }


def strip_non_ascii_emoji(text):
    # Remove emoji / variation selectors that render inconsistently in SVG fonts
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def wrap_two_lines(text, max_chars=66):
    text = strip_non_ascii_emoji(text)
    if len(text) <= max_chars:
        return text, ""
    words = text.split(" ")
    line1 = []
    cur_len = 0
    split_idx = len(words)
    for i, word in enumerate(words):
        add = len(word) + (1 if line1 else 0)
        if cur_len + add > max_chars:
            split_idx = i
            break
        line1.append(word)
        cur_len += add
    line2 = " ".join(words[split_idx:])
    if len(line2) > max_chars:
        line2 = line2[: max_chars - 1].rstrip() + "…"
    return " ".join(line1), line2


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


def build_hero(ctx):
    w, h = 880, 272
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 186
    pills_svg = []
    for name, bcount in top4:
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        pw = max(92, len(label) * 7 + 48)
        pills_svg.append(
            f'<rect x="{pill_x}" y="170" width="{pw}" height="24" rx="12" fill="#0A191C" stroke="#2DD4BF" stroke-opacity="0.32" stroke-width="1"/>'
            f'<text x="{pill_x + pw/2:.1f}" y="185.5" text-anchor="middle" class="mono" font-size="10" fill="#CBD5E1">{escape(label)} <tspan fill="#5EEAD4">{pct:.0f}%</tspan></text>'
        )
        pill_x += pw + 8

    bio_l1, bio_l2 = wrap_two_lines(ctx["bio"], max_chars=66)
    loc_text = f" · {escape(ctx['location'])}" if ctx["location"] else ""

    bio_l2_svg = ""
    if bio_l2:
        bio_l2_svg = (
            f'<path d="M191 130 L192.5 134 L196.5 135.5 L192.5 137 L191 141 L189.5 137 L185.5 135.5 L189.5 134 Z" fill="#2DD4BF"/>'
            f'<text x="203" y="139" class="sans" font-size="12.5" fill="#94A3B8">{escape(bio_l2)}<tspan class="mono" font-size="11" fill="#64748B">{loc_text}</tspan></text>'
        )
    elif loc_text:
        bio_l2_svg = f'<text x="186" y="139" class="mono" font-size="11" fill="#64748B">{escape(ctx["location"])}</text>'

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#072A27"/>
      <stop offset="45%" stop-color="#081C21"/>
      <stop offset="100%" stop-color="#090A0F"/>
    </linearGradient>
    <radialGradient id="topGlow" cx="14%" cy="18%" r="55%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.16"/>
      <stop offset="60%" stop-color="#0F766E" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rightOrb" cx="88%" cy="46%" r="32%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="avatarClip">
      <circle cx="98" cy="112" r="50"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Obsidian-Emerald Frame -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="url(#bgGrad)" stroke="#2DD4BF" stroke-opacity="0.28"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#topGlow)"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#rightOrb)"/>

  <!-- Inner Glass Hairline Panel -->
  <rect x="14" y="14" width="{w-28}" height="{h-28}" rx="11" fill="#090A0F" fill-opacity="0.34" stroke="#ffffff" stroke-opacity="0.07"/>

  <!-- Subtle Orbital Arc -->
  <path d="M168 58 Q330 22 490 64" fill="none" stroke="#2DD4BF" stroke-opacity="0.16" stroke-width="1"/>
  <circle cx="826" cy="96" r="2.2" fill="#5EEAD4" fill-opacity="0.55"/>

  <!-- Right Star Telemetry Rings -->
  <circle cx="766" cy="104" r="56" fill="none" stroke="#2DD4BF" stroke-opacity="0.16" stroke-width="1"/>
  <circle cx="766" cy="104" r="42" fill="#090A0F" fill-opacity="0.38" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>
  <text x="766" y="108" text-anchor="middle" class="sans" font-size="30" font-weight="700" fill="#5EEAD4">{ctx['owned_stars']}</text>
  <text x="766" y="125" text-anchor="middle" class="mono" font-size="8.5" font-weight="600" fill="#CBD5E1" letter-spacing="1.6">OWNED STARS</text>
  <text x="766" y="158" text-anchor="middle" class="mono" font-size="8.5" fill="#64748B">{ctx['total_stars']} TOTAL PUBLIC</text>

  <!-- Left Avatar Portrait -->
  <circle cx="98" cy="112" r="59" fill="none" stroke="#2DD4BF" stroke-opacity="0.34" stroke-width="1"/>
  <circle cx="98" cy="112" r="52" fill="#090A0F" stroke="#5EEAD4" stroke-opacity="0.55" stroke-width="1.5"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="48" y="62" width="100" height="100" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>

  <!-- Avatar Tag -->
  <rect x="48" y="174" width="100" height="20" rx="10" fill="#0A171B" stroke="#ffffff" stroke-opacity="0.08"/>
  <circle cx="61" cy="184" r="2.6" fill="#34D399"/>
  <text x="69" y="187.5" class="mono" font-size="8.5" fill="#94A3B8" letter-spacing="0.6">@{escape(ctx['login'][:11])}</text>

  <!-- Identity Copy -->
  <text x="186" y="54" class="mono" font-size="11.5" font-weight="600" fill="#5EEAD4" letter-spacing="0.6">@{escape(ctx['login'])}</text>
  <text x="292" y="54" class="mono" font-size="10" fill="#64748B">· LIVE GITHUB TELEMETRY</text>
  <text x="186" y="92" class="sans" font-size="31" font-weight="700" fill="#F8FAFC" letter-spacing="-0.3">{escape(ctx['name'])}</text>
  <text x="186" y="118" class="sans" font-size="12.5" fill="#CBD5E1">{escape(bio_l1)}</text>
  {bio_l2_svg}
  {"".join(pills_svg)}

  <!-- Bottom Telemetry Strip -->
  <rect x="32" y="210" width="816" height="32" rx="8" fill="#090A0F" fill-opacity="0.72" stroke="#ffffff" stroke-opacity="0.07"/>
  <text x="114" y="230" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['owned_repo_count']}</tspan><tspan fill="#64748B"> owned repos</tspan></text>
  <line x1="196" y1="218" x2="196" y2="234" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="278" y="230" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['total_repos']}</tspan><tspan fill="#64748B"> public</tspan></text>
  <line x1="360" y1="218" x2="360" y2="234" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="446" y="230" text-anchor="middle" class="mono" font-size="11"><tspan fill="#5EEAD4" font-weight="600">{ctx['total_contributions']}</tspan><tspan fill="#64748B"> contributions</tspan></text>
  <line x1="532" y1="218" x2="532" y2="234" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="614" y="230" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['active_days']}</tspan><tspan fill="#64748B"> active days</tspan></text>
  <line x1="696" y1="218" x2="696" y2="234" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="772" y="230" text-anchor="middle" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['followers']}</tspan><tspan fill="#64748B"> followers</tspan></text>
</svg>
'''
    write_svg("hero-identity.svg", svg)


def build_contribution_city(ctx):
    w, h = 880, 360
    origin_x, origin_y = 342.0, 66.0
    tw, th = 8.4, 4.4

    cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cells.append((c_idx, r_idx, day["contributionCount"]))
    cells.sort(key=lambda item: (item[0] + item[1], item[0]))

    peak_count = max(1, ctx["peak_day"]["contributionCount"])
    # Scale max tower height cleanly to ~76px regardless of whether peak is 10 or 100
    max_tower_px = 70.0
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
                f'<polygon points="{pts}" fill="#0B3330" fill-opacity="0.72" stroke="#185C55" stroke-opacity="0.55" stroke-width="0.6"/>'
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
  <defs>
    <linearGradient id="cityBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#07312D"/>
      <stop offset="52%" stop-color="#082425"/>
      <stop offset="100%" stop-color="#090F14"/>
    </linearGradient>
    <radialGradient id="cityGlow" cx="68%" cy="55%" r="55%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Obsidian-Emerald Card -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="url(#cityBg)" stroke="#2DD4BF" stroke-opacity="0.28"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#cityGlow)"/>

  <!-- Left Telemetry Panel -->
  <text x="36" y="48" class="mono" font-size="10.5" font-weight="600" fill="#5EEAD4" letter-spacing="2.4">CONTRIBUTION CITY</text>
  <text x="36" y="92" class="sans" font-size="42" font-weight="700" fill="#F8FAFC">{ctx['total_contributions']}</text>
  <text x="36" y="114" class="sans" font-size="13" fill="#99F6E4" fill-opacity="0.88">contributions in the last year</text>

  <line x1="36" y1="134" x2="236" y2="134" stroke="#2DD4BF" stroke-opacity="0.16" stroke-width="1"/>

  <text x="36" y="158" class="mono" font-size="11.5" fill="#99F6E4" fill-opacity="0.82">{ctx['active_days']} active days ({density:.1f}%)</text>
  <text x="36" y="178" class="mono" font-size="11.5" fill="#99F6E4" fill-opacity="0.82">Busiest day: {ctx['peak_day']['contributionCount']} ({ctx['peak_day']['date']})</text>
  <text x="36" y="198" class="mono" font-size="11.5" fill="#94A3B8">Streak: {ctx['cur_streak']}d current · {ctx['best_streak']}d peak</text>
  <text x="36" y="218" class="mono" font-size="11.5" fill="#64748B">Grid: {len(ctx['weeks'])} weeks × 7 days</text>

  <!-- Bottom Left Attribution -->
  <text x="36" y="314" class="mono" font-size="11" font-weight="600" fill="#5EEAD4">@{escape(ctx['login'])}</text>
  <text x="36" y="332" class="mono" font-size="9.5" fill="#64748B">3D Isometric Skyline · Peak {ctx['peak_day']['contributionCount']}/day</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>

  <text x="{w-32}" y="332" text-anchor="end" class="mono" font-size="9.5" fill="#5EEAD4" fill-opacity="0.65">{escape(ctx['date_range_label'])} · ISOMETRIC VIEW</text>
</svg>
'''
    write_svg("contribution-city.svg", svg)


def build_tech_spectrum(ctx):
    w, h = 880, 360
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:11]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    tiles_svg = []
    tile_w, tile_h = 192, 108
    gap_x, gap_y = 16, 16
    start_x, start_y = 32, 72
    track_w = 160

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

        tiles_svg.append(f'''  <g>
    <rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="10" fill="#0F1218" stroke="#ffffff" stroke-opacity="0.06"/>
    <rect x="{tx+16}" y="{ty+15}" width="28" height="24" rx="6" fill="#151A24" stroke="#ffffff" stroke-opacity="0.06"/>
    <text x="{tx+30}" y="{ty+30.5}" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="{color}">{badge}</text>
    <text x="{tx+tile_w-16}" y="{ty+30}" text-anchor="end" class="mono" font-size="10" fill="#475569">0{idx+1}</text>
    <text x="{tx+16}" y="{ty+60}" class="sans" font-size="13" font-weight="600" fill="#F8FAFC">{escape(name)}</text>
    <text x="{tx+16}" y="{ty+79}" class="mono" font-size="11.5" font-weight="600" fill="#94A3B8">{pct:.2f}%</text>
    <text x="{tx+tile_w-16}" y="{ty+79}" text-anchor="end" class="mono" font-size="9.5" fill="#475569">{kb_or_mb}</text>
    <rect x="{tx+16}" y="{ty+91}" width="{track_w}" height="2" rx="1" fill="#ffffff" fill-opacity="0.06"/>
    <rect x="{tx+16}" y="{ty+91}" width="{bar_w:.2f}" height="2" rx="1" fill="{color}" fill-opacity="0.9"/>
  </g>''')

    total_mb = total_bytes / (1024 * 1024)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
  <defs>
    <radialGradient id="specGlow" cx="85%" cy="15%" r="60%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Card -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="#090A0F" stroke="#2DD4BF" stroke-opacity="0.22"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#specGlow)"/>

  <!-- Header -->
  <circle cx="36" cy="34" r="2.5" fill="#2DD4BF"/>
  <text x="48" y="38" class="mono" font-size="11" font-weight="600" fill="#5EEAD4" letter-spacing="2.4">TECHNOLOGY SPECTRUM</text>
  <text x="848" y="38" text-anchor="end" class="mono" font-size="10" fill="#64748B" letter-spacing="1.2">{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB INDEXED</text>
  <line x1="32" y1="54" x2="848" y2="54" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>

  <!-- 4x2 Language Grid -->
{chr(10).join(tiles_svg)}

  <!-- Footer -->
  <line x1="32" y1="322" x2="848" y2="322" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <text x="32" y="341" class="mono" font-size="9.5" fill="#475569">LIVE BYTE-WEIGHTED SOURCE DISTRIBUTION (FORKS EXCLUDED)</text>
  <text x="848" y="341" text-anchor="end" class="mono" font-size="9.5" fill="#475569">{tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg)


def build_constellation(ctx):
    w, h = 880, 480
    cx, cy = 440, 264

    slots = [
        (270, 158, 40, 126, "left"),
        (302, 264, 40, 232, "left"),
        (270, 370, 40, 338, "left"),
        (610, 158, 644, 126, "right"),
        (578, 264, 644, 232, "right"),
        (610, 370, 644, 338, "right"),
    ]

    nodes_svg = []
    tethers_svg = []
    card_w, card_h = 196, 64

    for idx, repo in enumerate(ctx["pinned"][:6]):
        ox, oy, kx, ky, side = slots[idx]
        rname = repo["name"]
        stars = repo["stargazerCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        lcolor = LANG_COLORS.get(lang_name) or plang.get("color") or "#94A3B8"
        sub = truncate_text(repo.get("description") or f"{lang_name} repository", max_chars=32)

        card_edge_x = kx + card_w if side == "left" else kx
        card_mid_y = ky + card_h / 2

        tethers_svg.append(
            f'  <line x1="{cx}" y1="{cy}" x2="{ox}" y2="{oy}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1" stroke-dasharray="3 4"/>\n'
            f'  <line x1="{ox}" y1="{oy}" x2="{card_edge_x}" y2="{card_mid_y:.0f}" stroke="{lcolor}" stroke-opacity="0.32" stroke-width="1"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="4.5" fill="#090A0F" stroke="{lcolor}" stroke-opacity="0.85" stroke-width="1.2"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="2" fill="{lcolor}"/>'
        )

        star_fill = "#CBD5E1" if stars > 0 else "#475569"
        nodes_svg.append(f'''  <g>
    <rect x="{kx}" y="{ky}" width="{card_w}" height="{card_h}" rx="10" fill="#0F1218" stroke="#ffffff" stroke-opacity="0.07"/>
    <text x="{kx+14}" y="{ky+23}" class="sans" font-size="12.5" font-weight="600" fill="#F8FAFC">{escape(truncate_text(rname, 19))}</text>
    <text x="{kx+card_w-14}" y="{ky+23}" text-anchor="end" class="mono" font-size="10.5" fill="{star_fill}">★ {stars}</text>
    <text x="{kx+14}" y="{ky+39}" class="sans" font-size="10" fill="#64748B">{escape(sub)}</text>
    <circle cx="{kx+18}" cy="{ky+52}" r="3" fill="{lcolor}"/>
    <text x="{kx+26}" y="{ky+55}" class="mono" font-size="9.5" fill="#94A3B8">{escape(lang_name)}</text>
  </g>''')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Project constellation orbital map for {escape(ctx['login'])}">
  <defs>
    <radialGradient id="spaceGlow" cx="50%" cy="55%" r="52%">
      <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.08"/>
      <stop offset="45%" stop-color="#38BDF8" stop-opacity="0.02"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Canvas -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="#090A0F" stroke="#2DD4BF" stroke-opacity="0.22"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#spaceGlow)"/>

  <!-- Header -->
  <circle cx="36" cy="34" r="2.5" fill="#38BDF8"/>
  <text x="48" y="38" class="mono" font-size="11" font-weight="600" fill="#5EEAD4" letter-spacing="2.4">A UNIVERSE OF WORK</text>
  <text x="848" y="38" text-anchor="end" class="mono" font-size="10" fill="#64748B" letter-spacing="1.2">PINNED REPOSITORIES · ORBITAL TOPOLOGY</text>
  <line x1="32" y1="54" x2="848" y2="54" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>

  <!-- Axes & 3 Ultra-thin Concentric Rings -->
  <line x1="{cx-220}" y1="{cy}" x2="{cx+220}" y2="{cy}" stroke="#ffffff" stroke-opacity="0.03" stroke-width="1"/>
  <line x1="{cx}" y1="{cy-198}" x2="{cx}" y2="{cy+198}" stroke="#ffffff" stroke-opacity="0.03" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="76" fill="none" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="138" fill="none" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="200" fill="none" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy-76}" r="1.5" fill="#ffffff" fill-opacity="0.18"/>
  <circle cx="{cx}" cy="{cy+76}" r="1.5" fill="#ffffff" fill-opacity="0.18"/>

  <!-- Tethers & Orbital Anchors -->
{chr(10).join(tethers_svg)}

  <!-- Center Node -->
  <circle cx="{cx}" cy="{cy}" r="48" fill="none" stroke="#2DD4BF" stroke-opacity="0.24" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="40" fill="#0F1218" stroke="#2DD4BF" stroke-opacity="0.32" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy-14}" r="2.2" fill="#34D399"/>
  <text x="{cx}" y="{cy+3}" text-anchor="middle" class="mono" font-size="10.5" font-weight="600" fill="#F8FAFC">@{escape(ctx['login'])}</text>
  <text x="{cx}" y="{cy+17}" text-anchor="middle" class="mono" font-size="8" fill="#5EEAD4" letter-spacing="1.4">CORE</text>

  <!-- Orbiting Project Cards -->
{chr(10).join(nodes_svg)}

  <!-- Footer -->
  <line x1="32" y1="444" x2="848" y2="444" stroke="#ffffff" stroke-opacity="0.05" stroke-width="1"/>
  <text x="32" y="463" class="mono" font-size="9.5" fill="#475569">CONSTELLATION: {len(ctx['pinned'][:6])} PINNED SYSTEMS · 3 CONCENTRIC ORBITS</text>
  <text x="848" y="463" text-anchor="end" class="mono" font-size="9.5" fill="#475569">{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} REPOS</text>
</svg>
'''
    write_svg("project-constellation.svg", svg)


def build_energy_field(ctx):
    w, h = 880, 268
    start_x, start_y = 60, 88
    cell, gap = 11, 4
    pitch = cell + gap

    level_colors = {
        "NONE": "#131722",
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
            month_labels.append(f'<text x="{mx}" y="76" class="mono" font-size="9.5" fill="#475569">{m_abbr}</text>')
            last_month = m_abbr

    cells_svg = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx = start_x + c_idx * pitch
            cy = start_y + r_idx * pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, "#131722")
            if lv == "NONE":
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" stroke="#ffffff" stroke-opacity="0.03"/>'
                )
            else:
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
                )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="52-week contribution energy field for {escape(ctx['login'])}">
  <defs>
    <radialGradient id="energyGlow" cx="78%" cy="50%" r="55%">
      <stop offset="0%" stop-color="#14B8A6" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#090A0F" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; }}
    .mono {{ font-family: {FONT_MONO}; }}
  </style>

  <!-- Outer Card -->
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="#090A0F" stroke="#2DD4BF" stroke-opacity="0.22"/>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="13.5" fill="url(#energyGlow)"/>

  <!-- Header -->
  <circle cx="36" cy="34" r="2.5" fill="#34D399"/>
  <text x="48" y="38" class="mono" font-size="11" font-weight="600" fill="#5EEAD4" letter-spacing="2.4">MOMENTUM &amp; CONTRIBUTION TRAIL</text>
  <text x="848" y="38" text-anchor="end" class="mono" font-size="10" fill="#64748B" letter-spacing="1.2">{len(ctx['weeks'])}-WEEK TRAIL · {escape(ctx['date_range_label'])}</text>
  <line x1="32" y1="54" x2="848" y2="54" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>

  <!-- Month Axis -->
  {"".join(month_labels)}

  <!-- Weekday Axis -->
  <text x="32" y="{start_y + 1*pitch + 9}" class="mono" font-size="9" fill="#475569">Mon</text>
  <text x="32" y="{start_y + 3*pitch + 9}" class="mono" font-size="9" fill="#475569">Wed</text>
  <text x="32" y="{start_y + 5*pitch + 9}" class="mono" font-size="9" fill="#475569">Fri</text>

  <!-- 52x7 Contribution Matrix -->
  <g>
    {"".join(cells_svg)}
  </g>

  <!-- Footer Metrics & Legend -->
  <rect x="32" y="210" width="600" height="34" rx="8" fill="#0F1218" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="48" y="231" class="mono" font-size="11"><tspan fill="#34D399" font-weight="600">{ctx['total_contributions']}</tspan><tspan fill="#64748B"> contribs</tspan></text>
  <line x1="158" y1="218" x2="158" y2="236" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="174" y="231" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['active_days']}</tspan><tspan fill="#64748B"> active days</tspan></text>
  <line x1="290" y1="218" x2="290" y2="236" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="306" y="231" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['cur_streak']}d</tspan><tspan fill="#64748B"> streak</tspan></text>
  <line x1="396" y1="218" x2="396" y2="236" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="412" y="231" class="mono" font-size="11"><tspan fill="#F8FAFC" font-weight="600">{ctx['best_streak']}d</tspan><tspan fill="#64748B"> peak</tspan></text>
  <line x1="496" y1="218" x2="496" y2="236" stroke="#ffffff" stroke-opacity="0.06"/>
  <text x="512" y="231" class="mono" font-size="11"><tspan fill="#5EEAD4" font-weight="600">{ctx['peak_day']['contributionCount']}</tspan><tspan fill="#64748B"> busiest day</tspan></text>

  <!-- Intensity Legend -->
  <text x="722" y="230" text-anchor="end" class="mono" font-size="9.5" fill="#475569">LESS</text>
  <rect x="732" y="221" width="10" height="10" rx="2" fill="#131722" stroke="#ffffff" stroke-opacity="0.05"/>
  <rect x="746" y="221" width="10" height="10" rx="2" fill="#134E4A"/>
  <rect x="760" y="221" width="10" height="10" rx="2" fill="#0F766E"/>
  <rect x="774" y="221" width="10" height="10" rx="2" fill="#14B8A6"/>
  <rect x="788" y="221" width="10" height="10" rx="2" fill="#5EEAD4"/>
  <text x="808" y="230" class="mono" font-size="9.5" fill="#475569">MORE</text>
</svg>
'''
    write_svg("energy-field.svg", svg)


def build_readme(ctx):
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top_langs = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:8]

    lang_rows = []
    for name, bcount in top_langs:
        pct = (bcount / total_bytes) * 100.0
        size_str = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.1f} KB"
        repos_using = sum(
            1 for r in ctx["owned_repos"]
            if any(e["node"]["name"] == name for e in r["languages"]["edges"])
        )
        lang_rows.append(
            f"| `{name}` | **{pct:.2f}%** | `{size_str}` | {repos_using} repo{'s' if repos_using != 1 else ''} |"
        )
    lang_table = "\n".join(lang_rows)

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
        pinned_rows.append(f"| [`{rname}`]({rurl}) | {stack_str} | {desc} | ★ {stars} · ⑂ {forks} |")
    pinned_table = "\n".join(pinned_rows)

    bio_clean = (ctx["bio"] or "").replace("\n", " ").strip()
    loc_badge = f" &nbsp;·&nbsp; `{ctx['location']}`" if ctx["location"] else ""
    peak_dt = datetime.strptime(ctx["peak_day"]["date"], "%Y-%m-%d").strftime("%b %d, %Y")

    readme = f'''<p align="center">
  <img src="https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&left_text=PROFILE%20VIEWS&left_color=090A0F&right_color=0F766E" alt="Profile Views" />
</p>

<p align="center">
  <img src="./assets/hero-identity.svg" width="100%" alt="{ctx['name']} (@{ctx['login']}) — Live GitHub Profile Header" />
</p>

<div align="center">

### **{ctx['name']}**
`@{ctx['login']}`{loc_badge}

*{bio_clean}*

| Followers | Following | Owned Repos | Public Repos | Owned Stars | 52w Contributions | Active Days | Peak Day |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **{ctx['followers']}** | **{ctx['following']}** | **{ctx['owned_repo_count']}** | **{ctx['total_repos']}** | **{ctx['owned_stars']}** *(total {ctx['total_stars']})* | **{ctx['total_contributions']}** | **{ctx['active_days']}** | **{ctx['peak_day']['contributionCount']}** |

</div>

<p align="center"><sub>✦</sub></p>

## Technology Spectrum & Language Telemetry

<p align="center">
  <img src="./assets/tech-spectrum.svg" width="100%" alt="Technology Spectrum — Live Byte-Weighted Language Telemetry" />
</p>

| Language | Code Share | Indexed Bytes | Repository Footprint |
| :--- | :---: | :---: | :---: |
{lang_table}

<p align="center"><sub>✦</sub></p>

## A Universe of Work — Pinned Systems

<p align="center">
  <img src="./assets/project-constellation.svg" width="100%" alt="A Universe of Work — Live Pinned Repository Topology" />
</p>

| Repository | Stack | Architecture & Description | Metrics |
| :--- | :--- | :--- | :---: |
{pinned_table}

<p align="center"><sub>✦</sub></p>

## The City I Built This Year

<p align="center">
  <img src="./assets/contribution-city.svg" width="100%" alt="Contribution City — Live 3D Isometric Contribution Skyline for @{ctx['login']}" />
</p>

<p align="center">
  <sub>Every isometric tower represents one calendar day across the trailing {len(ctx['weeks'])} weeks (<code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}).</sub>
</p>

<p align="center"><sub>✦</sub></p>

## Momentum & Contribution Trail

<p align="center">
  <img src="./assets/energy-field.svg" width="100%" alt="Momentum & Contribution Trail — Live 52-Week Activity Matrix" />
</p>

<p align="center"><sub>✦</sub></p>

<p align="center">
  <sub>
    <a href="{ctx['url']}">GitHub</a> &nbsp;·&nbsp;
    <a href="https://www.linkedin.com/in/shivanshconnection/">LinkedIn</a> &nbsp;·&nbsp;
    <a href="mailto:shivanshconnection@gmail.com">Email</a> &nbsp;·&nbsp;
    <code>Auto-synced from live GitHub GraphQL</code>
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
