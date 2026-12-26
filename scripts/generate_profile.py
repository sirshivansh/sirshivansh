#!/usr/bin/env python3
"""
Live GitHub Profile Visual System Generator for @sirshivansh.

Fetches real-time user profile, avatar, repositories, byte-weighted language
distribution, pinned systems, and 52-week contribution calendar from the GitHub
REST + GraphQL APIs, then renders 5 Linear/Raycast/Vercel-inspired Cyber-Slate
telemetry SVGs (#090D16, #1E293B, #38BDF8, #818CF8, #34D399, #FBBF24) + README.md.
"""

import base64
import json
import math
import os
import re
import socket
import subprocess
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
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
              pushedAt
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
          startedAt
          endedAt
          restrictedContributionsCount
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
    cc = user_payload["contributionsCollection"]
    all_weeks = cal["weeks"]
    cal_total = cal["totalContributions"]

    # If GraphQL restrictedContributionsCount is 0 (private contributions hidden from public
    # collection) and the token can read the owner's private repos, merge private repo commits
    # & creations in the exact calendar window so Contribution City matches the user's full grid.
    if cc.get("restrictedContributionsCount", 0) == 0 and all_weeks:
        start_iso = cc.get("startedAt")
        end_iso = cc.get("endedAt")
        try:
            priv_query = """
            query($since: GitTimestamp!, $until: GitTimestamp!) {
              viewer {
                login
                repositories(first: 100, privacy: PRIVATE, ownerAffiliations: OWNER) {
                  nodes {
                    createdAt
                    defaultBranchRef {
                      target {
                        ... on Commit {
                          history(first: 100, since: $since, until: $until) {
                            nodes {
                              committedDate
                              author { user { login } }
                            }
                          }
                        }
                      }
                    }
                  }
                }
              }
            }
            """
            priv_resp = http_post_json(
                "https://api.github.com/graphql",
                {"query": priv_query, "variables": {"since": start_iso, "until": end_iso}},
            )
            viewer_data = (priv_resp.get("data") or {}).get("viewer") or {}
            if viewer_data.get("login", "").lower() == USERNAME.lower():
                first_cal_dt = datetime.strptime(all_weeks[0]["contributionDays"][0]["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                start_utc = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
                tz_delta = first_cal_dt - start_utc

                extra_by_date = {}
                for prepo in viewer_data.get("repositories", {}).get("nodes", []):
                    c_at = prepo.get("createdAt")
                    if c_at and start_iso <= c_at <= end_iso:
                        local_d = (datetime.fromisoformat(c_at.replace("Z", "+00:00")) + tz_delta).strftime("%Y-%m-%d")
                        extra_by_date[local_d] = extra_by_date.get(local_d, 0) + 1
                    hist = ((prepo.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("nodes", [])
                    for cm in hist:
                        u_login = ((cm.get("author") or {}).get("user") or {}).get("login")
                        if u_login is None or u_login.lower() == USERNAME.lower():
                            c_dt = cm.get("committedDate")
                            if c_dt:
                                local_d = (datetime.fromisoformat(c_dt.replace("Z", "+00:00")) + tz_delta).strftime("%Y-%m-%d")
                                extra_by_date[local_d] = extra_by_date.get(local_d, 0) + 1

                if extra_by_date:
                    added_total = 0
                    for w in all_weeks:
                        for day in w["contributionDays"]:
                            inc = extra_by_date.get(day["date"], 0)
                            if inc > 0:
                                day["contributionCount"] += inc
                                added_total += inc
                    cal_total += added_total
                    nonzero_counts = sorted(
                        d["contributionCount"]
                        for w in all_weeks
                        for d in w["contributionDays"]
                        if d["contributionCount"] > 0
                    )
                    max_nz = nonzero_counts[-1] if nonzero_counts else 1
                    for w in all_weeks:
                        for day in w["contributionDays"]:
                            c = day["contributionCount"]
                            if c <= 0:
                                day["contributionLevel"] = "NONE"
                            elif c >= max(4, max_nz * 0.55):
                                day["contributionLevel"] = "FOURTH_QUARTILE"
                            elif c >= max(3, max_nz * 0.25):
                                day["contributionLevel"] = "THIRD_QUARTILE"
                            elif c >= 2:
                                day["contributionLevel"] = "SECOND_QUARTILE"
                            else:
                                day["contributionLevel"] = "FIRST_QUARTILE"
        except Exception:
            pass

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

    ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    utc_now = datetime.now(timezone.utc)
    est_now = utc_now - timedelta(hours=5)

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
        "total_contributions": cal_total,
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
        "ist_time": ist_now.strftime("%I:%M %p IST (%d %b)"),
        "utc_time": utc_now.strftime("%H:%M UTC"),
        "est_time": est_now.strftime("%I:%M %p EST"),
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
    """Obsidian Editorial Bento shell (#07090F) with blueprint dot-matrix and top-border shimmer."""
    return f'''  <defs>
    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0B101B"/>
      <stop offset="55%" stop-color="#080B12"/>
      <stop offset="100%" stop-color="#06080E"/>
    </linearGradient>
    <pattern id="{grad_id}Dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="0.9" fill="#94A3B8" fill-opacity="0.11"/>
    </pattern>
    <linearGradient id="{grad_id}Rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.30"/>
      <stop offset="50%" stop-color="#1E293B" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#818CF8" stop-opacity="0.26"/>
    </linearGradient>
    <radialGradient id="{grad_id}GlowA" cx="{glow_cx}" cy="{glow_cy}" r="56%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.12"/>
      <stop offset="55%" stop-color="#818CF8" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#07090F" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{grad_id}GlowB" cx="88%" cy="86%" r="52%">
      <stop offset="0%" stop-color="#818CF8" stop-opacity="0.10"/>
      <stop offset="60%" stop-color="#38BDF8" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="#07090F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{grad_id}TopSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0"/>
      <stop offset="30%" stop-color="#38BDF8" stop-opacity="0.80"/>
      <stop offset="52%" stop-color="#F8FAFC" stop-opacity="0.90"/>
      <stop offset="74%" stop-color="#818CF8" stop-opacity="0.80"/>
      <stop offset="100%" stop-color="#818CF8" stop-opacity="0"/>
    </linearGradient>{extra_defs}
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}
    @keyframes borderShimmer {{
      0% {{ stroke-dashoffset: {w * 2}; opacity: 0.35; }}
      50% {{ opacity: 0.90; }}
      100% {{ stroke-dashoffset: 0; opacity: 0.35; }}
    }}
    @keyframes livePulse {{
      0%, 100% {{ opacity: 0.45; transform: scale(0.92); }}
      50% {{ opacity: 1; transform: scale(1.12); }}
    }}
    .top-shimmer {{
      stroke-dasharray: 220 {w};
      animation: borderShimmer 8s linear infinite;
    }}
    .live-dot {{
      transform-box: fill-box;
      transform-origin: center;
      animation: livePulse 2.8s ease-in-out infinite;
    }}{extra_css}
  </style>

  <!-- Obsidian Editorial Bento Frame & Dot-Matrix Backdrop (Clean Crisp Rim + Top Shimmer) -->
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="url(#{grad_id})" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}Dots)"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="none" stroke="url(#{grad_id}Rim)" stroke-width="1.1"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowA)"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowB)"/>
  <line x1="28" y1="1.25" x2="{w-28}" y2="1.25" stroke="url(#{grad_id}TopSheen)" stroke-width="1.8" stroke-linecap="round" class="top-shimmer"/>'''


def card_header(w, index_num, title, right_label, accent="#38BDF8", show_live=False):
    """High-contrast 17px section header with optional pulsing LIVE TELEMETRY indicator."""
    live_svg = ""
    right_x = w - 30
    if show_live:
        live_svg = (
            f'<circle cx="{w - 146}" cy="39" r="6.5" fill="#34D399" fill-opacity="0.22" class="live-dot"/>'
            f'<circle cx="{w - 146}" cy="39" r="3.4" fill="#34D399" class="live-dot"/>'
            f'<text x="{w - 30}" y="43.5" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="#34D399">LIVE TELEMETRY</text>'
        )
        right_x = w - 170
    return f'''  <!-- Flagship Header (17px Title + 12.5px Metadata) -->
  <rect x="28" y="25" width="38" height="26" rx="7" fill="#0F172A" stroke="{accent}" stroke-opacity="0.45" stroke-width="1"/>
  <text x="47" y="42.5" text-anchor="middle" class="mono" font-size="13" font-weight="700" fill="{accent}">{index_num}</text>
  <circle cx="80" cy="38" r="3.5" fill="{accent}"/>
  <text x="93" y="44" class="sans" font-size="17" font-weight="700" fill="#F8FAFC" letter-spacing="0.04em">{escape(title)}</text>
  {live_svg}
  <text x="{right_x}" y="43.5" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{escape(right_label)}</text>
  <line x1="28" y1="64" x2="{w-28}" y2="64" stroke="#1E293B" stroke-width="1"/>'''


# ---------------------------------------------------------------------------
# 1. hero-identity.svg (01 // ASYMMETRIC OBSIDIAN HERO BENTO)
# ---------------------------------------------------------------------------
def build_hero(ctx):
    w, h = 880, 364
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 42
    pills_svg = []
    for name, bcount in top4:
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#38BDF8"
        pw = max(94, int(len(label) * 7.6 + 52))
        pills_svg.append(
            f'<rect x="{pill_x}" y="280" width="{pw}" height="32" rx="16" fill="#0D1322" stroke="{color}" stroke-opacity="0.38" stroke-width="1"/>'
            f'<circle cx="{pill_x + 14}" cy="296" r="3.8" fill="{color}"/>'
            f'<text x="{pill_x + 24}" y="300.5" class="mono" font-size="12" font-weight="600" fill="#F8FAFC">{escape(label)} <tspan fill="{color}" font-weight="700">{pct:.0f}%</tspan></text>'
        )
        pill_x += pw + 8

    raw_bio = strip_non_ascii_emoji(ctx["bio"])
    if "|" in raw_bio:
        parts = [p.strip() for p in raw_bio.split("|") if p.strip()]
        bio_l1 = " · ".join(parts[:2])[:46]
        bio_l2 = " · ".join(parts[2:])[:46]
    else:
        bio_lines = wrap_lines(raw_bio, max_chars=44, max_lines=2)
        bio_l1 = bio_lines[0] if len(bio_lines) > 0 else "Computer Engineering · University of Mumbai"
        bio_l2 = bio_lines[1] if len(bio_lines) > 1 else ""
    loc_label = escape(ctx["location"] or "Mumbai, India")

    # Weekly 16-week sparkline on right bento card (x=706..836, y=78..154)
    recent_w = ctx["weeks"][-16:]
    w_totals = [sum(d["contributionCount"] for d in wk["contributionDays"]) for wk in recent_w]
    w_max = max(1, max(w_totals))
    sx0, sx1 = 706.0, 836.0
    sy_base, sy_top = 154.0, 80.0
    step_x = (sx1 - sx0) / max(1, len(w_totals) - 1)
    pts = []
    for wi, val in enumerate(w_totals):
        px = sx0 + wi * step_x
        py = sy_base - (val / w_max) * (sy_base - sy_top)
        pts.append((px, py))
    line_pts = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area_pts = f"{sx0:.1f},{sy_base:.1f} {line_pts} {sx1:.1f},{sy_base:.1f}"
    last_px, last_py = pts[-1]

    extra_defs = '''
    <clipPath id="avatarClip">
      <circle cx="94" cy="116" r="46"/>
    </clipPath>
    <radialGradient id="avatarHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.34"/>
      <stop offset="65%" stop-color="#818CF8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#07090F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sparkFill" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#38BDF8" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="heroNumGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F8FAFC"/>
      <stop offset="55%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#818CF8"/>
    </linearGradient>'''

    micro_tiles = [
        (546, 200, "PUBLIC REPOS", str(ctx["total_repos"]), f"{ctx['owned_repo_count']} owned", "#F8FAFC", "#38BDF8"),
        (707, 200, "EARNED STARS", str(ctx["owned_stars"]), f"{ctx['total_stars']} total", "#FBBF24", "#FBBF24"),
        (546, 274, "ACTIVE DAYS", str(ctx["active_days"]), f"peak {ctx['peak_day']['contributionCount']}/d", "#38BDF8", "#34D399"),
        (707, 274, "FOLLOWERS", str(ctx["followers"]), f"{ctx['best_streak']}d streak", "#818CF8", "#818CF8"),
    ]
    tiles_svg = []
    for tx, ty, lbl, val, sub, val_col, bar_col in micro_tiles:
        tiles_svg.append(
            f'<rect x="{tx}" y="{ty}" width="149" height="66" rx="12" fill="#0D1322" fill-opacity="0.88" stroke="#1E293B" stroke-width="1"/>'
            f'<rect x="{tx + 14}" y="{ty}" width="36" height="2.5" rx="1.25" fill="{bar_col}" fill-opacity="0.85"/>'
            f'<text x="{tx + 14}" y="{ty + 24}" class="mono" font-size="12" font-weight="600" fill="#94A3B8">{lbl}</text>'
            f'<text x="{tx + 14}" y="{ty + 52}" class="sans" font-size="23" font-weight="800" fill="{val_col}">{val}</text>'
            f'<text x="{tx + 135}" y="{ty + 51}" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">{escape(sub)}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
{card_shell(w, h, "heroBg", "18%", "22%", extra_defs)}

  <!-- Left Bento Identity Panel -->
  <rect x="24" y="24" width="508" height="316" rx="14" fill="#0D1322" fill-opacity="0.82" stroke="#1E293B" stroke-width="1"/>

  <!-- Top Status Row inside Left Bento -->
  <circle cx="48" cy="48" r="6" fill="#34D399" fill-opacity="0.24" class="live-dot"/>
  <circle cx="48" cy="48" r="3.4" fill="#34D399" class="live-dot"/>
  <text x="61" y="52.5" class="mono" font-size="12.5" font-weight="700" fill="#34D399">OPEN TO SDE · JAVA · FULL-STACK · AWS</text>

  <!-- Avatar Portrait & Calm Orbital Ring -->
  <circle cx="94" cy="126" r="62" fill="url(#avatarHalo)"/>
  <circle cx="94" cy="126" r="52" fill="none" stroke="#818CF8" stroke-opacity="0.28" stroke-width="1.1"/>
  {tracer_circle(94, 126, 52, "traceAvatarRing", "#38BDF8", "7.5s", "0s", 1.3, 0.16, True, 0.80)}
  <circle cx="94" cy="126" r="48" fill="#07090F" stroke="#38BDF8" stroke-opacity="0.75" stroke-width="1.6"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="48" y="80" width="92" height="92" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>

  <!-- Big Editorial Display Wordmark -->
  <text x="160" y="108" class="sans" font-size="35" font-weight="800" fill="#F8FAFC" letter-spacing="-0.02em">{escape(ctx['name'])}</text>
  <text x="160" y="133" class="mono" font-size="13" font-weight="600" fill="#38BDF8">@{escape(ctx['login'])} <tspan fill="#64748B">·</tspan> <tspan fill="#94A3B8">{loc_label}</tspan></text>
  <text x="160" y="160" class="sans" font-size="13" font-weight="500" fill="#CBD5E1">{escape(bio_l1)}</text>
  <text x="160" y="181" class="sans" font-size="13" font-weight="500" fill="#94A3B8">{escape(bio_l2)}</text>

  <!-- Subtle Horizontal Rule & Top 4 Languages -->
  <line x1="42" y1="204" x2="514" y2="204" stroke="#1E293B" stroke-width="1"/>
  <text x="42" y="229" class="mono" font-size="12" font-weight="600" fill="#94A3B8">PRIMARY LANGUAGES BY PUBLIC CODE</text>
  <text x="42" y="256" class="sans" font-size="14" font-weight="600" fill="#F8FAFC">University of Mumbai · Computer Engineering</text>
  {"".join(pills_svg)}

  <!-- Top-Right Bento Sparkline KPI Card -->
  <rect x="546" y="24" width="310" height="164" rx="14" fill="#0D1322" fill-opacity="0.88" stroke="#1E293B" stroke-width="1"/>
  <text x="566" y="52" class="mono" font-size="12.5" font-weight="700" fill="#38BDF8">52W OUTPUT</text>
  <text x="836" y="52" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">16W TREND</text>
  <text x="566" y="108" class="sans" font-size="44" font-weight="800" fill="url(#heroNumGrad)">{ctx['total_contributions']}</text>
  <text x="566" y="132" class="sans" font-size="13" font-weight="500" fill="#94A3B8">total contributions</text>
  <text x="566" y="164" class="mono" font-size="12" font-weight="600" fill="#34D399">ACTIVE STREAK: {ctx['cur_streak']}d</text>

  <!-- Subtle Sparkline Guide & Live 16-Week Area -->
  <line x1="706" y1="117" x2="836" y2="117" stroke="#1E293B" stroke-dasharray="3 3" stroke-width="1"/>
  <line x1="706" y1="154" x2="836" y2="154" stroke="#1E293B" stroke-width="1"/>
  <polygon points="{area_pts}" fill="url(#sparkFill)"/>
  <polyline points="{line_pts}" fill="none" stroke="#38BDF8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="{last_px:.1f}" cy="{last_py:.1f}" r="5" fill="#38BDF8" fill-opacity="0.28" class="live-dot"/>
  <circle cx="{last_px:.1f}" cy="{last_py:.1f}" r="2.8" fill="#F8FAFC"/>

  <!-- Bottom-Right 2x2 Asymmetric Micro-Tiles -->
  {"".join(tiles_svg)}
</svg>
'''
    write_svg("hero-identity.svg", svg)


# ---------------------------------------------------------------------------
# 2. about-bento.svg (02 // ENGINEERING DNA & TERMINAL SPEC — Zero Overflow)
# ---------------------------------------------------------------------------
def build_about_bento(ctx):
    w, h = 880, 256
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="About Shivansh Mishra engineering spec">
{card_shell(w, h, "aboutBg", "22%", "28%")}

  <!-- Left Editorial Bio Bento (x=24..432, w=408) -->
  <rect x="24" y="24" width="408" height="208" rx="14" fill="#0D1322" fill-opacity="0.86" stroke="#1E293B" stroke-width="1"/>
  <rect x="42" y="42" width="142" height="24" rx="6" fill="#0F172A" stroke="#38BDF8" stroke-opacity="0.40"/>
  <text x="52" y="58.5" class="mono" font-size="12" font-weight="700" fill="#38BDF8">02 · ABOUT &amp; DNA</text>
  <text x="42" y="96" class="sans" font-size="20" font-weight="800" fill="#F8FAFC">Engineering &amp; Cloud Focus</text>

  <circle cx="46" cy="130" r="3.5" fill="#38BDF8"/>
  <text x="58" y="134" class="sans" font-size="13.5" fill="#CBD5E1">Final-year <tspan font-weight="700" fill="#F8FAFC">CSE</tspan> · University of Mumbai.</text>

  <circle cx="46" cy="164" r="3.5" fill="#818CF8"/>
  <text x="58" y="168" class="sans" font-size="13.5" fill="#CBD5E1"><tspan font-weight="700" fill="#F8FAFC">Java, SQL, React</tspan> &amp; Node.js apps.</text>

  <circle cx="46" cy="198" r="3.5" fill="#34D399"/>
  <text x="58" y="202" class="sans" font-size="13.5" fill="#CBD5E1"><tspan font-weight="700" fill="#F8FAFC">Capgemini AWS</tspan> · Docker &amp; Hackathons.</text>

  <!-- Right Terminal Spec Bento (x=446..856, w=410) -->
  <rect x="446" y="24" width="410" height="208" rx="14" fill="#090D16" stroke="#1E293B" stroke-width="1"/>
  <path d="M460 24 H842 Q856 24 856 38 V58 H446 V38 Q446 24 460 24 Z" fill="#0F172A"/>
  <line x1="446" y1="58" x2="856" y2="58" stroke="#1E293B" stroke-width="1"/>
  <circle cx="466" cy="41" r="4.5" fill="#F87171" fill-opacity="0.75"/>
  <circle cx="482" cy="41" r="4.5" fill="#FBBF24" fill-opacity="0.75"/>
  <circle cx="498" cy="41" r="4.5" fill="#34D399" fill-opacity="0.75"/>
  <text x="838" y="45" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">~/sirshivansh/stack.yaml</text>

  <text x="464" y="86" class="mono" font-size="12" fill="#818CF8">roles:    <tspan fill="#F8FAFC">[SDE, Java, Full-Stack, AWS]</tspan></text>
  <text x="464" y="112" class="mono" font-size="12" fill="#818CF8">backend:  <tspan fill="#38BDF8">Java · Node · Express · Fastify</tspan></text>
  <text x="464" y="138" class="mono" font-size="12" fill="#818CF8">frontend: <tspan fill="#38BDF8">React · Next.js · TypeScript</tspan></text>
  <text x="464" y="164" class="mono" font-size="12" fill="#818CF8">data:     <tspan fill="#CBD5E1">Postgres · MySQL · Mongo · Redis</tspan></text>
  <text x="464" y="190" class="mono" font-size="12" fill="#818CF8">cloud:    <tspan fill="#FBBF24">AWS (IAM, EC2, S3, VPC, Lambda)</tspan></text>
  <text x="464" y="216" class="mono" font-size="12" fill="#818CF8">status:   <tspan fill="#34D399">shipping · open_to_internships</tspan></text>
</svg>
'''
    write_svg("about-bento.svg", svg)


# ---------------------------------------------------------------------------
# 3. tech-spectrum.svg (03 // COMPACT 2-COL ARCHITECTURE + PROPORTION RIBBON)
# ---------------------------------------------------------------------------
def build_tech_spectrum(ctx):
    w, h = 880, 356
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:10]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    # Full-width proportional stacked language ribbon (x=28..852, w=824, y=78, h=12)
    rx0, rw_full = 28.0, 824.0
    ribbon_segs = []
    cx_pos = rx0
    for idx, (name, bcount) in enumerate(top_8):
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#38BDF8"
        seg_w = max(8.0, (bcount / total_bytes) * rw_full)
        if idx == len(top_8) - 1 or cx_pos + seg_w > rx0 + rw_full:
            seg_w = max(4.0, (rx0 + rw_full) - cx_pos)
        rx_a = ' rx="6"' if idx == 0 else ""
        ribbon_segs.append(f'<rect x="{cx_pos:.1f}" y="78" width="{seg_w:.1f}" height="12"{rx_a} fill="{color}"/>')
        cx_pos += seg_w

    # 2x4 Grid (cols x=28 & x=448, w=404, h=48, pitch_y=56, start_y=106)
    tiles_svg = []
    col_xs = [28, 448]
    tile_w, tile_h = 404, 48
    for idx, (name, bcount) in enumerate(top_8):
        row, col = divmod(idx, 2)
        tx = col_xs[col]
        ty = 106 + row * 56
        pct = (bcount / total_bytes) * 100.0
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#38BDF8"
        badge = LANG_BADGES.get(name, escape(name[:2].upper()))
        kb_or_mb = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.0f} KB"
        rcnt = ctx["lang_repo_counts"].get(name, 0)
        rcnt_lbl = f"{rcnt}r · {kb_or_mb}"
        bar_w = max(14.0, (pct / 100.0) * (tile_w - 28))

        tiles_svg.append(f'''  <g>
    <rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="10" fill="#0D1322" fill-opacity="0.88" stroke="#1E293B" stroke-width="1"/>
    <rect x="{tx+14}" y="{ty+10}" width="34" height="22" rx="6" fill="#07090F" stroke="{color}" stroke-opacity="0.45"/>
    <text x="{tx+31}" y="{ty+25}" text-anchor="middle" class="mono" font-size="12" font-weight="700" fill="{color}">{badge}</text>
    <text x="{tx+58}" y="{ty+25.5}" class="sans" font-size="14.5" font-weight="700" fill="#F8FAFC">{escape(truncate_text(name, 17))}</text>
    <text x="{tx+316}" y="{ty+25}" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#94A3B8">{rcnt_lbl}</text>
    <text x="{tx+tile_w-14}" y="{ty+26}" text-anchor="end" class="sans" font-size="15" font-weight="800" fill="{color}">{pct:.1f}%</text>
    <rect x="{tx+14}" y="{ty+38}" width="{tile_w-28}" height="3" rx="1.5" fill="#1E293B"/>
    <rect x="{tx+14}" y="{ty+38}" width="{bar_w:.1f}" height="3" rx="1.5" fill="{color}"/>
  </g>''')

    total_mb = total_bytes / (1024 * 1024)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
{card_shell(w, h, "specBg", "84%", "18%")}
{card_header(w, "03", "TECHNOLOGY SPECTRUM", f"{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB", "#38BDF8", show_live=True)}

  <!-- Proportional Stacked Language Bar -->
  <rect x="28" y="78" width="824" height="12" rx="6" fill="#1E293B"/>
  {"".join(ribbon_segs)}

  <!-- 2x4 Byte Telemetry Matrix -->
{chr(10).join(tiles_svg)}

  <text x="28" y="338" class="mono" font-size="12" font-weight="600" fill="#64748B">BYTE-WEIGHTED SOURCE INDEX (PUBLIC REPOS)</text>
  <text x="852" y="338" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#94A3B8">TAIL: {tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg)


# ---------------------------------------------------------------------------
# 4. project-atlas.svg (04 // COMPACT ENGINEERING ATLAS HEADER RIBBON)
# ---------------------------------------------------------------------------
PROJECT_CARD_META = {
    "brain-byte": {
        "tag": "SOC AI · SECURITY",
        "accent": "#F87171",
        "desc": "AI SOC analyst co-pilot correlating firewall, server & cloud logs via React & spaCy NLP.",
        "motif": "soc",
    },
    "crowdsense-ai": {
        "tag": "CROWD TELEMETRY",
        "accent": "#34D399",
        "desc": "Real-time crowd intelligence with live density heatmaps, AI alerts & smart routing.",
        "motif": "heatmap",
    },
    "vote-route": {
        "tag": "CIVIC · ROUTING",
        "accent": "#38BDF8",
        "desc": "AI civic election dashboard turning ECI booth data into personalized voter roadmaps.",
        "motif": "route",
    },
    "ExamAce": {
        "tag": "EDTECH · OCR + AI",
        "accent": "#818CF8",
        "desc": "Full-stack AI exam prep monorepo with Tesseract OCR, PDF parsing & study planning.",
        "motif": "ocr",
    },
    "pomodoro-focus": {
        "tag": "FOCUS · FULL STACK",
        "accent": "#A78BFA",
        "desc": "Cloud-synced Pomodoro suite built with React, TypeScript, Express & Neon PostgreSQL.",
        "motif": "focus",
    },
    "moocfiJava": {
        "tag": "JAVA OOP · DSA",
        "accent": "#FBBF24",
        "desc": "Complete University of Helsinki MOOC.fi Java Programming I & II OOP problem solutions.",
        "motif": "java",
    },
}


def build_project_atlas(ctx):
    w, h = 880, 134
    nodes_svg = []
    # 6 pinned nodes spaced evenly across an architectural bus line (y=84)
    node_xs = [182, 304, 426, 548, 670, 792]
    for repo, nx in zip(ctx["pinned"][:6], node_xs):
        rname = repo["name"]
        meta = PROJECT_CARD_META.get(rname, {})
        lcolor = meta.get("accent") or LANG_COLORS.get((repo.get("primaryLanguage") or {}).get("name"), "#38BDF8")
        nodes_svg.append(
            f'<circle cx="{nx}" cy="84" r="7" fill="#07090F" stroke="{lcolor}" stroke-width="2"/>'
            f'<circle cx="{nx}" cy="84" r="2.8" fill="#F8FAFC"/>'
            f'<text x="{nx}" y="110" text-anchor="middle" class="mono" font-size="12" font-weight="600" fill="#CBD5E1">{escape(truncate_text(rname, 15))}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Pinned project atlas summary ribbon">
{card_shell(w, h, "atlasBg", "50%", "50%")}
{card_header(w, "04", "PINNED SYSTEMS ATLAS", f"{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} PUBLIC REPOS", "#818CF8")}

  <!-- Horizontal Architecture Bus -->
  <line x1="78" y1="84" x2="800" y2="84" stroke="#1E293B" stroke-width="2"/>
  <rect x="28" y="69" width="96" height="30" rx="8" fill="#0F172A" stroke="#38BDF8" stroke-opacity="0.55"/>
  <circle cx="42" cy="84" r="3.4" fill="#34D399" class="live-dot"/>
  <text x="52" y="88.5" class="mono" font-size="12" font-weight="700" fill="#F8FAFC">PINNED</text>
  {"".join(nodes_svg)}
</svg>
'''
    write_svg("project-atlas.svg", svg)


# ---------------------------------------------------------------------------
# 4b. card-*.svg (6 CLICKABLE 49% SPOTLIGHT CARDS WITH DOMAIN MICRO-DIAGRAMS)
# ---------------------------------------------------------------------------
def _domain_motif_svg(motif, x, y, color):
    if motif == "soc":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
            f'<polyline points="{x+7},{y+26} {x+17},{y+18} {x+27},{y+22} {x+39},{y+10} {x+51},{y+14}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{x+39}" cy="{y+10}" r="2.6" fill="#F8FAFC"/>'
        )
    if motif == "heatmap":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
            f'<circle cx="{x+20}" cy="{y+19}" r="11" fill="{color}" fill-opacity="0.22"/>'
            f'<circle cx="{x+20}" cy="{y+19}" r="5" fill="{color}"/>'
            f'<circle cx="{x+41}" cy="{y+15}" r="7" fill="{color}" fill-opacity="0.35"/>'
            f'<circle cx="{x+41}" cy="{y+15}" r="3" fill="#F8FAFC"/>'
        )
    if motif == "route":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
            f'<path d="M{x+11} {y+26} Q{x+29} {y+8} {x+47} {y+14}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="3 3"/>'
            f'<circle cx="{x+11}" cy="{y+26}" r="3.5" fill="#F8FAFC"/>'
            f'<circle cx="{x+47}" cy="{y+14}" r="3.5" fill="{color}"/>'
        )
    if motif == "ocr":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
            f'<line x1="{x+10}" y1="{y+11}" x2="{x+42}" y2="{y+11}" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<line x1="{x+10}" y1="{y+18}" x2="{x+48}" y2="{y+18}" stroke="#94A3B8" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="{x+10}" y1="{y+25}" x2="{x+34}" y2="{y+25}" stroke="{color}" stroke-opacity="0.65" stroke-width="2" stroke-linecap="round"/>'
        )
    if motif == "focus":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
            f'<circle cx="{x+29}" cy="{y+18}" r="11" fill="none" stroke="#1E293B" stroke-width="3"/>'
            f'<path d="M{x+29} {y+7} A11 11 0 1 1 {x+19} {y+23}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
        )
    return (
        f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="#07090F" stroke="#1E293B"/>'
        f'<rect x="{x+22}" y="{y+7}" width="14" height="7" rx="2" fill="{color}"/>'
        f'<line x1="{x+29}" y1="{y+14}" x2="{x+29}" y2="{y+21}" stroke="#64748B" stroke-width="1.4"/>'
        f'<line x1="{x+15}" y1="{y+21}" x2="{x+43}" y2="{y+21}" stroke="#64748B" stroke-width="1.4"/>'
        f'<rect x="{x+9}" y="{y+22}" width="12" height="7" rx="2" fill="{color}" fill-opacity="0.75"/>'
        f'<rect x="{x+37}" y="{y+22}" width="12" height="7" rx="2" fill="{color}" fill-opacity="0.75"/>'
    )


def build_project_cards(ctx):
    w, h = 432, 214
    preferred = ["brain-byte", "crowdsense-ai", "vote-route", "ExamAce", "pomodoro-focus", "moocfiJava"]
    by_name = {r["name"]: r for r in ctx["pinned"] + ctx["owned_repos"]}
    selected = [by_name[n] for n in preferred if n in by_name]
    if len(selected) < 6:
        seen = {r["name"] for r in selected}
        for r in ctx["pinned"]:
            if r["name"] not in seen:
                selected.append(r)
                seen.add(r["name"])
            if len(selected) == 6:
                break

    card_files = []
    for idx, repo in enumerate(selected[:6]):
        rname = repo["name"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        meta = PROJECT_CARD_META.get(rname, {})
        accent = meta.get("accent") or LANG_COLORS.get(lang_name) or plang.get("color") or "#38BDF8"
        tag_lbl = meta.get("tag") or f"{lang_name.upper()} · SYSTEM"
        motif = meta.get("motif") or "java"
        brief = meta.get("desc") or (repo.get("description") or f"{lang_name} repository")
        lines = wrap_lines(brief, max_chars=45, max_lines=2)
        d1 = lines[0]
        d2 = lines[1] if len(lines) > 1 else ""

        edges = (repo.get("languages") or {}).get("edges", [])
        tot_b = sum(e["size"] for e in edges) or 1
        bar_w = 388.0
        bx = 22.0
        bar_segs = []
        legend_items = []
        for ei, edge in enumerate(edges[:3]):
            lname = edge["node"]["name"]
            lcol = LANG_COLORS.get(lname) or edge["node"].get("color") or "#38BDF8"
            seg_w = max(8.0, (edge["size"] / tot_b) * bar_w)
            if ei == len(edges[:3]) - 1 or bx + seg_w > 22.0 + bar_w:
                seg_w = max(4.0, (22.0 + bar_w) - bx)
            rx_attr = ' rx="2"' if ei == 0 else ""
            bar_segs.append(f'<rect x="{bx:.1f}" y="158" width="{seg_w:.1f}" height="4"{rx_attr} fill="{lcol}"/>')
            bx += seg_w
            pct = (edge["size"] / tot_b) * 100.0
            short_l = "JS" if lname == "JavaScript" else ("TS" if lname == "TypeScript" else truncate_text(lname, 9))
            legend_items.append((short_l, pct, lcol))
        if not bar_segs:
            bar_segs.append(f'<rect x="22" y="158" width="{bar_w}" height="4" rx="2" fill="{accent}"/>')
            legend_items.append((truncate_text(lang_name, 10), 100.0, accent))

        leg_svg = []
        lx = 22
        for short_l, pct, lcol in legend_items:
            leg_svg.append(
                f'<circle cx="{lx + 4}" cy="183" r="3.5" fill="{lcol}"/>'
                f'<text x="{lx + 12}" y="187" class="mono" font-size="12" font-weight="600" fill="#CBD5E1">{escape(short_l)} <tspan fill="#94A3B8">{pct:.0f}%</tspan></text>'
            )
            lx += max(72, len(short_l) * 8 + 52)

        pushed_at = repo.get("pushedAt") or ""
        upd_lbl = ""
        if pushed_at:
            try:
                upd_lbl = datetime.strptime(pushed_at[:10], "%Y-%m-%d").strftime("%b %Y").upper()
            except Exception:
                upd_lbl = ""

        d2_svg = f'<text x="22" y="135" class="sans" font-size="13.5" fill="#94A3B8">{escape(d2)}</text>' if d2 else ""
        star_col = "#FBBF24" if stars > 0 else "#94A3B8"
        motif_svg = _domain_motif_svg(motif, 352, 54, accent)

        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(rname)} spotlight card">
  <defs>
    <linearGradient id="cbg{idx}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0D1322"/>
      <stop offset="100%" stop-color="#07090F"/>
    </linearGradient>
    <radialGradient id="cglow{idx}" cx="15%" cy="12%" r="60%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#07090F" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}
  </style>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="url(#cbg{idx})" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="13" fill="url(#cglow{idx})"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="none" stroke="{accent}" stroke-opacity="0.26" stroke-width="1"/>
  <rect x="22" y="1" width="68" height="3" rx="1.5" fill="{accent}"/>

  <!-- Category Pill & Metrics -->
  <rect x="22" y="20" width="{max(118, len(tag_lbl)*8 + 20)}" height="24" rx="6" fill="#0F172A" stroke="{accent}" stroke-opacity="0.40"/>
  <text x="32" y="36.5" class="mono" font-size="12" font-weight="700" fill="{accent}">{escape(tag_lbl)}</text>
  <text x="410" y="36.5" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="{star_col}">★ {stars}  <tspan fill="#94A3B8">⑂ {forks}  <tspan fill="{accent}">↗</tspan></tspan></text>

  <!-- Repo Title + Domain Micro-Diagram -->
  <text x="22" y="80" class="sans" font-size="22" font-weight="800" fill="#F8FAFC">{escape(rname)}</text>
  {motif_svg}

  <!-- Complete Brief Description -->
  <text x="22" y="114" class="sans" font-size="13.5" fill="#CBD5E1">{escape(d1)}</text>
  {d2_svg}

  <!-- Language Proportion Bar & Footer -->
  <rect x="22" y="158" width="{bar_w}" height="4" rx="2" fill="#1E293B"/>
  {"".join(bar_segs)}
  {"".join(leg_svg)}
  <text x="410" y="187" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">{escape(upd_lbl)}</text>
</svg>
'''
        fname = f"card-{idx}.svg"
        write_svg(fname, svg)
        card_files.append((fname, repo["url"], rname, brief))
    return card_files


# ---------------------------------------------------------------------------
# 5. cloud-credentials.svg (05 // CLOUD & CREDENTIALS BENTO)
# ---------------------------------------------------------------------------
def build_cloud_credentials(ctx):
    w, h = 880, 456
    programs = [
        ("#FBBF24", "CAPGEMINI · IN PROGRESS", "AWS Cloud Computing", "IAM, EC2, S3, VPC, Lambda &amp; RDS"),
        ("#38BDF8", "ANUDIP FOUNDATION", "DeepTech Java Training", "Java, OOP, DSA, SQL, JDBC &amp; JUnit"),
        ("#34D399", "UNIV. OF HELSINKI", "Java Programming I &amp; II", "MOOC.fi OOP &amp; problem solving"),
        ("#818CF8", "HACKATHONS · SPRINTS", "End-to-End Shipped Apps", "CrowdSense, VoteRoute, BrainByte"),
    ]
    left_cards = []
    for i, (col, tag, title, desc) in enumerate(programs):
        py = 82 + i * 88
        left_cards.append(
            f'<rect x="28" y="{py}" width="340" height="78" rx="11" fill="#0D1322" fill-opacity="0.90" stroke="#1E293B"/>'
            f'<rect x="28" y="{py+14}" width="3.5" height="50" rx="1.75" fill="{col}"/>'
            f'<text x="44" y="{py+24}" class="mono" font-size="12" font-weight="700" fill="{col}">{tag}</text>'
            f'<text x="44" y="{py+46}" class="sans" font-size="15.5" font-weight="800" fill="#F8FAFC">{title}</text>'
            f'<text x="44" y="{py+65}" class="sans" font-size="12.5" fill="#94A3B8">{desc}</text>'
        )

    aws_rows = [
        ("#FBBF24", "IAM", "Identity &amp; Security", "Roles, least-privilege policies, MFA", "firestore.rules, JWT auth, Helmet"),
        ("#38BDF8", "EC2 · LAMBDA", "Compute &amp; Serverless", "EC2 lifecycle, AMIs, event Lambda", "Multi-stage Docker, Cloud Functions"),
        ("#818CF8", "S3 · CF · RDS", "Storage, CDN &amp; Data", "S3 policies, CloudFront OAC, RDS", "Neon Postgres, Redis 7, MySQL JDBC"),
        ("#34D399", "VPC · CW", "Networking &amp; Ops", "Subnets, IGW/NAT, CloudWatch logs", "Compose networks, Pino, GH Actions"),
    ]
    right_cards = []
    for i, (col, badge, domain, train, built) in enumerate(aws_rows):
        py = 82 + i * 88
        right_cards.append(
            f'<rect x="382" y="{py}" width="470" height="78" rx="11" fill="#0D1322" fill-opacity="0.90" stroke="#1E293B"/>'
            f'<rect x="396" y="{py+10}" width="102" height="22" rx="6" fill="#07090F" stroke="{col}" stroke-opacity="0.42"/>'
            f'<text x="447" y="{py+25}" text-anchor="middle" class="mono" font-size="12" font-weight="700" fill="{col}">{badge}</text>'
            f'<text x="510" y="{py+25}" class="sans" font-size="15" font-weight="700" fill="#F8FAFC">{domain}</text>'
            f'<text x="396" y="{py+48}" class="mono" font-size="12" fill="#94A3B8"><tspan fill="#64748B">TRAIN:</tspan> {train}</text>'
            f'<text x="396" y="{py+67}" class="mono" font-size="12" fill="#CBD5E1"><tspan fill="#34D399">BUILT:</tspan> {built}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Cloud and Credentials summary for {escape(ctx['login'])}">
{card_shell(w, h, "cloudBg", "76%", "28%")}
{card_header(w, "05", "CLOUD & CREDENTIALS", "CAPGEMINI AWS · ANUDIP · MOOC.FI", "#FBBF24")}

  <!-- Left: Verified Programs & Training -->
{chr(10).join(left_cards)}

  <!-- Right: Capgemini AWS Training vs Hands-On Engineering -->
{chr(10).join(right_cards)}
</svg>
'''
    write_svg("cloud-credentials.svg", svg)


# ---------------------------------------------------------------------------
# 6. contribution-city.svg (06 // UNIFIED 3D SKYLINE + 52-WEEK MATRIX)
# ---------------------------------------------------------------------------
def build_contribution_city(ctx):
    w, h = 880, 534
    origin_x, origin_y = 378.0, 126.0
    tw, th = 8.0, 4.0

    cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cells.append((c_idx, r_idx, day["contributionCount"]))
    cells.sort(key=lambda item: (item[0] + item[1], item[0]))

    peak_count = max(1, ctx["peak_day"]["contributionCount"])
    max_tower_px = 68.0
    scale_denom = (peak_count ** 0.72) or 1.0

    iso_polys = []
    peak_idx = 0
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
                f'<polygon points="{pts}" fill="#0D1322" fill-opacity="0.90" stroke="#1E293B" stroke-width="0.65"/>'
            )
        else:
            bh = 7.0 + ((cnt ** 0.72) / scale_denom) * max_tower_px
            ratio = cnt / peak_count
            is_peak = ratio >= 0.45
            if is_peak:
                c_top, c_left, c_right = "#E0F2FE", "#38BDF8", "#0284C7"
            elif ratio >= 0.18:
                c_top, c_left, c_right = "#C7D2FE", "#818CF8", "#4F46E5"
            else:
                c_top, c_left, c_right = "#A7F3D0", "#34D399", "#059669"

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
            if is_peak:
                delay_s = f"{(peak_idx % 8) * 0.45:.2f}s"
                peak_idx += 1
                iso_polys.append(
                    f'<g class="tower-peak" style="animation-delay:{delay_s}">'
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="#07090F" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="#07090F" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="#F8FAFC" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'</g>'
                )
            else:
                iso_polys.append(
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="#07090F" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="#07090F" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="#F8FAFC" stroke-opacity="0.30" stroke-width="0.45"/>'
                )

    # Embedded 52-week Heatmap Strip below skyline (start_x=86, start_y=396, pitch=14.4)
    hm_x, hm_y = 86, 392
    hm_cell, hm_gap = 11.4, 3.0
    hm_pitch = hm_cell + hm_gap
    level_colors = {
        "NONE": "#090D16",
        "FIRST_QUARTILE": "#1E3A5F",
        "SECOND_QUARTILE": "#4F46E5",
        "THIRD_QUARTILE": "#818CF8",
        "FOURTH_QUARTILE": "#38BDF8",
    }
    month_labels = []
    last_month = None
    for c_idx, week in enumerate(ctx["weeks"]):
        dt = datetime.strptime(week["contributionDays"][0]["date"], "%Y-%m-%d")
        m_abbr = dt.strftime("%b")
        if m_abbr != last_month and (c_idx == 0 or c_idx < 50):
            if c_idx == 0 and dt.day > 20:
                last_month = m_abbr
                continue
            mx = hm_x + c_idx * hm_pitch
            month_labels.append(f'<text x="{mx:.1f}" y="381" class="mono" font-size="12" font-weight="600" fill="#94A3B8">{m_abbr}</text>')
            last_month = m_abbr

    hm_cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx_p = hm_x + c_idx * hm_pitch
            cy_p = hm_y + r_idx * hm_pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, "#090D16")
            stroke_attr = ' stroke="#1E293B" stroke-width="0.7"' if lv == "NONE" else ""
            hm_cells.append(f'<rect x="{cx_p:.1f}" y="{cy_p:.1f}" width="{hm_cell}" height="{hm_cell}" rx="2.5" fill="{fill}"{stroke_attr}/>')

    density = (ctx["active_days"] / max(1, ctx["total_days"])) * 100.0
    extra_defs = '''
    <radialGradient id="cityHorizon" cx="68%" cy="38%" r="45%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.14"/>
      <stop offset="55%" stop-color="#818CF8" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#07090F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bigNumGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F8FAFC"/>
      <stop offset="55%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#818CF8"/>
    </linearGradient>'''

    extra_css = '''
    @keyframes towerGlow {
      0%, 100% { opacity: 0.78; }
      50% { opacity: 1; }
    }
    .tower-peak {
      animation: towerGlow 4.8s ease-in-out infinite;
    }'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Unified 3D Contribution City and 52-week heatmap for {escape(ctx['login'])}">
{card_shell(w, h, "cityBg", "66%", "38%", extra_defs, extra_css)}
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#cityHorizon)"/>
{card_header(w, "06", "CONTRIBUTION CITY & 52W MATRIX", f"{escape(ctx['date_range_label'])} · LIVE TELEMETRY", "#38BDF8")}

  <!-- Left Telemetry Panel -->
  <rect x="28" y="80" width="258" height="256" rx="12" fill="#0D1322" fill-opacity="0.88" stroke="#1E293B" stroke-width="1"/>
  <text x="46" y="108" class="mono" font-size="12" font-weight="700" fill="#38BDF8">ANNUAL OUTPUT</text>
  <text x="46" y="156" class="sans" font-size="46" font-weight="800" fill="url(#bigNumGrad)">{ctx['total_contributions']}</text>
  <text x="46" y="178" class="sans" font-size="13" font-weight="500" fill="#94A3B8">contributions in 52 weeks</text>

  <line x1="46" y1="194" x2="268" y2="194" stroke="#1E293B" stroke-width="1"/>

  <text x="46" y="218" class="mono" font-size="12" font-weight="600" fill="#94A3B8">ACTIVE DAYS</text>
  <text x="268" y="218" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="#F8FAFC">{ctx['active_days']} ({density:.1f}%)</text>

  <text x="46" y="244" class="mono" font-size="12" font-weight="600" fill="#94A3B8">BUSIEST DAY</text>
  <text x="268" y="244" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="#FBBF24">{ctx['peak_day']['contributionCount']} / day</text>

  <text x="46" y="270" class="mono" font-size="12" font-weight="600" fill="#94A3B8">PEAK DATE</text>
  <text x="268" y="270" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#F8FAFC">{ctx['peak_day']['date']}</text>

  <text x="46" y="296" class="mono" font-size="12" font-weight="600" fill="#94A3B8">STREAKS</text>
  <text x="268" y="296" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#34D399">{ctx['cur_streak']}d cur · {ctx['best_streak']}d max</text>

  <text x="46" y="322" class="mono" font-size="12" font-weight="700" fill="#34D399">@{escape(ctx['login'])}</text>
  <text x="268" y="322" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">{len(ctx['weeks'])}w × 7d</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>

  <!-- Bottom Unified 52-Week Heatmap Panel -->
  <rect x="28" y="352" width="824" height="156" rx="12" fill="#0D1322" fill-opacity="0.88" stroke="#1E293B" stroke-width="1"/>
  {"".join(month_labels)}
  <text x="44" y="{hm_y + 1*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="#94A3B8">Mon</text>
  <text x="44" y="{hm_y + 3*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="#94A3B8">Wed</text>
  <text x="44" y="{hm_y + 5*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="#94A3B8">Fri</text>
  <g>
    {"".join(hm_cells)}
  </g>
  <text x="44" y="499" class="mono" font-size="12" font-weight="600" fill="#64748B">52-WEEK CONTRIBUTION DENSITY</text>
  <text x="720" y="499" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#94A3B8">LESS</text>
  <rect x="728" y="489" width="11" height="11" rx="2.5" fill="#090D16" stroke="#1E293B"/>
  <rect x="743" y="489" width="11" height="11" rx="2.5" fill="#1E3A5F"/>
  <rect x="758" y="489" width="11" height="11" rx="2.5" fill="#4F46E5"/>
  <rect x="773" y="489" width="11" height="11" rx="2.5" fill="#818CF8"/>
  <rect x="788" y="489" width="11" height="11" rx="2.5" fill="#38BDF8"/>
  <text x="807" y="499" class="mono" font-size="12" font-weight="600" fill="#94A3B8">MORE</text>
</svg>
'''
    write_svg("contribution-city.svg", svg)


# ---------------------------------------------------------------------------
# 6. README.md (OBSIDIAN EDITORIAL BENTO — ZERO DUPLICATION)
# ---------------------------------------------------------------------------
def build_readme(ctx, card_files):
    peak_dt = datetime.strptime(ctx["peak_day"]["date"], "%Y-%m-%d").strftime("%b %d, %Y")
    ist_enc = urllib.parse.quote(ctx["ist_time"], safe="")
    utc_enc = urllib.parse.quote(f"{ctx['utc_time']} · {ctx['est_time']}", safe="")

    up_close_rows = []
    for i in range(0, len(card_files), 2):
        pair = card_files[i : i + 2]
        links = " ".join(
            f'<a href="{url}"><img src="./assets/{fname}" width="49%" alt="{escape(name)}: {escape(desc)}" /></a>'
            for fname, url, name, desc in pair
        )
        up_close_rows.append(links)
    up_close_html = "\n  <br />\n  ".join(up_close_rows)

    readme = f'''<p align="center">
  <img src="https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&amp;left_text=PROFILE%20VIEWS&amp;left_color=0F172A&amp;right_color=0284C7&amp;logo=github&amp;height=36&amp;radius=4" alt="Profile Views" />
  &nbsp;&nbsp;
  <img src="https://img.shields.io/badge/INDIA%20(IST)-{ist_enc}-38BDF8?style=for-the-badge&amp;labelColor=0F172A&amp;color=0284C7" alt="Indian Standard Time" />
  &nbsp;&nbsp;
  <img src="https://img.shields.io/badge/INTL%20TIME-{utc_enc}-818CF8?style=for-the-badge&amp;labelColor=0F172A&amp;color=4F46E5" alt="International Time" />
</p>

<p align="center">
  <a href="#identity"><code>Identity</code></a> &nbsp;·&nbsp;
  <a href="#about"><code>About</code></a> &nbsp;·&nbsp;
  <a href="#stack"><code>Stack</code></a> &nbsp;·&nbsp;
  <a href="#projects"><code>Projects</code></a> &nbsp;·&nbsp;
  <a href="#cloud"><code>Cloud &amp; Credentials</code></a> &nbsp;·&nbsp;
  <a href="#activity"><code>Activity</code></a>
</p>

<a id="identity"></a>
<p align="center">
  <img src="./assets/hero-identity.svg" width="100%" alt="{ctx['name']} (@{ctx['login']}) — Live GitHub Profile Identity" />
</p>

<br />

<a id="about"></a>
<p align="center">
  <img src="./assets/about-bento.svg" width="100%" alt="About Shivansh Mishra — Engineering DNA &amp; Stack Spec" />
</p>

<br />

<a id="stack"></a>
<h2>Tech Stack</h2>

<p align="center">
  <img src="./assets/tech-spectrum.svg" width="100%" alt="Technology Spectrum — Live Byte-Weighted Language Telemetry" />
</p>

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg" width="36" height="36" alt="Java" title="Java" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/typescript/typescript-original.svg" width="36" height="36" alt="TypeScript" title="TypeScript" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg" width="36" height="36" alt="JavaScript" title="JavaScript" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg" width="36" height="36" alt="Python" title="Python" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/kotlin/kotlin-original.svg" width="36" height="36" alt="Kotlin" title="Kotlin" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg" width="36" height="36" alt="React" title="React" /> &nbsp;
  <img src="https://skillicons.dev/icons?i=nextjs&amp;theme=dark" width="36" height="36" alt="Next.js" title="Next.js" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/tailwindcss/tailwindcss-original.svg" width="36" height="36" alt="Tailwind CSS" title="Tailwind CSS" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/nodejs/nodejs-original.svg" width="36" height="36" alt="Node.js" title="Node.js" /> &nbsp;
  <img src="https://cdn.simpleicons.org/express/F8FAFC" width="34" height="34" alt="Express" title="Express" /> &nbsp;
  <img src="https://cdn.simpleicons.org/fastify/F8FAFC" width="34" height="34" alt="Fastify" title="Fastify" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/postgresql/postgresql-original.svg" width="36" height="36" alt="PostgreSQL" title="PostgreSQL" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg" width="36" height="36" alt="MySQL" title="MySQL" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mongodb/mongodb-original.svg" width="36" height="36" alt="MongoDB" title="MongoDB" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/redis/redis-original.svg" width="36" height="36" alt="Redis" title="Redis" /> &nbsp;
  <img src="https://skillicons.dev/icons?i=aws&amp;theme=dark" width="36" height="36" alt="AWS Cloud" title="AWS Cloud" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/docker/docker-original.svg" width="36" height="36" alt="Docker" title="Docker" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/linux/linux-original.svg" width="36" height="36" alt="Linux" title="Linux" />
</p>

<br />

<a id="projects"></a>
<h2>Featured Projects</h2>

<p align="center">
  <img src="./assets/project-atlas.svg" width="100%" alt="Pinned Systems Atlas Summary" />
</p>

<p align="center">
  {up_close_html}
</p>

<details>
<summary><strong>Additional Systems &amp; Coursework (5 Verified Repositories)</strong></summary>
<br />

- <a href="https://github.com/sirshivansh/payrecover-ai"><strong>payrecover-ai</strong></a> — AI-assisted failed-payment recovery monorepo (<code>Fastify</code> · <code>React</code> · <code>PostgreSQL 16</code> · <code>Redis 7</code> · <code>Kysely</code> · <code>Docker</code>).
- <a href="https://github.com/sirshivansh/smart_library_system"><strong>smart_library_system</strong></a> — Java 11 MVC/DAO library management system backed by <code>MySQL</code>, <code>JDBC</code>, and <code>JUnit 4</code>.
- <a href="https://github.com/sirshivansh/TwogetherApp"><strong>TwogetherApp</strong></a> — Offline-first native Android app built with <code>Kotlin</code>, <code>Jetpack Compose Material 3</code>, and <code>Cloud Firestore</code>.
- <a href="https://github.com/sirshivansh/AuraHealth-AI"><strong>AuraHealth-AI</strong></a> — Healthcare triage &amp; medical entity NLP prototype (<code>Python</code> · <code>Flask</code> · <code>spaCy</code>).
- <a href="https://github.com/sirshivansh/AnudipAssignmentsAndProject"><strong>AnudipAssignmentsAndProject</strong></a> — Core Java, OOP, DSA, and SQL/JDBC engineering coursework.

</details>

<br />

<a id="cloud"></a>
<p align="center">
  <img src="./assets/cloud-credentials.svg" width="100%" alt="Cloud &amp; Credentials — Capgemini AWS, Anudip DeepTech Java, MOOC.fi" />
</p>

<p align="center">
  <sub>Coursework &amp; Hackathons: <a href="https://github.com/sirshivansh/AnudipAssignmentsAndProject"><code>AnudipAssignmentsAndProject</code></a> · <a href="https://github.com/sirshivansh/smart_library_system"><code>smart_library_system</code></a> · <a href="https://github.com/sirshivansh/moocfiJava"><code>moocfiJava</code></a> · <a href="https://github.com/sirshivansh/footprint-lens"><code>footprint-lens</code></a> · <a href="https://github.com/sirshivansh/AuraHealth-AI"><code>AuraHealth-AI</code></a></sub>
</p>

<br />

<a id="activity"></a>
<h2>Activity &amp; Momentum</h2>

<p align="center">
  <img src="./assets/contribution-city.svg" width="100%" alt="Unified 3D Isometric Contribution Skyline &amp; 52-Week Heatmap for @{ctx['login']}" />
</p>

<p align="center">
  <sub>Trailing {len(ctx['weeks'])} weeks: <code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}.</sub>
</p>

<br />

<p align="center">
  <a href="https://personal-portfolio-shivansh.vercel.app"><img src="https://img.shields.io/badge/Portfolio-0F172A?style=for-the-badge&amp;logo=vercel&amp;logoColor=38BDF8" alt="Portfolio" /></a>
  &nbsp;
  <a href="https://www.linkedin.com/in/shivanshconnection/"><img src="https://img.shields.io/badge/LinkedIn-0F172A?style=for-the-badge&amp;logo=linkedin&amp;logoColor=818CF8" alt="LinkedIn" /></a>
  &nbsp;
  <a href="mailto:shivanshconnection@gmail.com"><img src="https://img.shields.io/badge/Email-0F172A?style=for-the-badge&amp;logo=gmail&amp;logoColor=34D399" alt="Email" /></a>
  <br /><br />
  <sub><code>{ctx['location']}</code> &nbsp;·&nbsp; <code>Latest Activity: {ctx['last_active_date']}</code> &nbsp;·&nbsp; <code>Synced: {ctx['ist_time']} | {ctx['utc_time']}</code></sub>
</p>
'''
    with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(f"Wrote {README_PATH} ({len(readme)} bytes)")


def main():
    ctx = fetch_live_github_data()
    build_hero(ctx)
    build_about_bento(ctx)
    build_tech_spectrum(ctx)
    build_project_atlas(ctx)
    card_files = build_project_cards(ctx)
    build_cloud_credentials(ctx)
    build_contribution_city(ctx)
    build_readme(ctx, card_files)


if __name__ == "__main__":
    main()
