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
    """Cyber-Slate (#090D16) glass frame with top-border gradient shimmer and subtle outer tracers."""
    return f'''  <defs>
    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0B1120"/>
      <stop offset="48%" stop-color="#090D16"/>
      <stop offset="100%" stop-color="#070A12"/>
    </linearGradient>
    <linearGradient id="{grad_id}Rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.34"/>
      <stop offset="50%" stop-color="#1E293B" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#818CF8" stop-opacity="0.30"/>
    </linearGradient>
    <radialGradient id="{grad_id}GlowA" cx="{glow_cx}" cy="{glow_cy}" r="56%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.14"/>
      <stop offset="55%" stop-color="#818CF8" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{grad_id}GlowB" cx="88%" cy="86%" r="52%">
      <stop offset="0%" stop-color="#818CF8" stop-opacity="0.12"/>
      <stop offset="60%" stop-color="#38BDF8" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{grad_id}TopSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0"/>
      <stop offset="28%" stop-color="#38BDF8" stop-opacity="0.85"/>
      <stop offset="52%" stop-color="#F8FAFC" stop-opacity="0.95"/>
      <stop offset="75%" stop-color="#818CF8" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#818CF8" stop-opacity="0"/>
    </linearGradient>{extra_defs}
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}
    @keyframes borderShimmer {{
      0% {{ stroke-dashoffset: {w * 2}; opacity: 0.35; }}
      50% {{ opacity: 0.95; }}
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

  <!-- Cyber-Slate Card Shell & Soft Inner Radial Glows -->
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="url(#{grad_id})" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="none" stroke="url(#{grad_id}Rim)" stroke-width="1"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowA)"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{grad_id}GlowB)"/>
  {tracer_rect(0.75, 0.75, w - 1.5, h - 1.5, 16, "traceOuter", "#38BDF8", "11s", "0s", 1.8, 0.13, True, 0.90)}
  <!-- Top Gradient Shimmer Border (8s linear infinite) -->
  <line x1="24" y1="1.25" x2="{w-24}" y2="1.25" stroke="url(#{grad_id}TopSheen)" stroke-width="1.8" stroke-linecap="round" class="top-shimmer"/>
  <!-- Recessed Inner Glass Panel -->
  <rect x="14" y="14" width="{w-28}" height="{h-28}" rx="12" fill="#0D1322" fill-opacity="0.58" stroke="#1E293B" stroke-width="1"/>'''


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
# 1. hero-identity.svg (01 // IDENTITY BANNER — Flagship Cyber-Slate UI)
# ---------------------------------------------------------------------------
def build_hero(ctx):
    w, h = 880, 368
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 198
    pills_svg = []
    for idx, (name, bcount) in enumerate(top4):
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#38BDF8"
        pw = max(112, int(len(label) * 8.2 + 64))
        pills_svg.append(
            f'<rect x="{pill_x}" y="192" width="{pw}" height="32" rx="16" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>'
            f'<rect x="{pill_x}" y="192" width="{pw}" height="32" rx="16" fill="none" stroke="{color}" stroke-opacity="0.38" stroke-width="1"/>'
            f'<circle cx="{pill_x + 15}" cy="208" r="4" fill="{color}"/>'
            f'<text x="{pill_x + 26}" y="212.5" class="mono" font-size="12.5" font-weight="600" fill="#F8FAFC">{escape(label)} <tspan fill="{color}" font-weight="700">{pct:.0f}%</tspan></text>'
        )
        pill_x += pw + 10

    bio_lines = wrap_lines(ctx["bio"], max_chars=48, max_lines=2)
    bio_l1 = bio_lines[0] if len(bio_lines) > 0 else ""
    bio_l2 = bio_lines[1] if len(bio_lines) > 1 else ""
    loc_text = f" · {escape(ctx['location'])}" if ctx["location"] else ""

    if bio_l2:
        bio_l2_svg = (
            f'<path d="M203 151 L205 155.5 L209.5 157.5 L205 159.5 L203 164 L201 159.5 L196.5 157.5 L201 155.5 Z" fill="#38BDF8"/>'
            f'<text x="216" y="162" class="sans" font-size="14" fill="#94A3B8">{escape(bio_l2)}<tspan class="mono" font-size="13" font-weight="600" fill="#38BDF8">{loc_text}</tspan></text>'
        )
    else:
        bio_l2_svg = f'<text x="198" y="162" class="mono" font-size="13" font-weight="600" fill="#38BDF8">{escape(ctx["location"])}</text>'

    extra_defs = '''
    <clipPath id="avatarClip">
      <circle cx="108" cy="122" r="56"/>
    </clipPath>
    <radialGradient id="avatarHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.34"/>
      <stop offset="65%" stop-color="#818CF8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="starGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F8FAFC"/>
      <stop offset="45%" stop-color="#FBBF24"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>'''

    stats = [
        (str(ctx["owned_repo_count"]), "OWNED REPOS", "#F8FAFC", "#38BDF8"),
        (str(ctx["total_repos"]), "PUBLIC REPOS", "#F8FAFC", "#818CF8"),
        (str(ctx["total_contributions"]), "52W CONTRIBS", "#34D399", "#34D399"),
        (str(ctx["active_days"]), "ACTIVE DAYS", "#38BDF8", "#38BDF8"),
        (str(ctx["followers"]), "FOLLOWERS", "#F8FAFC", "#818CF8"),
    ]
    stat_cards = []
    sw, sg = 156, 11
    sx0 = 28
    for i, (val, lbl, col, top_bar) in enumerate(stats):
        sx = sx0 + i * (sw + sg)
        stat_cards.append(
            f'<rect x="{sx}" y="250" width="{sw}" height="88" rx="12" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>'
            f'<rect x="{sx + 56}" y="250" width="44" height="2.5" rx="1.25" fill="{top_bar}" fill-opacity="0.85"/>'
            f'<text x="{sx + sw/2:.1f}" y="290" text-anchor="middle" class="sans" font-size="28" font-weight="800" fill="{col}">{val}</text>'
            f'<text x="{sx + sw/2:.1f}" y="318" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{lbl}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
{card_shell(w, h, "heroBg", "14%", "20%", extra_defs)}

  <!-- Subtle Technical Arc -->
  <path d="M190 62 Q400 22 610 64" fill="none" stroke="#38BDF8" stroke-opacity="0.16" stroke-width="1.2"/>

  <!-- Top Telemetry Eyebrow with Pulsing LIVE TELEMETRY Dot -->
  <rect x="198" y="28" width="38" height="24" rx="6" fill="#0F172A" stroke="#38BDF8" stroke-opacity="0.45" stroke-width="1"/>
  <text x="217" y="44.5" text-anchor="middle" class="mono" font-size="12.5" font-weight="700" fill="#38BDF8">01</text>
  <text x="248" y="44.5" class="mono" font-size="13" font-weight="700" fill="#F8FAFC">@{escape(ctx['login'].upper())}</text>
  <circle cx="378" cy="40" r="6" fill="#34D399" fill-opacity="0.24" class="live-dot"/>
  <circle cx="378" cy="40" r="3.4" fill="#34D399" class="live-dot"/>
  <text x="390" y="44.5" class="mono" font-size="12.5" font-weight="700" fill="#34D399">LIVE TELEMETRY</text>

  <!-- Right Star & Impact Crest -->
  <circle cx="776" cy="116" r="70" fill="url(#avatarHalo)"/>
  <circle cx="776" cy="116" r="64" fill="#0F172A" fill-opacity="0.92" stroke="#1E293B" stroke-width="1.2"/>
  <circle cx="776" cy="116" r="56" fill="none" stroke="#818CF8" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="4 4"/>
  <text x="776" y="114" text-anchor="middle" class="sans" font-size="38" font-weight="800" fill="url(#starGrad)">{ctx['owned_stars']}</text>
  <text x="776" y="138" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#F8FAFC">OWNED STARS</text>
  <text x="776" y="157" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#FBBF24">{ctx['total_stars']} TOTAL</text>

  <!-- Left Luminous Avatar Portrait (Active Orbital Ring Preserved) -->
  <circle cx="108" cy="122" r="76" fill="url(#avatarHalo)"/>
  <circle cx="108" cy="122" r="63" fill="none" stroke="#818CF8" stroke-opacity="0.26" stroke-width="1.2"/>
  {tracer_circle(108, 122, 63, "traceAvatarRing", "#38BDF8", "6s", "0s", 1.8, 0.18, True, 0.92)}
  <circle cx="108" cy="122" r="58" fill="#090D16" stroke="#38BDF8" stroke-opacity="0.85" stroke-width="2"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="52" y="66" width="112" height="112" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip)"/>

  <!-- Avatar Live Pill -->
  <rect x="38" y="194" width="140" height="28" rx="14" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>
  <circle cx="54" cy="208" r="3.6" fill="#34D399" class="live-dot"/>
  <text x="66" y="212.5" class="mono" font-size="12.5" font-weight="600" fill="#F8FAFC">@{escape(ctx['login'][:11])}</text>

  <!-- Big Display Identity -->
  <text x="198" y="102" class="sans" font-size="38" font-weight="800" fill="#F8FAFC" letter-spacing="-0.02em">{escape(ctx['name'])}</text>
  <text x="198" y="135" class="sans" font-size="15" font-weight="600" fill="#CBD5E1">{escape(bio_l1)}</text>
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
    w, h = 880, 502
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:10]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    rows_svg = []
    extra_defs = []
    row_w, row_h = 824, 40
    start_x, start_y = 28, 82
    pitch = 47
    track_x, track_w = 312, 286

    for idx, (name, bcount) in enumerate(top_8):
        ry = start_y + idx * pitch
        pct = (bcount / total_bytes) * 100.0
        bar_w = max(10.0, (pct / 100.0) * track_w)
        color = LANG_COLORS.get(name) or ctx["lang_colors_api"].get(name) or "#38BDF8"
        badge = LANG_BADGES.get(name, escape(name[:2].upper()))
        kb_or_mb = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.0f} KB"
        rcnt = ctx["lang_repo_counts"].get(name, 0)
        rcnt_lbl = f"{rcnt} repo{'s' if rcnt != 1 else ''}"

        extra_defs.append(
            f'\n    <linearGradient id="barG{idx}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="{color}" stop-opacity="0.78"/>'
            f'<stop offset="100%" stop-color="#818CF8" stop-opacity="0.95"/>'
            f'</linearGradient>'
        )

        rows_svg.append(f'''  <g>
    <rect x="{start_x}" y="{ry}" width="{row_w}" height="{row_h}" rx="10" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>
    <rect x="{start_x}" y="{ry+8}" width="3.5" height="24" rx="1.75" fill="{color}"/>
    <text x="{start_x+18}" y="{ry+24.5}" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">0{idx+1}</text>
    <rect x="{start_x+46}" y="{ry+8}" width="38" height="24" rx="6" fill="#090D16" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>
    <text x="{start_x+65}" y="{ry+24.5}" text-anchor="middle" class="mono" font-size="12.5" font-weight="700" fill="{color}">{badge}</text>
    <text x="{start_x+98}" y="{ry+25}" class="sans" font-size="15" font-weight="700" fill="#F8FAFC">{escape(name)}</text>

    <!-- Horizontal Progress Bar -->
    <rect x="{track_x}" y="{ry+16}" width="{track_w}" height="8" rx="4" fill="#1E293B"/>
    <rect x="{track_x}" y="{ry+16}" width="{bar_w:.2f}" height="8" rx="4" fill="url(#barG{idx})"/>

    <!-- Right-Aligned Metrics (12.5px-15px) -->
    <text x="676" y="{ry+24.5}" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{rcnt_lbl}</text>
    <text x="762" y="{ry+24.5}" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{kb_or_mb}</text>
    <text x="836" y="{ry+25}" text-anchor="end" class="sans" font-size="15" font-weight="700" fill="{color}">{pct:.1f}%</text>
  </g>''')

    total_mb = total_bytes / (1024 * 1024)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
{card_shell(w, h, "specBg", "84%", "18%", "".join(extra_defs))}
{card_header(w, "02", "TECHNOLOGY SPECTRUM", f"{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB", "#38BDF8", show_live=True)}

  <!-- 8 One-Per-Line Language Telemetry Rows -->
{chr(10).join(rows_svg)}

  <!-- Clean Footer -->
  <text x="28" y="476" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">LIVE BYTE-WEIGHTED DISTRIBUTION</text>
  <text x="852" y="476" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">TAIL: {tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg)


# ---------------------------------------------------------------------------
# 3. project-constellation.svg (03 // A UNIVERSE OF WORK — Domain-Tailored Cards)
# ---------------------------------------------------------------------------
PROJECT_CARD_META = {
    "brain-byte": {
        "tag": "SOC AI · SECURITY",
        "accent": "#F87171",
        "desc": "AI SOC co-pilot correlating logs via React & spaCy NLP.",
    },
    "ExamAce": {
        "tag": "EDTECH · OCR + AI",
        "accent": "#818CF8",
        "desc": "AI exam prep with Tesseract OCR, PDF parsing & plans.",
    },
    "crowdsense-ai": {
        "tag": "CROWD TELEMETRY",
        "accent": "#34D399",
        "desc": "Live crowd heatmaps, AI alerts & congestion routing.",
    },
    "pomodoro-focus": {
        "tag": "FOCUS · FULL STACK",
        "accent": "#A78BFA",
        "desc": "Cloud Pomodoro timer using Express, Drizzle & Neon PG.",
    },
    "vote-route": {
        "tag": "CIVIC · ROUTING",
        "accent": "#38BDF8",
        "desc": "AI voter roadmap with ECI data & booth traffic routes.",
    },
    "moocfiJava": {
        "tag": "JAVA OOP · DSA",
        "accent": "#FBBF24",
        "desc": "Helsinki MOOC.fi Java I & II OOP & DSA exercises.",
    },
}


def build_constellation(ctx):
    w, h = 880, 658
    cx, cy = 440, 324

    # 3 concentric rings: r=74, r=118, r=164 (outermost edge x=276..604)
    # Cards: 248x136px on left (x=22..270) and right (x=610..858)
    slots = [
        (336, 160, 22, 92, "left"),
        (312, 324, 22, 256, "left"),
        (336, 488, 22, 420, "left"),
        (544, 160, 610, 92, "right"),
        (568, 324, 610, 256, "right"),
        (544, 488, 610, 420, "right"),
    ]

    nodes_svg = []
    tethers_svg = []
    card_w, card_h = 248, 136

    for idx, (repo, (ox, oy, kx, ky, side)) in enumerate(zip(ctx["pinned"][:6], slots)):
        rname = repo["name"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        meta = PROJECT_CARD_META.get(rname, {})
        lcolor = meta.get("accent") or LANG_COLORS.get(lang_name) or plang.get("color") or "#38BDF8"
        tag_lbl = meta.get("tag") or f"{lang_name.upper()} · SYSTEM"
        brief = meta.get("desc") or (repo.get("description") or f"{lang_name} repository")
        desc_lines = wrap_lines(brief, max_chars=29, max_lines=2)
        d1 = desc_lines[0]
        d2 = desc_lines[1] if len(desc_lines) > 1 else ""

        card_edge_x = kx + card_w if side == "left" else kx
        card_mid_y = ky + card_h / 2
        delay_s = f"{idx * 0.6:.1f}s"

        tethers_svg.append(
            f'  <line x1="{cx}" y1="{cy}" x2="{ox}" y2="{oy}" stroke="{lcolor}" stroke-opacity="0.30" stroke-width="1.2" stroke-dasharray="4 4"/>\n'
            f'  <line x1="{ox}" y1="{oy}" x2="{card_edge_x}" y2="{card_mid_y:.0f}" stroke="{lcolor}" stroke-opacity="0.62" stroke-width="1.5"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="6.5" fill="#090D16" stroke="{lcolor}" stroke-width="1.8"/>\n'
            f'  <circle cx="{ox}" cy="{oy}" r="2.8" fill="#F8FAFC"/>'
        )

        star_col = "#FBBF24" if stars > 0 else "#94A3B8"
        d2_svg = f'<text x="{kx+14}" y="{ky+94}" class="sans" font-size="12.5" fill="#CBD5E1">{escape(d2)}</text>' if d2 else ""
        nodes_svg.append(f'''  <g>
    <rect x="{kx}" y="{ky}" width="{card_w}" height="{card_h}" rx="12" fill="#0F172A" stroke="{lcolor}" stroke-opacity="0.34" stroke-width="1.1"/>
    <path d="M{kx+12} {ky} H{kx+card_w-12} Q{kx+card_w} {ky} {kx+card_w} {ky+12} V{ky+36} H{kx} V{ky+12} Q{kx} {ky} {kx+12} {ky} Z" fill="{lcolor}" fill-opacity="0.10"/>
    <rect x="{kx+14}" y="{ky}" width="54" height="3" rx="1.5" fill="{lcolor}"/>
    <text x="{kx+14}" y="{ky+25}" class="sans" font-size="15.5" font-weight="700" fill="#F8FAFC">{escape(truncate_text(rname, 16))}</text>
    <rect x="{kx+card_w-60}" y="{ky+8}" width="46" height="22" rx="6" fill="#090D16" stroke="{lcolor}" stroke-opacity="0.35" stroke-width="1"/>
    <text x="{kx+card_w-37}" y="{ky+23}" text-anchor="middle" class="mono" font-size="12.5" font-weight="700" fill="{star_col}">★ {stars}</text>
    <text x="{kx+14}" y="{ky+53}" class="mono" font-size="12.5" font-weight="700" fill="{lcolor}">{escape(tag_lbl)}</text>
    <text x="{kx+14}" y="{ky+75}" class="sans" font-size="12.5" fill="#F8FAFC">{escape(d1)}</text>
    {d2_svg}
    <line x1="{kx+14}" y1="{ky+106}" x2="{kx+card_w-14}" y2="{ky+106}" stroke="#1E293B" stroke-width="1"/>
    <circle cx="{kx+20}" cy="{ky+121}" r="3.8" fill="{lcolor}"/>
    <text x="{kx+30}" y="{ky+125}" class="mono" font-size="12.5" font-weight="600" fill="#F8FAFC">{escape(truncate_text(lang_name, 14))}</text>
    <text x="{kx+card_w-14}" y="{ky+125}" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">⑂ {forks}</text>
  </g>''')

    extra_defs = '''
    <radialGradient id="hubHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.34"/>
      <stop offset="60%" stop-color="#818CF8" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
    </radialGradient>'''

    extra_css = '''
    @keyframes hubPulse {
      0%, 100% { opacity: 0.40; transform: scale(0.96); }
      50% { opacity: 0.92; transform: scale(1.04); }
    }
    .hub-pulse {
      transform-box: fill-box;
      transform-origin: center;
      animation: hubPulse 4.5s ease-in-out infinite;
    }'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Project constellation orbital map for {escape(ctx['login'])}">
{card_shell(w, h, "spaceBg", "50%", "54%", extra_defs, extra_css)}
{card_header(w, "03", "A UNIVERSE OF WORK", f"{len(ctx['pinned'][:6])} PINNED SYSTEMS · ORBITAL MAP", "#818CF8")}

  <!-- Axes & 3 Luminous Concentric Rings -->
  <line x1="{cx-174}" y1="{cy}" x2="{cx+174}" y2="{cy}" stroke="#1E293B" stroke-width="1"/>
  <line x1="{cx}" y1="{cy-174}" x2="{cx}" y2="{cy+174}" stroke="#1E293B" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="#38BDF8" stroke-opacity="0.28" stroke-width="1.2"/>
  <circle cx="{cx}" cy="{cy}" r="118" fill="none" stroke="#818CF8" stroke-opacity="0.20" stroke-width="1"/>
  <circle cx="{cx}" cy="{cy}" r="164" fill="none" stroke="#1E293B" stroke-width="1.2"/>

  <!-- Tethers & Breathing Connector Nodes -->
{chr(10).join(tethers_svg)}

  <!-- Illuminated Center Hub with 4s Hypnotic Orbital Pulse -->
  <circle cx="{cx}" cy="{cy}" r="74" fill="url(#hubHalo)" class="hub-pulse"/>
  <circle cx="{cx}" cy="{cy}" r="62" fill="none" stroke="#818CF8" stroke-width="1.2" class="hub-pulse"/>
  <circle cx="{cx}" cy="{cy}" r="53" fill="none" stroke="#38BDF8" stroke-width="1.5" class="hub-pulse"/>
  <circle cx="{cx}" cy="{cy}" r="48" fill="#0F172A" stroke="#38BDF8" stroke-opacity="0.75" stroke-width="1.5"/>
  <circle cx="{cx}" cy="{cy-19}" r="3.4" fill="#34D399" class="live-dot"/>
  <text x="{cx}" y="{cy+3}" text-anchor="middle" class="mono" font-size="13" font-weight="700" fill="#F8FAFC">@{escape(ctx['login'][:11])}</text>
  <text x="{cx}" y="{cy+22}" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#38BDF8">CORE HUB</text>

  <!-- Orbiting Project Cards -->
{chr(10).join(nodes_svg)}

  <!-- Unified Footer Bar -->
  <rect x="22" y="592" width="836" height="42" rx="10" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>
  <text x="42" y="617.5" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">CONSTELLATION · {len(ctx['pinned'][:6])} PINNED SYSTEMS</text>
  <text x="838" y="617.5" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#38BDF8">{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} PUBLIC REPOS</text>
</svg>
'''
    write_svg("project-constellation.svg", svg)


# ---------------------------------------------------------------------------
# 3b. card-*.svg (UP CLOSE — Clickable 49% Spotlight Cards)
# ---------------------------------------------------------------------------
UP_CLOSE_DESCS = {
    "brain-byte": "AI SOC analyst co-pilot correlating firewall, server & cloud logs with React & spaCy NLP.",
    "crowdsense-ai": "Real-time crowd intelligence with live density heatmaps, AI alerts & congestion routing.",
    "vote-route": "AI-driven civic election dashboard turning ECI booth data into personalized voter roadmaps.",
    "ExamAce": "Full-stack AI exam prep monorepo with Tesseract OCR, PDF parsing & study planning.",
    "pomodoro-focus": "Cloud-synced Pomodoro workspace built with React, TypeScript, Express & Neon PostgreSQL.",
    "moocfiJava": "Complete University of Helsinki MOOC.fi Java Programming I & II OOP problem solutions.",
}


def build_project_cards(ctx):
    w, h = 432, 206
    spotlight_order = ["brain-byte", "crowdsense-ai", "vote-route", "ExamAce"]
    by_name = {r["name"]: r for r in ctx["pinned"] + ctx["owned_repos"]}
    selected = [by_name[n] for n in spotlight_order if n in by_name]
    if len(selected) < 4:
        seen = {r["name"] for r in selected}
        for r in ctx["pinned"]:
            if r["name"] not in seen:
                selected.append(r)
                seen.add(r["name"])
            if len(selected) == 4:
                break

    card_files = []
    for idx, repo in enumerate(selected[:4]):
        rname = repo["name"]
        stars = repo["stargazerCount"]
        forks = repo["forkCount"]
        plang = repo.get("primaryLanguage") or {}
        lang_name = plang.get("name") or "Code"
        meta = PROJECT_CARD_META.get(rname, {})
        accent = meta.get("accent") or LANG_COLORS.get(lang_name) or plang.get("color") or "#38BDF8"
        tag_lbl = meta.get("tag") or f"{lang_name.upper()} · SYSTEM"
        brief = UP_CLOSE_DESCS.get(rname) or (repo.get("description") or f"{lang_name} repository")
        lines = wrap_lines(brief, max_chars=46, max_lines=2)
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
            bar_segs.append(f'<rect x="{bx:.1f}" y="150" width="{seg_w:.1f}" height="4"{rx_attr} fill="{lcol}"/>')
            bx += seg_w
            pct = (edge["size"] / tot_b) * 100.0
            short_l = "JS" if lname == "JavaScript" else ("TS" if lname == "TypeScript" else truncate_text(lname, 9))
            legend_items.append((short_l, pct, lcol))
        if not bar_segs:
            bar_segs.append(f'<rect x="22" y="150" width="{bar_w}" height="4" rx="2" fill="{accent}"/>')
            legend_items.append((truncate_text(lang_name, 10), 100.0, accent))

        leg_svg = []
        lx = 22
        for short_l, pct, lcol in legend_items:
            leg_svg.append(
                f'<circle cx="{lx + 4}" cy="175" r="3.5" fill="{lcol}"/>'
                f'<text x="{lx + 12}" y="179" class="mono" font-size="12.5" font-weight="600" fill="#CBD5E1">{escape(short_l)} <tspan fill="#94A3B8">{pct:.0f}%</tspan></text>'
            )
            lx += max(72, len(short_l) * 8 + 52)

        pushed_at = repo.get("pushedAt") or ""
        upd_lbl = ""
        if pushed_at:
            try:
                upd_lbl = datetime.strptime(pushed_at[:10], "%Y-%m-%d").strftime("%b %Y").upper()
            except Exception:
                upd_lbl = ""

        d2_svg = f'<text x="22" y="128" class="sans" font-size="13.5" fill="#94A3B8">{escape(d2)}</text>' if d2 else ""
        star_col = "#FBBF24" if stars > 0 else "#94A3B8"

        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(rname)} spotlight card">
  <defs>
    <linearGradient id="cbg{idx}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0D1424"/>
      <stop offset="100%" stop-color="#090D16"/>
    </linearGradient>
    <radialGradient id="cglow{idx}" cx="15%" cy="12%" r="60%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}
  </style>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="url(#cbg{idx})" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="13" fill="url(#cglow{idx})"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="none" stroke="{accent}" stroke-opacity="0.28" stroke-width="1"/>
  <rect x="22" y="1" width="68" height="3" rx="1.5" fill="{accent}"/>

  <!-- Category Pill & Metrics -->
  <rect x="22" y="22" width="{max(118, len(tag_lbl)*8 + 20)}" height="24" rx="6" fill="#0F172A" stroke="{accent}" stroke-opacity="0.40"/>
  <text x="32" y="38.5" class="mono" font-size="12" font-weight="700" fill="{accent}">{escape(tag_lbl)}</text>
  <text x="410" y="38.5" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="{star_col}">★ {stars}  <tspan fill="#94A3B8">⑂ {forks}</tspan></text>

  <!-- Repo Title & External Indicator -->
  <text x="22" y="76" class="sans" font-size="21" font-weight="800" fill="#F8FAFC">{escape(rname)}</text>
  <text x="410" y="75" text-anchor="end" class="mono" font-size="15" font-weight="700" fill="{accent}">↗</text>

  <!-- Complete Brief Description -->
  <text x="22" y="106" class="sans" font-size="13.5" fill="#CBD5E1">{escape(d1)}</text>
  {d2_svg}

  <!-- Language Proportion Bar & Footer -->
  <rect x="22" y="150" width="{bar_w}" height="4" rx="2" fill="#1E293B"/>
  {"".join(bar_segs)}
  {"".join(leg_svg)}
  <text x="410" y="179" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="#64748B">{escape(upd_lbl)}</text>
</svg>
'''
        fname = f"card-{idx}.svg"
        write_svg(fname, svg)
        card_files.append((fname, repo["url"], rname, brief))
    return card_files


# ---------------------------------------------------------------------------
# 4. contribution-city.svg (04 // CONTRIBUTION CITY — Glowing 3D Skyline)
# ---------------------------------------------------------------------------
def build_contribution_city(ctx):
    w, h = 880, 448
    origin_x, origin_y = 382.0, 140.0
    tw, th = 8.1, 4.1

    cells = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cells.append((c_idx, r_idx, day["contributionCount"]))
    cells.sort(key=lambda item: (item[0] + item[1], item[0]))

    peak_count = max(1, ctx["peak_day"]["contributionCount"])
    max_tower_px = 78.0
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
                f'<polygon points="{pts}" fill="#0F172A" fill-opacity="0.90" stroke="#1E293B" stroke-width="0.65"/>'
            )
        else:
            bh = 8.0 + ((cnt ** 0.72) / scale_denom) * max_tower_px
            ratio = cnt / peak_count
            is_peak = ratio >= 0.45
            if is_peak:
                # Electric Cyan glowing skyscrapers
                c_top, c_left, c_right = "#E0F2FE", "#38BDF8", "#0284C7"
            elif ratio >= 0.18:
                # Indigo midrises
                c_top, c_left, c_right = "#C7D2FE", "#818CF8", "#4F46E5"
            else:
                # Emerald lowrises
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
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="#090D16" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="#090D16" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="#F8FAFC" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'</g>'
                )
            else:
                iso_polys.append(
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="#090D16" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="#090D16" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="#F8FAFC" stroke-opacity="0.30" stroke-width="0.45"/>'
                )

    density = (ctx["active_days"] / max(1, ctx["total_days"])) * 100.0
    extra_defs = '''
    <radialGradient id="cityHorizon" cx="68%" cy="56%" r="48%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#818CF8" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#090D16" stop-opacity="0"/>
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

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="3D Isometric Contribution City for {escape(ctx['login'])}">
{card_shell(w, h, "cityBg", "66%", "55%", extra_defs, extra_css)}
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#cityHorizon)"/>
{card_header(w, "04", "CONTRIBUTION CITY", f"{escape(ctx['date_range_label'])} · 3D SKYLINE", "#38BDF8")}

  <!-- Left Elevated Telemetry Panel -->
  <rect x="28" y="82" width="268" height="338" rx="12" fill="#0F172A" stroke="#1E293B" stroke-width="1.2"/>
  <text x="48" y="112" class="mono" font-size="12.5" font-weight="700" fill="#38BDF8">ANNUAL OUTPUT</text>
  <text x="48" y="166" class="sans" font-size="52" font-weight="800" fill="url(#bigNumGrad)">{ctx['total_contributions']}</text>
  <text x="48" y="190" class="sans" font-size="13.5" font-weight="500" fill="#94A3B8">contributions in the last year</text>

  <line x1="48" y1="210" x2="276" y2="210" stroke="#1E293B" stroke-width="1"/>

  <text x="48" y="236" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">ACTIVE DAYS</text>
  <text x="276" y="236" text-anchor="end" class="mono" font-size="14" font-weight="700" fill="#F8FAFC">{ctx['active_days']} ({density:.1f}%)</text>

  <text x="48" y="264" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">BUSIEST DAY</text>
  <text x="276" y="264" text-anchor="end" class="mono" font-size="14" font-weight="700" fill="#FBBF24">{ctx['peak_day']['contributionCount']} / day</text>

  <text x="48" y="292" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">PEAK DATE</text>
  <text x="276" y="292" text-anchor="end" class="mono" font-size="13" font-weight="600" fill="#F8FAFC">{ctx['peak_day']['date']}</text>

  <text x="48" y="320" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">STREAKS</text>
  <text x="276" y="320" text-anchor="end" class="mono" font-size="13" font-weight="600" fill="#34D399">{ctx['cur_streak']}d cur · {ctx['best_streak']}d max</text>

  <line x1="48" y1="338" x2="276" y2="338" stroke="#1E293B" stroke-width="1"/>
  <text x="48" y="364" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">SCALE</text>
  <rect x="116" y="353" width="13" height="12" rx="3" fill="#0F172A" stroke="#1E293B"/>
  <rect x="135" y="353" width="13" height="12" rx="3" fill="#34D399"/>
  <rect x="154" y="353" width="13" height="12" rx="3" fill="#818CF8"/>
  <rect x="173" y="353" width="13" height="12" rx="3" fill="#38BDF8"/>
  <text x="276" y="364" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#38BDF8">1–{ctx['peak_day']['contributionCount']}</text>

  <text x="48" y="398" class="mono" font-size="13" font-weight="700" fill="#34D399">@{escape(ctx['login'])}</text>
  <text x="276" y="398" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{len(ctx['weeks'])}w × 7d</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>
</svg>
'''
    write_svg("contribution-city.svg", svg)


# ---------------------------------------------------------------------------
# 5. energy-field.svg (05 // MOMENTUM & CONTRIBUTION TRAIL — Cyber-Slate Matrix)
# ---------------------------------------------------------------------------
def build_energy_field(ctx):
    w, h = 880, 348
    start_x, start_y = 74, 114
    cell, gap = 11.8, 3.2
    pitch = cell + gap

    level_colors = {
        "NONE": "#0F172A",
        "FIRST_QUARTILE": "#1E3A5F",
        "SECOND_QUARTILE": "#4F46E5",
        "THIRD_QUARTILE": "#818CF8",
        "FOURTH_QUARTILE": "#38BDF8",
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
            month_labels.append(f'<text x="{mx:.1f}" y="98" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">{m_abbr}</text>')
            last_month = m_abbr

    cells_svg = []
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx = start_x + c_idx * pitch
            cy = start_y + r_idx * pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, "#0F172A")
            if lv == "NONE":
                cells_svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" stroke="#1E293B" stroke-width="0.7"/>'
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
  <text x="28" y="{start_y + 1*pitch + 10:.1f}" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">Mon</text>
  <text x="28" y="{start_y + 3*pitch + 10:.1f}" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">Wed</text>
  <text x="28" y="{start_y + 5*pitch + 10:.1f}" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">Fri</text>

  <!-- 52x7 Contribution Matrix -->
  <g>
    {"".join(cells_svg)}
  </g>

  <!-- Unified Footer Metrics & Legend -->
  <rect x="28" y="244" width="610" height="72" rx="12" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>
  <text x="89" y="276" text-anchor="middle" class="sans" font-size="22" font-weight="800" fill="#34D399">{ctx['total_contributions']}</text>
  <text x="89" y="299" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">CONTRIBS</text>
  <line x1="150" y1="256" x2="150" y2="304" stroke="#1E293B"/>

  <text x="211" y="276" text-anchor="middle" class="sans" font-size="22" font-weight="800" fill="#F8FAFC">{ctx['active_days']}</text>
  <text x="211" y="299" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">ACTIVE DAYS</text>
  <line x1="272" y1="256" x2="272" y2="304" stroke="#1E293B"/>

  <text x="333" y="276" text-anchor="middle" class="sans" font-size="22" font-weight="800" fill="#818CF8">{ctx['cur_streak']}d</text>
  <text x="333" y="299" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">CURRENT</text>
  <line x1="394" y1="256" x2="394" y2="304" stroke="#1E293B"/>

  <text x="455" y="276" text-anchor="middle" class="sans" font-size="22" font-weight="800" fill="#38BDF8">{ctx['best_streak']}d</text>
  <text x="455" y="299" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">PEAK STREAK</text>
  <line x1="516" y1="256" x2="516" y2="304" stroke="#1E293B"/>

  <text x="577" y="276" text-anchor="middle" class="sans" font-size="22" font-weight="800" fill="#FBBF24">{ctx['peak_day']['contributionCount']}</text>
  <text x="577" y="299" text-anchor="middle" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">BUSIEST DAY</text>

  <!-- Intensity Legend Pill -->
  <rect x="652" y="244" width="200" height="72" rx="12" fill="#0F172A" stroke="#1E293B" stroke-width="1"/>
  <text x="698" y="284.5" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">LESS</text>
  <rect x="706" y="273" width="13" height="13" rx="3" fill="#0F172A" stroke="#1E293B"/>
  <rect x="724" y="273" width="13" height="13" rx="3" fill="#1E3A5F"/>
  <rect x="742" y="273" width="13" height="13" rx="3" fill="#4F46E5"/>
  <rect x="760" y="273" width="13" height="13" rx="3" fill="#818CF8"/>
  <rect x="778" y="273" width="13" height="13" rx="3" fill="#38BDF8"/>
  <text x="800" y="284.5" class="mono" font-size="12.5" font-weight="600" fill="#94A3B8">MORE</text>
</svg>
'''
    write_svg("energy-field.svg", svg)


# ---------------------------------------------------------------------------
# 6. README.md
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
  <a href="#about"><code>About</code></a> &nbsp;·&nbsp;
  <a href="#stack"><code>Stack</code></a> &nbsp;·&nbsp;
  <a href="#projects"><code>Projects</code></a> &nbsp;·&nbsp;
  <a href="#up-close"><code>Up Close</code></a> &nbsp;·&nbsp;
  <a href="#cloud"><code>Cloud &amp; Credentials</code></a> &nbsp;·&nbsp;
  <a href="#activity"><code>Activity</code></a>
</p>

<p align="center">
  <img src="./assets/hero-identity.svg" width="100%" alt="{ctx['name']} (@{ctx['login']}) — Live GitHub Profile Identity" />
</p>

<br />

<a id="about"></a>
<h2>About Me</h2>

<img align="right" width="225" src="https://user-images.githubusercontent.com/74038190/229223263-cf2e4b07-2615-4f87-9c38-e37600f8381a.gif" alt="Developer Workspace" />

<h4>Computer Engineering · University of Mumbai ({ctx['location']})</h4>

<p>
  <strong>Target Roles:</strong> SDE Intern · Java Developer · Full Stack Engineer · AWS Cloud Engineer
</p>

<p>
  <strong>What I Build:</strong> Production-minded backends with <strong>Java</strong>, <strong>Node.js</strong>, and <strong>SQL/NoSQL</strong>, paired with responsive <strong>React</strong> &amp; <strong>TypeScript</strong> interfaces.
</p>

<p>
  <strong>Cloud &amp; Hackathons:</strong> Training on core <strong>AWS Cloud</strong> architecture with <strong>Capgemini</strong> alongside <strong>Docker</strong>, <strong>GitHub Actions</strong>, and rapid hackathon builds.
</p>

<br clear="right" />

---

<br />

<a id="stack"></a>
<h2>Tech Stack</h2>

<p align="center">
  <img src="./assets/tech-spectrum.svg" width="100%" alt="Technology Spectrum — Live Byte-Weighted Language Telemetry" />
</p>

<br />

<h3 align="center"><strong>Languages</strong></h3>
<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg" width="42" height="42" alt="Java" title="Java" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/typescript/typescript-original.svg" width="42" height="42" alt="TypeScript" title="TypeScript" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg" width="42" height="42" alt="JavaScript" title="JavaScript" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg" width="42" height="42" alt="Python" title="Python" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/kotlin/kotlin-original.svg" width="42" height="42" alt="Kotlin" title="Kotlin" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg" width="42" height="42" alt="SQL" title="SQL" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/html5/html5-original.svg" width="42" height="42" alt="HTML5" title="HTML5" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/css3/css3-original.svg" width="42" height="42" alt="CSS3" title="CSS3" />
</p>

<h3 align="center"><strong>Frontend &amp; Mobile</strong></h3>
<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg" width="42" height="42" alt="React" title="React" /> &nbsp;&nbsp;
  <img src="https://skillicons.dev/icons?i=nextjs&amp;theme=dark" width="42" height="42" alt="Next.js" title="Next.js" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/vitejs/vitejs-original.svg" width="42" height="42" alt="Vite" title="Vite" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/tailwindcss/tailwindcss-original.svg" width="42" height="42" alt="Tailwind CSS" title="Tailwind CSS" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/android/android-original.svg" width="42" height="42" alt="Android / Jetpack Compose" title="Android / Jetpack Compose" />
</p>

<h3 align="center"><strong>Backend &amp; Data</strong></h3>
<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/nodejs/nodejs-original.svg" width="42" height="42" alt="Node.js" title="Node.js" /> &nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/express/F8FAFC" width="40" height="40" alt="Express" title="Express" /> &nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/fastify/F8FAFC" width="40" height="40" alt="Fastify" title="Fastify" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/postgresql/postgresql-original.svg" width="42" height="42" alt="PostgreSQL" title="PostgreSQL" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg" width="42" height="42" alt="MySQL" title="MySQL" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mongodb/mongodb-original.svg" width="42" height="42" alt="MongoDB" title="MongoDB" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/redis/redis-original.svg" width="42" height="42" alt="Redis" title="Redis" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/firebase/firebase-original.svg" width="42" height="42" alt="Cloud Firestore" title="Cloud Firestore" />
</p>

<h3 align="center"><strong>Cloud, DevOps &amp; AI</strong></h3>
<p align="center">
  <img src="https://skillicons.dev/icons?i=aws&amp;theme=dark" width="42" height="42" alt="AWS Cloud" title="AWS Cloud" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/docker/docker-original.svg" width="42" height="42" alt="Docker" title="Docker" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/git/git-original.svg" width="42" height="42" alt="Git" title="Git" /> &nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/github/F8FAFC" width="40" height="40" alt="GitHub Actions" title="GitHub &amp; Actions" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/linux/linux-original.svg" width="42" height="42" alt="Linux" title="Linux" /> &nbsp;&nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/vscode/vscode-original.svg" width="42" height="42" alt="VS Code" title="VS Code" /> &nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/googlegemini/38BDF8" width="40" height="40" alt="Gemini / Anthropic SDKs" title="Gemini / Anthropic SDKs" /> &nbsp;&nbsp;
  <img src="https://cdn.simpleicons.org/huggingface/FBBF24" width="40" height="40" alt="Hugging Face" title="Hugging Face" />
</p>

<br />

---

<br />

<a id="projects"></a>
<h2>Featured Projects</h2>

<p align="center">
  <img src="./assets/project-constellation.svg" width="100%" alt="A Universe of Work — Live Pinned Repository Topology" />
</p>

<br />

<a id="up-close"></a>
<h3>Up close</h3>

<p align="center">
  {up_close_html}
</p>

<br />

<details>
<summary><strong>More Engineering Builds (6 Additional Verified Repositories)</strong></summary>
<br />

- <a href="https://github.com/sirshivansh/pomodoro-focus"><strong>pomodoro-focus</strong></a> — Cloud-synced Pomodoro workspace built with <code>React</code>, <code>TypeScript</code>, <code>Express</code>, and <code>Neon PostgreSQL</code>.
- <a href="https://github.com/sirshivansh/moocfiJava"><strong>moocfiJava</strong></a> — University of Helsinki MOOC.fi <code>Java</code> Programming I &amp; II OOP and DSA coursework.
- <a href="https://github.com/sirshivansh/payrecover-ai"><strong>payrecover-ai</strong></a> — AI-assisted failed-payment recovery monorepo (<code>Fastify</code> · <code>React</code> · <code>PostgreSQL 16</code> · <code>Redis 7</code> · <code>Kysely</code> · <code>Docker</code>).
- <a href="https://github.com/sirshivansh/smart_library_system"><strong>smart_library_system</strong></a> — Java 11 MVC/DAO library management system backed by <code>MySQL</code>, <code>JDBC</code>, and <code>JUnit 4</code>.
- <a href="https://github.com/sirshivansh/TwogetherApp"><strong>TwogetherApp</strong></a> — Offline-first native Android app built with <code>Kotlin</code>, <code>Jetpack Compose Material 3</code>, and <code>Cloud Firestore</code>.
- <a href="https://github.com/sirshivansh/AuraHealth-AI"><strong>AuraHealth-AI</strong></a> — Healthcare triage &amp; medical entity NLP prototype (<code>Python</code> · <code>Flask</code> · <code>spaCy</code>).

</details>

<br />

---

<br />

<a id="cloud"></a>
<h2>Cloud &amp; Credentials</h2>

<h4>Verified Training &amp; Programs</h4>

- **AWS Cloud Computing Training — Capgemini** *(In Progress)*: Core AWS services across `IAM`, `EC2`, `S3`, `VPC`, `Lambda`, `CloudFront`, `RDS`, and `CloudWatch`.
- **DeepTech Java Training — Anudip Foundation**: Core Java, OOP, DSA, MySQL, JDBC, and JUnit testing ([`AnudipAssignmentsAndProject`](https://github.com/sirshivansh/AnudipAssignmentsAndProject), [`smart_library_system`](https://github.com/sirshivansh/smart_library_system)).
- **Java Programming I &amp; II — University of Helsinki (MOOC.fi)**: Object-oriented problem solving in Java ([`moocfiJava`](https://github.com/sirshivansh/moocfiJava)).
- **Hackathons &amp; Build Sprints**: End-to-end systems shipped for [`crowdsense-ai`](https://github.com/sirshivansh/crowdsense-ai), [`vote-route`](https://github.com/sirshivansh/vote-route), [`brain-byte`](https://github.com/sirshivansh/brain-byte), [`AuraHealth-AI`](https://github.com/sirshivansh/AuraHealth-AI), and [`footprint-lens`](https://github.com/sirshivansh/footprint-lens).

<br />

| AWS Domain | Capgemini Training Focus | Hands-On Applied Practice |
| :--- | :--- | :--- |
| **Identity &amp; Security (`IAM`)** | Least-privilege roles, policies, groups, MFA, service permissions | Role-based `firestore.rules`, JWT auth, Helmet rate-limiting |
| **Compute &amp; Serverless (`EC2`, `Lambda`)** | EC2 lifecycle, AMIs, security groups, event-driven Lambda flows | Multi-stage `Dockerfile` builds, Linux envs, serverless Cloud Functions |
| **Storage, CDN &amp; Data (`S3`, `CloudFront`, `RDS`)** | S3 policies/lifecycle, CloudFront edge caching/OAC, managed RDS | Managed PostgreSQL (`Neon`), Redis 7 caching, MySQL JDBC schemas |
| **Networking &amp; Ops (`VPC`, `CloudWatch`)** | Public/private subnets, route tables, IGW/NAT, logs &amp; alarms | Docker Compose multi-container networking, Pino logs, GitHub Actions |

<br />

---

<br />

<a id="activity"></a>
<h2>Activity &amp; Momentum</h2>

<p align="center">
  <img src="./assets/contribution-city.svg" width="100%" alt="Contribution City — Live 3D Isometric Contribution Skyline for @{ctx['login']}" />
</p>

<p align="center">
  <sub>Trailing {len(ctx['weeks'])} weeks: <code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}.</sub>
</p>

<br />

<p align="center">
  <img src="./assets/energy-field.svg" width="100%" alt="Momentum &amp; Contribution Trail — Live 52-Week Activity Matrix" />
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
    build_contribution_city(ctx)
    build_tech_spectrum(ctx)
    build_constellation(ctx)
    card_files = build_project_cards(ctx)
    build_energy_field(ctx)
    build_readme(ctx, card_files)


if __name__ == "__main__":
    main()
