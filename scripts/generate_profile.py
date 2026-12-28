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

LANG_COLORS_LIGHT = {
    "TypeScript": "#0284C7",
    "HTML": "#EA580C",
    "Kotlin": "#7C3AED",
    "Jupyter Notebook": "#D97706",
    "JavaScript": "#CA8A04",
    "Java": "#B45309",
    "CSS": "#2563EB",
    "Python": "#059669",
    "Shell": "#16A34A",
    "Dockerfile": "#0891B2",
    "C++": "#DB2777",
    "C": "#475569",
    "Go": "#0891B2",
    "Rust": "#EA580C",
}

THEMES = {
    "dark": {
        "bg_a": "#0B101B", "bg_b": "#080B12", "bg_c": "#06080E",
        "panel": "#0D1322", "panel_op": "0.88", "panel_solid": "#090D16",
        "well": "#07090F", "chip": "#0F172A", "border": "#1E293B",
        "dot": "#94A3B8", "dot_op": "0.11",
        "text_hi": "#F8FAFC", "text_body": "#CBD5E1", "text_mid": "#94A3B8", "text_muted": "#64748B",
        "cyan": "#38BDF8", "indigo": "#818CF8", "emerald": "#34D399",
        "amber": "#FBBF24", "coral": "#F87171", "violet": "#A78BFA",
        "tracer": "#38BDF8", "sheen_mid": "#F8FAFC", "rim_a": "#38BDF8", "rim_b": "#818CF8",
        "hm_none": "#090D16", "hm_1": "#1E3A5F", "hm_2": "#4F46E5", "hm_3": "#818CF8", "hm_4": "#38BDF8",
        "iso_zero": "#0D1322", "iso_zero_stroke": "#1E293B",
        "iso_hi": ("#E0F2FE", "#38BDF8", "#0284C7"),
        "iso_mid": ("#C7D2FE", "#818CF8", "#4F46E5"),
        "iso_low": ("#A7F3D0", "#34D399", "#059669"),
        "iso_edge": "#07090F", "iso_top_stroke": "#F8FAFC",
    },
    "light": {
        "bg_a": "#FFFFFF", "bg_b": "#F8FAFC", "bg_c": "#F1F5F9",
        "panel": "#FFFFFF", "panel_op": "0.96", "panel_solid": "#F8FAFC",
        "well": "#F1F5F9", "chip": "#EFF6FF", "border": "#CBD5E1",
        "dot": "#64748B", "dot_op": "0.12",
        "text_hi": "#0F172A", "text_body": "#334155", "text_mid": "#475569", "text_muted": "#64748B",
        "cyan": "#0284C7", "indigo": "#4F46E5", "emerald": "#059669",
        "amber": "#D97706", "coral": "#DC2626", "violet": "#7C3AED",
        "tracer": "#0284C7", "sheen_mid": "#4F46E5", "rim_a": "#0284C7", "rim_b": "#4F46E5",
        "hm_none": "#F1F5F9", "hm_1": "#BAE6FD", "hm_2": "#7DD3FC", "hm_3": "#6366F1", "hm_4": "#0284C7",
        "iso_zero": "#E2E8F0", "iso_zero_stroke": "#CBD5E1",
        "iso_hi": ("#BAE6FD", "#0284C7", "#0369A1"),
        "iso_mid": ("#C7D2FE", "#6366F1", "#4338CA"),
        "iso_low": ("#A7F3D0", "#10B981", "#047857"),
        "iso_edge": "#FFFFFF", "iso_top_stroke": "#0F172A",
    },
}


def theme_lang_color(theme_name, lang_name, api_color=None):
    palette = LANG_COLORS_LIGHT if theme_name == "light" else LANG_COLORS
    return palette.get(lang_name) or (api_color if theme_name == "dark" else None) or THEMES[theme_name]["cyan"]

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


def write_svg(filename, content, subdir=None):
    target_dir = os.path.join(ASSETS_DIR, subdir) if subdir else ASSETS_DIR
    os.makedirs(target_dir, exist_ok=True)
    path = os.path.join(target_dir, filename)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"Wrote {path} ({len(content)} bytes)")


def live_radar_dot(cx, cy, color, r=3.2, dur="3.8s"):
    """Calm, breathing SMIL status beacon (works natively inside GitHub <img> tags)."""
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" fill-opacity="0.30">'
        f'<animate attributeName="r" values="{r};{r + 4.2:.1f};{r}" dur="{dur}" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
        f'<animate attributeName="fill-opacity" values="0.42;0;0.42" dur="{dur}" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
        f'</circle>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}">'
        f'<animate attributeName="opacity" values="0.82;1;0.82" dur="{dur}" repeatCount="indefinite"/>'
        f'</circle>'
    )


def static_dot(cx, cy, color, r=3.2):
    """Crisp soft-glow status dot with zero distracting motion."""
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r + 2.6:.1f}" fill="{color}" fill-opacity="0.16"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>'
    )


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


def _calm_dur(duration):
    try:
        secs = float(str(duration).rstrip("s"))
        return f"{max(10.0, secs * 1.45):.2f}s"
    except Exception:
        return "16s"


def tracer_rect(x, y, w, h, rx, anim_name, color, duration="14s", delay="0s", stroke_width=1.0, dash_ratio=0.10, dual=False, opacity=0.42):
    p = rect_perim(w, h, rx)
    beam = p * dash_ratio
    gap = p * (0.5 - dash_ratio) if dual else (p - beam)
    dash = f"{beam:.2f} {gap:.2f}"
    end = p if anim_name in REVERSE_ANIMS else -p
    dur = _calm_dur(duration)
    anim = f'<animate attributeName="stroke-dashoffset" from="0" to="{end:.2f}" dur="{dur}" begin="{delay}" repeatCount="indefinite"/>'
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" '
        f'stroke="{color}" stroke-opacity="{opacity:.2f}" stroke-width="{stroke_width:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</rect>'
    )


def tracer_circle(cx, cy, r, anim_name, color, duration="20s", delay="0s", stroke_width=1.1, dash_ratio=0.16, dual=False, opacity=0.58):
    p = circle_perim(r)
    beam = p * dash_ratio
    gap = p * (0.5 - dash_ratio) if dual else (p - beam)
    dash = f"{beam:.2f} {gap:.2f}"
    end = p if anim_name in REVERSE_ANIMS else -p
    dur = duration
    anim = f'<animate attributeName="stroke-dashoffset" from="0" to="{end:.2f}" dur="{dur}" begin="{delay}" repeatCount="indefinite"/>'
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
        f'stroke="{color}" stroke-opacity="{opacity * 0.28:.2f}" stroke-width="{stroke_width + 1.6:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</circle>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
        f'stroke="{color}" stroke-opacity="{opacity:.2f}" stroke-width="{stroke_width:.1f}" stroke-linecap="round" '
        f'stroke-dasharray="{dash}">{anim}</circle>'
    )


def card_shell(w, h, theme_name="dark", grad_id="cardBg", glow_cx="18%", glow_cy="16%", extra_defs="", extra_css=""):
    """Dual-theme Editorial Bento shell with dot-matrix grid and native SMIL border motion."""
    t = THEMES[theme_name]
    gid = f"{grad_id}_{theme_name}"
    top_sheen_def = ""
    if grad_id == "heroBg":
        top_sheen_def = f'''
    <linearGradient id="{gid}TopSheen" x1="-60%" y1="0%" x2="40%" y2="0%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0"/>
      <stop offset="35%" stop-color="{t['cyan']}" stop-opacity="0.52"/>
      <stop offset="50%" stop-color="{t['sheen_mid']}" stop-opacity="0.68"/>
      <stop offset="65%" stop-color="{t['indigo']}" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="{t['indigo']}" stop-opacity="0"/>
      <animate attributeName="x1" values="-80%;110%" dur="12s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="20%;210%" dur="12s" repeatCount="indefinite"/>
    </linearGradient>'''
    return f'''  <defs>
    <linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg_a']}"/>
      <stop offset="55%" stop-color="{t['bg_b']}"/>
      <stop offset="100%" stop-color="{t['bg_c']}"/>
    </linearGradient>
    <pattern id="{gid}Dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="0.95" fill="{t['dot']}" fill-opacity="{t['dot_op']}"/>
    </pattern>
    <linearGradient id="{gid}Rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['rim_a']}" stop-opacity="0.34"/>
      <stop offset="50%" stop-color="{t['border']}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{t['rim_b']}" stop-opacity="0.30"/>
    </linearGradient>
    <radialGradient id="{gid}GlowA" cx="{glow_cx}" cy="{glow_cy}" r="56%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="{0.13 if theme_name == 'dark' else 0.08}"/>
      <stop offset="55%" stop-color="{t['indigo']}" stop-opacity="{0.05 if theme_name == 'dark' else 0.03}"/>
      <stop offset="100%" stop-color="{t['bg_b']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{gid}GlowB" cx="88%" cy="86%" r="52%">
      <stop offset="0%" stop-color="{t['indigo']}" stop-opacity="{0.11 if theme_name == 'dark' else 0.06}"/>
      <stop offset="60%" stop-color="{t['cyan']}" stop-opacity="{0.03 if theme_name == 'dark' else 0.02}"/>
      <stop offset="100%" stop-color="{t['bg_b']}" stop-opacity="0"/>
    </radialGradient>{top_sheen_def}{extra_defs}
  </defs>

  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}{extra_css}
  </style>

  <!-- Dual-Theme Editorial Bento Frame (calm motion — top sheen on hero only) -->
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="url(#{gid})" stroke="{t['border']}" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{gid}Dots)"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="none" stroke="url(#{gid}Rim)" stroke-width="1.1"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{gid}GlowA)"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#{gid}GlowB)"/>
  {f'<line x1="28" y1="1.25" x2="{w-28}" y2="1.25" stroke="url(#{gid}TopSheen)" stroke-width="1.4" stroke-linecap="round"/>' if grad_id == "heroBg" else ''}'''


def card_header(w, index_num, title, right_label, theme_name="dark", accent=None, show_live=False):
    """High-contrast 17px section header with SMIL live radar telemetry indicator."""
    t = THEMES[theme_name]
    acc = accent or t["cyan"]
    live_svg = ""
    right_x = w - 30
    if show_live:
        live_svg = (
            static_dot(w - 146, 39, t["emerald"], 3.2)
            + f'<text x="{w - 30}" y="43.5" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="{t["emerald"]}">LIVE TELEMETRY</text>'
        )
        right_x = w - 170
    return f'''  <!-- Flagship Header (17px Title + 12.5px Metadata) -->
  <rect x="28" y="25" width="38" height="26" rx="7" fill="{t['chip']}" stroke="{acc}" stroke-opacity="0.45" stroke-width="1"/>
  <text x="47" y="42.5" text-anchor="middle" class="mono" font-size="13" font-weight="700" fill="{acc}">{index_num}</text>
  <circle cx="80" cy="38" r="3.5" fill="{acc}"/>
  <text x="93" y="44" class="sans" font-size="17" font-weight="700" fill="{t['text_hi']}" letter-spacing="0.04em">{escape(title)}</text>
  {live_svg}
  <text x="{right_x}" y="43.5" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="{t['text_mid']}">{escape(right_label)}</text>
  <line x1="28" y1="64" x2="{w-28}" y2="64" stroke="{t['border']}" stroke-width="1"/>'''


# ---------------------------------------------------------------------------
# 1. hero-identity.svg (01 // ASYMMETRIC OBSIDIAN HERO BENTO)
# ---------------------------------------------------------------------------
def build_hero(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 364
    total_bytes = sum(ctx["lang_bytes"].values()) or 1
    top4 = sorted(ctx["lang_bytes"].items(), key=lambda x: -x[1])[:4]

    pill_x = 42
    pills_svg = []
    for name, bcount in top4:
        pct = (bcount / total_bytes) * 100.0
        label = "Jupyter" if name == "Jupyter Notebook" else name
        color = theme_lang_color(theme_name, name, ctx["lang_colors_api"].get(name))
        pw = max(94, int(len(label) * 7.6 + 52))
        pills_svg.append(
            f'<rect x="{pill_x}" y="280" width="{pw}" height="32" rx="16" fill="{t["panel"]}" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>'
            f'<circle cx="{pill_x + 14}" cy="296" r="3.8" fill="{color}"/>'
            f'<text x="{pill_x + 24}" y="300.5" class="mono" font-size="12" font-weight="600" fill="{t["text_hi"]}">{escape(label)} <tspan fill="{color}" font-weight="700">{pct:.0f}%</tspan></text>'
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

    extra_defs = f'''
    <clipPath id="avatarClip_{theme_name}">
      <circle cx="94" cy="126" r="46"/>
    </clipPath>
    <radialGradient id="avatarHalo_{theme_name}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="{0.34 if theme_name == 'dark' else 0.18}"/>
      <stop offset="65%" stop-color="{t['indigo']}" stop-opacity="{0.14 if theme_name == 'dark' else 0.08}"/>
      <stop offset="100%" stop-color="{t['bg_b']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sparkFill_{theme_name}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="0.36"/>
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="heroNumGrad_{theme_name}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['text_hi']}"/>
      <stop offset="55%" stop-color="{t['cyan']}"/>
      <stop offset="100%" stop-color="{t['indigo']}"/>
    </linearGradient>'''

    micro_tiles = [
        (546, 200, "PUBLIC REPOS", str(ctx["total_repos"]), f"{ctx['owned_repo_count']} owned", t["text_hi"], t["cyan"]),
        (707, 200, "EARNED STARS", str(ctx["owned_stars"]), f"{ctx['total_stars']} total", t["amber"], t["amber"]),
        (546, 274, "ACTIVE DAYS", str(ctx["active_days"]), f"peak {ctx['peak_day']['contributionCount']}/d", t["cyan"], t["emerald"]),
        (707, 274, "FOLLOWERS", str(ctx["followers"]), f"{ctx['best_streak']}d streak", t["indigo"], t["indigo"]),
    ]
    tiles_svg = []
    for tx, ty, lbl, val, sub, val_col, bar_col in micro_tiles:
        tiles_svg.append(
            f'<rect x="{tx}" y="{ty}" width="149" height="66" rx="12" fill="{t["panel"]}" fill-opacity="{t["panel_op"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="{tx + 14}" y="{ty}" width="36" height="2.5" rx="1.25" fill="{bar_col}" fill-opacity="0.88"/>'
            f'<text x="{tx + 14}" y="{ty + 24}" class="mono" font-size="12" font-weight="600" fill="{t["text_mid"]}">{lbl}</text>'
            f'<text x="{tx + 14}" y="{ty + 52}" class="sans" font-size="23" font-weight="800" fill="{val_col}">{val}</text>'
            f'<text x="{tx + 135}" y="{ty + 51}" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t["text_muted"]}">{escape(sub)}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub profile header for {escape(ctx['login'])}">
{card_shell(w, h, theme_name, "heroBg", "18%", "22%", extra_defs)}

  <!-- Left Bento Identity Panel -->
  <rect x="24" y="24" width="508" height="316" rx="14" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>

  <!-- Top Status Row with SMIL Sonar Radar -->
  {live_radar_dot(48, 48, t["emerald"], 3.2, "3.8s")}
  <text x="61" y="52.5" class="mono" font-size="12.5" font-weight="700" fill="{t['emerald']}">OPEN TO SDE · JAVA · FULL-STACK · AWS</text>

  <!-- Avatar Portrait & Single Slow Orbital Arc (calm wow factor) -->
  <circle cx="94" cy="126" r="62" fill="url(#avatarHalo_{theme_name})"/>
  <circle cx="94" cy="126" r="54" fill="none" stroke="{t['indigo']}" stroke-opacity="0.22" stroke-width="1"/>
  {tracer_circle(94, 126, 54, "traceAvatarRing", t["cyan"], "22s", "0s", 1.2, 0.16, True, 0.62)}
  <circle cx="94" cy="126" r="48" fill="{t['well']}" stroke="{t['cyan']}" stroke-opacity="0.62" stroke-width="1.4"/>
  <image href="data:image/jpeg;base64,{ctx['avatar_b64']}" x="48" y="80" width="92" height="92" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatarClip_{theme_name})"/>

  <!-- Big Editorial Display Wordmark -->
  <text x="160" y="108" class="sans" font-size="35" font-weight="800" fill="{t['text_hi']}" letter-spacing="-0.02em">{escape(ctx['name'])}</text>
  <text x="160" y="133" class="mono" font-size="13" font-weight="600" fill="{t['cyan']}">@{escape(ctx['login'])} <tspan fill="{t['text_muted']}">·</tspan> <tspan fill="{t['text_mid']}">{loc_label}</tspan></text>
  <text x="160" y="160" class="sans" font-size="13" font-weight="500" fill="{t['text_body']}">{escape(bio_l1)}</text>
  <text x="160" y="181" class="sans" font-size="13" font-weight="500" fill="{t['text_mid']}">{escape(bio_l2)}</text>

  <!-- Subtle Horizontal Rule & Top 4 Languages -->
  <line x1="42" y1="204" x2="514" y2="204" stroke="{t['border']}" stroke-width="1"/>
  <text x="42" y="229" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">PRIMARY LANGUAGES BY PUBLIC CODE</text>
  <text x="42" y="256" class="sans" font-size="14" font-weight="600" fill="{t['text_hi']}">University of Mumbai · Computer Engineering</text>
  {"".join(pills_svg)}

  <!-- Top-Right Bento Sparkline KPI Card -->
  <rect x="546" y="24" width="310" height="164" rx="14" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="566" y="52" class="mono" font-size="12.5" font-weight="700" fill="{t['cyan']}">52W OUTPUT</text>
  <text x="836" y="52" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">16W TREND</text>
  <text x="566" y="108" class="sans" font-size="44" font-weight="800" fill="url(#heroNumGrad_{theme_name})">{ctx['total_contributions']}</text>
  <text x="566" y="132" class="sans" font-size="13" font-weight="500" fill="{t['text_mid']}">total contributions</text>
  <text x="566" y="164" class="mono" font-size="12" font-weight="600" fill="{t['emerald']}">ACTIVE STREAK: {ctx['cur_streak']}d</text>

  <!-- Subtle Sparkline Guide + Animated Traveling Pulse -->
  <line x1="706" y1="117" x2="836" y2="117" stroke="{t['border']}" stroke-dasharray="3 3" stroke-width="1"/>
  <line x1="706" y1="154" x2="836" y2="154" stroke="{t['border']}" stroke-width="1"/>
  <polygon points="{area_pts}" fill="url(#sparkFill_{theme_name})"/>
  <polyline points="{line_pts}" fill="none" stroke="{t['cyan']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <polyline points="{line_pts}" fill="none" stroke="{t['text_hi']}" stroke-opacity="0.55" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="22 246">
    <animate attributeName="stroke-dashoffset" from="268" to="-268" dur="7.5s" repeatCount="indefinite"/>
  </polyline>
  {live_radar_dot(round(last_px, 1), round(last_py, 1), t["cyan"], 2.8, "3.6s")}

  <!-- Bottom-Right 2x2 Asymmetric Micro-Tiles -->
  {"".join(tiles_svg)}
</svg>
'''
    write_svg("hero-identity.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 2. about-bento.svg (02 // ENGINEERING DNA & LIVE TERMINAL SPEC)
# ---------------------------------------------------------------------------
def build_about_bento(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 256
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="About Shivansh Mishra engineering spec">
{card_shell(w, h, theme_name, "aboutBg", "22%", "28%")}

  <!-- Left Editorial Bio Bento -->
  <rect x="24" y="24" width="408" height="208" rx="14" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="42" y="42" width="142" height="24" rx="6" fill="{t['chip']}" stroke="{t['cyan']}" stroke-opacity="0.42"/>
  <text x="52" y="58.5" class="mono" font-size="12" font-weight="700" fill="{t['cyan']}">02 · ABOUT &amp; DNA</text>
  <text x="42" y="96" class="sans" font-size="20" font-weight="800" fill="{t['text_hi']}">Engineering &amp; Cloud Focus</text>

  {static_dot(46, 130, t["cyan"], 3.2)}
  <text x="58" y="134" class="sans" font-size="13.5" fill="{t['text_body']}">Final-year <tspan font-weight="700" fill="{t['text_hi']}">CSE</tspan> · University of Mumbai.</text>

  {static_dot(46, 164, t["indigo"], 3.2)}
  <text x="58" y="168" class="sans" font-size="13.5" fill="{t['text_body']}"><tspan font-weight="700" fill="{t['text_hi']}">Java, SQL, React</tspan> &amp; Node.js apps.</text>

  {static_dot(46, 198, t["emerald"], 3.2)}
  <text x="58" y="202" class="sans" font-size="13.5" fill="{t['text_body']}"><tspan font-weight="700" fill="{t['text_hi']}">Capgemini AWS</tspan> · Docker &amp; Hackathons.</text>

  <!-- Right Terminal Spec Bento (stack.yaml with live blinking cursor) -->
  <rect x="446" y="24" width="410" height="208" rx="14" fill="{t['panel_solid']}" stroke="{t['border']}" stroke-width="1"/>
  <path d="M460 24 H842 Q856 24 856 38 V58 H446 V38 Q446 24 460 24 Z" fill="{t['well']}"/>
  <line x1="446" y1="58" x2="856" y2="58" stroke="{t['border']}" stroke-width="1"/>
  <circle cx="466" cy="41" r="4.5" fill="{t['coral']}" fill-opacity="0.80"/>
  <circle cx="482" cy="41" r="4.5" fill="{t['amber']}" fill-opacity="0.80"/>
  <circle cx="498" cy="41" r="4.5" fill="{t['emerald']}" fill-opacity="0.80"/>
  <text x="838" y="45" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">~/sirshivansh/stack.yaml</text>

  <text x="464" y="86" class="mono" font-size="12" fill="{t['indigo']}">roles:    <tspan fill="{t['text_hi']}">[SDE, Java, Full-Stack, AWS]</tspan></text>
  <text x="464" y="112" class="mono" font-size="12" fill="{t['indigo']}">backend:  <tspan fill="{t['cyan']}">Java · Node · Express · Fastify</tspan></text>
  <text x="464" y="138" class="mono" font-size="12" fill="{t['indigo']}">frontend: <tspan fill="{t['cyan']}">React · Next.js · TypeScript</tspan></text>
  <text x="464" y="164" class="mono" font-size="12" fill="{t['indigo']}">data:     <tspan fill="{t['text_body']}">Postgres · MySQL · Mongo · Redis</tspan></text>
  <text x="464" y="190" class="mono" font-size="12" fill="{t['indigo']}">cloud:    <tspan fill="{t['amber']}">AWS (IAM, EC2, S3, VPC, Lambda)</tspan></text>
  <text x="464" y="216" class="mono" font-size="12" fill="{t['indigo']}">status:   <tspan fill="{t['emerald']}">shipping · open_to_internships</tspan></text>
  <rect x="763" y="205" width="7" height="14" rx="1.5" fill="{t['emerald']}">
    <animate attributeName="opacity" values="0.95;0.15;0.95" dur="1.4s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>
  </rect>
</svg>
'''
    write_svg("about-bento.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 3. tech-spectrum.svg (03 // 2-COL ARCHITECTURE + ANIMATED STACKED RIBBON)
# ---------------------------------------------------------------------------
def build_tech_spectrum(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 356
    lang_bytes = ctx["lang_bytes"]
    total_bytes = sum(lang_bytes.values()) or 1
    ranked = sorted(lang_bytes.items(), key=lambda x: -x[1])
    top_8 = ranked[:8]
    tail = ranked[8:10]
    tail_str = " · ".join(f"{escape(k.upper())} {(v / total_bytes) * 100:.2f}%" for k, v in tail) or "ALL INDEXED"

    rx0, rw_full = 28.0, 824.0
    ribbon_segs = []
    cx_pos = rx0
    for idx, (name, bcount) in enumerate(top_8):
        color = theme_lang_color(theme_name, name, ctx["lang_colors_api"].get(name))
        seg_w = max(8.0, (bcount / total_bytes) * rw_full)
        if idx == len(top_8) - 1 or cx_pos + seg_w > rx0 + rw_full:
            seg_w = max(4.0, (rx0 + rw_full) - cx_pos)
        rx_a = ' rx="6"' if idx == 0 else ""
        ribbon_segs.append(f'<rect x="{cx_pos:.1f}" y="78" width="{seg_w:.1f}" height="12"{rx_a} fill="{color}"/>')
        cx_pos += seg_w

    tiles_svg = []
    col_xs = [28, 448]
    tile_w, tile_h = 404, 48
    for idx, (name, bcount) in enumerate(top_8):
        row, col = divmod(idx, 2)
        tx = col_xs[col]
        ty = 106 + row * 56
        pct = (bcount / total_bytes) * 100.0
        color = theme_lang_color(theme_name, name, ctx["lang_colors_api"].get(name))
        badge = LANG_BADGES.get(name, escape(name[:2].upper()))
        kb_or_mb = f"{bcount / (1024*1024):.2f} MB" if bcount >= 1024 * 1024 else f"{bcount / 1024:.0f} KB"
        rcnt = ctx["lang_repo_counts"].get(name, 0)
        rcnt_lbl = f"{rcnt}r · {kb_or_mb}"
        bar_w = max(14.0, (pct / 100.0) * (tile_w - 28))

        tiles_svg.append(f'''  <g>
    <rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="10" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>
    <rect x="{tx+14}" y="{ty+10}" width="34" height="22" rx="6" fill="{t['well']}" stroke="{color}" stroke-opacity="0.45"/>
    <text x="{tx+31}" y="{ty+25}" text-anchor="middle" class="mono" font-size="12" font-weight="700" fill="{color}">{badge}</text>
    <text x="{tx+58}" y="{ty+25.5}" class="sans" font-size="14.5" font-weight="700" fill="{t['text_hi']}">{escape(truncate_text(name, 17))}</text>
    <text x="{tx+316}" y="{ty+25}" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">{rcnt_lbl}</text>
    <text x="{tx+tile_w-14}" y="{ty+26}" text-anchor="end" class="sans" font-size="15" font-weight="800" fill="{color}">{pct:.1f}%</text>
    <rect x="{tx+14}" y="{ty+38}" width="{tile_w-28}" height="3.5" rx="1.75" fill="{t['border']}"/>
    <rect x="{tx+14}" y="{ty+38}" width="{bar_w:.1f}" height="3.5" rx="1.75" fill="{color}"/>
  </g>''')

    extra_defs = f'''
    <clipPath id="ribClip_{theme_name}">
      <rect x="28" y="78" width="824" height="12" rx="6"/>
    </clipPath>
    <linearGradient id="ribGlint_{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="{0.24 if theme_name == 'dark' else 0.36}"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>'''

    total_mb = total_bytes / (1024 * 1024)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Technology spectrum language breakdown for {escape(ctx['login'])}">
{card_shell(w, h, theme_name, "specBg", "84%", "18%", extra_defs)}
{card_header(w, "03", "TECHNOLOGY SPECTRUM", f"{ctx['owned_repo_count']} OWNED REPOS · {total_mb:.2f} MB", theme_name, t["cyan"], show_live=True)}

  <!-- Proportional Stacked Language Bar + Moving SMIL Specular Glint -->
  <rect x="28" y="78" width="824" height="12" rx="6" fill="{t['border']}"/>
  <g clip-path="url(#ribClip_{theme_name})">
    {"".join(ribbon_segs)}
    <rect x="-120" y="78" width="140" height="12" fill="url(#ribGlint_{theme_name})">
      <animate attributeName="x" values="-160;900" dur="9.5s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- 2x4 Byte Telemetry Matrix -->
{chr(10).join(tiles_svg)}

  <text x="28" y="338" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">BYTE-WEIGHTED SOURCE INDEX (PUBLIC REPOS)</text>
  <text x="852" y="338" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">TAIL: {tail_str}</text>
</svg>
'''
    write_svg("tech-spectrum.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 4. project-atlas.svg (04 // LIVE DATA-PACKET BUS HEADER RIBBON)
# ---------------------------------------------------------------------------
PROJECT_CARD_META = {
    "brain-byte": {
        "tag": "SOC AI · SECURITY",
        "accent_dark": "#F87171", "accent_light": "#DC2626",
        "desc": "AI SOC analyst co-pilot correlating firewall, server & cloud logs via React & spaCy NLP.",
        "motif": "soc",
    },
    "crowdsense-ai": {
        "tag": "CROWD TELEMETRY",
        "accent_dark": "#34D399", "accent_light": "#059669",
        "desc": "Real-time crowd intelligence with live density heatmaps, AI alerts & smart routing.",
        "motif": "heatmap",
    },
    "vote-route": {
        "tag": "CIVIC · ROUTING",
        "accent_dark": "#38BDF8", "accent_light": "#0284C7",
        "desc": "AI civic election dashboard turning ECI booth data into personalized voter roadmaps.",
        "motif": "route",
    },
    "ExamAce": {
        "tag": "EDTECH · OCR + AI",
        "accent_dark": "#818CF8", "accent_light": "#4F46E5",
        "desc": "Full-stack AI exam prep monorepo with Tesseract OCR, PDF parsing & study planning.",
        "motif": "ocr",
    },
    "pomodoro-focus": {
        "tag": "FOCUS · FULL STACK",
        "accent_dark": "#A78BFA", "accent_light": "#7C3AED",
        "desc": "Cloud-synced Pomodoro suite built with React, TypeScript, Express & Neon PostgreSQL.",
        "motif": "focus",
    },
    "moocfiJava": {
        "tag": "JAVA OOP · DSA",
        "accent_dark": "#FBBF24", "accent_light": "#D97706",
        "desc": "Complete University of Helsinki MOOC.fi Java Programming I & II OOP problem solutions.",
        "motif": "java",
    },
}


def build_project_atlas(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 134
    nodes_svg = []
    node_xs = [182, 304, 426, 548, 670, 792]
    for idx, (repo, nx) in enumerate(zip(ctx["pinned"][:6], node_xs)):
        rname = repo["name"]
        meta = PROJECT_CARD_META.get(rname, {})
        lcolor = meta.get(f"accent_{theme_name}") or theme_lang_color(theme_name, (repo.get("primaryLanguage") or {}).get("name"))
        nodes_svg.append(
            f'<circle cx="{nx}" cy="84" r="10.5" fill="{lcolor}" fill-opacity="0.14"/>'
            f'<circle cx="{nx}" cy="84" r="7" fill="{t["well"]}" stroke="{lcolor}" stroke-width="1.8"/>'
            f'<circle cx="{nx}" cy="84" r="2.6" fill="{t["text_hi"]}"/>'
            f'<text x="{nx}" y="112" text-anchor="middle" class="mono" font-size="12" font-weight="600" fill="{t["text_body"]}">{escape(truncate_text(rname, 15))}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Pinned project atlas summary ribbon">
{card_shell(w, h, theme_name, "atlasBg", "50%", "50%")}
{card_header(w, "04", "PINNED SYSTEMS ATLAS", f"{ctx['owned_stars']} OWNED STARS ({ctx['total_stars']} TOTAL) · {ctx['total_repos']} PUBLIC REPOS", theme_name, t["indigo"])}

  <!-- Subtle Data Bus & Single Slow Signal Packet -->
  <line x1="78" y1="84" x2="800" y2="84" stroke="{t['border']}" stroke-width="1.6"/>
  <line x1="124" y1="84" x2="792" y2="84" stroke="{t['cyan']}" stroke-opacity="0.28" stroke-width="1.2"/>
  <circle cy="84" r="3.4" fill="{t['emerald']}">
    <animate attributeName="cx" values="124;792" dur="7.5s" calcMode="spline" keySplines="0.4 0 0.2 1" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0;0.9;0.9;0" keyTimes="0;0.1;0.9;1" dur="7.5s" repeatCount="indefinite"/>
  </circle>
  <rect x="28" y="69" width="96" height="30" rx="8" fill="{t['chip']}" stroke="{t['cyan']}" stroke-opacity="0.45"/>
  {static_dot(43, 84, t["emerald"], 3.0)}
  <text x="54" y="88.5" class="mono" font-size="12" font-weight="700" fill="{t['text_hi']}">PINNED</text>
  {"".join(nodes_svg)}
</svg>
'''
    write_svg("project-atlas.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 4b. card-*.svg (6 CLICKABLE 49% CARDS WITH LIVE SMIL DOMAIN MOTIFS)
# ---------------------------------------------------------------------------
def _domain_motif_svg(motif, x, y, color, t):
    if motif == "soc":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
            f'<polyline points="{x+7},{y+26} {x+17},{y+18} {x+27},{y+22} {x+39},{y+10} {x+51},{y+14}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            + live_radar_dot(x + 39, y + 10, color, 2.5, "4.2s")
        )
    if motif == "heatmap":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
            f'<circle cx="{x+20}" cy="{y+19}" r="6" fill="{color}" fill-opacity="0.28">'
            f'<animate attributeName="r" values="5;12;5" dur="5.2s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
            f'<animate attributeName="fill-opacity" values="0.34;0.06;0.34" dur="5.2s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
            f'</circle>'
            f'<circle cx="{x+20}" cy="{y+19}" r="4.5" fill="{color}"/>'
            f'<circle cx="{x+41}" cy="{y+15}" r="7" fill="{color}" fill-opacity="0.32"/>'
            f'<circle cx="{x+41}" cy="{y+15}" r="3" fill="{t["text_hi"]}"/>'
        )
    if motif == "route":
        p_d = f"M{x+11} {y+26} Q{x+29} {y+8} {x+47} {y+14}"
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
            f'<path d="{p_d}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="3 3">'
            f'<animate attributeName="stroke-dashoffset" from="0" to="-12" dur="4.2s" repeatCount="indefinite"/>'
            f'</path>'
            f'<circle cx="{x+11}" cy="{y+26}" r="3.2" fill="{t["text_hi"]}"/>'
            f'<circle cx="{x+47}" cy="{y+14}" r="3.2" fill="{color}"/>'
            f'<circle r="2.8" fill="{color}"><animateMotion path="{p_d}" dur="5.5s" repeatCount="indefinite"/></circle>'
        )
    if motif == "ocr":
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
            f'<line x1="{x+10}" y1="{y+11}" x2="{x+42}" y2="{y+11}" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<line x1="{x+10}" y1="{y+18}" x2="{x+48}" y2="{y+18}" stroke="{t["text_mid"]}" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="{x+10}" y1="{y+25}" x2="{x+34}" y2="{y+25}" stroke="{color}" stroke-opacity="0.65" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="{x+7}" x2="{x+51}" y1="{y+8}" y2="{y+8}" stroke="{color}" stroke-width="1.5" stroke-opacity="0.85">'
            f'<animate attributeName="y1" values="{y+7};{y+28};{y+7}" dur="4.8s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
            f'<animate attributeName="y2" values="{y+7};{y+28};{y+7}" dur="4.8s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
            f'</line>'
        )
    if motif == "focus":
        cx_f, cy_f = x + 29, y + 18
        return (
            f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
            f'<circle cx="{cx_f}" cy="{cy_f}" r="11" fill="none" stroke="{t["border"]}" stroke-width="3"/>'
            f'<path d="M{cx_f} {cy_f-11} A11 11 0 1 1 {cx_f-10} {cy_f+5}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round">'
            f'<animateTransform attributeName="transform" type="rotate" from="0 {cx_f} {cy_f}" to="360 {cx_f} {cy_f}" dur="11s" repeatCount="indefinite"/>'
            f'</path>'
        )
    return (
        f'<rect x="{x}" y="{y}" width="58" height="36" rx="7" fill="{t["well"]}" stroke="{t["border"]}"/>'
        f'<rect x="{x+22}" y="{y+7}" width="14" height="7" rx="2" fill="{color}"/>'
        f'<line x1="{x+29}" y1="{y+14}" x2="{x+29}" y2="{y+21}" stroke="{t["text_muted"]}" stroke-width="1.4"/>'
        f'<line x1="{x+15}" y1="{y+21}" x2="{x+43}" y2="{y+21}" stroke="{t["text_muted"]}" stroke-width="1.4"/>'
        f'<rect x="{x+9}" y="{y+22}" width="12" height="7" rx="2" fill="{color}"><animate attributeName="opacity" values="0.65;1;0.65" dur="4.5s" repeatCount="indefinite"/></rect>'
        f'<rect x="{x+37}" y="{y+22}" width="12" height="7" rx="2" fill="{color}"><animate attributeName="opacity" values="1;0.65;1" dur="4.5s" repeatCount="indefinite"/></rect>'
    )


def build_project_cards(ctx, theme_name="dark"):
    t = THEMES[theme_name]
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
        accent = meta.get(f"accent_{theme_name}") or theme_lang_color(theme_name, lang_name, plang.get("color"))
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
            lcol = theme_lang_color(theme_name, lname, edge["node"].get("color"))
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
                f'<text x="{lx + 12}" y="187" class="mono" font-size="12" font-weight="600" fill="{t["text_body"]}">{escape(short_l)} <tspan fill="{t["text_mid"]}">{pct:.0f}%</tspan></text>'
            )
            lx += max(72, len(short_l) * 8 + 52)

        pushed_at = repo.get("pushedAt") or ""
        upd_lbl = ""
        if pushed_at:
            try:
                upd_lbl = datetime.strptime(pushed_at[:10], "%Y-%m-%d").strftime("%b %Y").upper()
            except Exception:
                upd_lbl = ""

        d2_svg = f'<text x="22" y="135" class="sans" font-size="13.5" fill="{t["text_mid"]}">{escape(d2)}</text>' if d2 else ""
        star_col = t["amber"] if stars > 0 else t["text_mid"]
        motif_svg = _domain_motif_svg(motif, 352, 54, accent, t)

        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(rname)} spotlight card">
  <defs>
    <linearGradient id="cbg{idx}_{theme_name}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg_a']}"/>
      <stop offset="100%" stop-color="{t['bg_c']}"/>
    </linearGradient>
    <radialGradient id="cglow{idx}_{theme_name}" cx="15%" cy="12%" r="60%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="{0.14 if theme_name == 'dark' else 0.08}"/>
      <stop offset="100%" stop-color="{t['bg_b']}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <style>
    .sans {{ font-family: {FONT_SANS}; letter-spacing: 0.01em; }}
    .mono {{ font-family: {FONT_MONO}; letter-spacing: 0.02em; }}
  </style>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="url(#cbg{idx}_{theme_name})" stroke="{t['border']}" stroke-width="1.2"/>
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="13" fill="url(#cglow{idx}_{theme_name})"/>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="14" fill="none" stroke="{accent}" stroke-opacity="0.28" stroke-width="1"/>
  <rect x="22" y="1" width="68" height="3" rx="1.5" fill="{accent}" fill-opacity="0.9"/>

  <!-- Category Pill & Metrics -->
  <rect x="22" y="20" width="{max(118, len(tag_lbl)*8 + 20)}" height="24" rx="6" fill="{t['chip']}" stroke="{accent}" stroke-opacity="0.45"/>
  <text x="32" y="36.5" class="mono" font-size="12" font-weight="700" fill="{accent}">{escape(tag_lbl)}</text>
  <text x="410" y="36.5" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="{star_col}">★ {stars}  <tspan fill="{t['text_mid']}">⑂ {forks}  <tspan fill="{accent}">↗</tspan></tspan></text>

  <!-- Repo Title + Animated Domain Micro-Diagram -->
  <text x="22" y="80" class="sans" font-size="22" font-weight="800" fill="{t['text_hi']}">{escape(rname)}</text>
  {motif_svg}

  <!-- Complete Brief Description -->
  <text x="22" y="114" class="sans" font-size="13.5" fill="{t['text_body']}">{escape(d1)}</text>
  {d2_svg}

  <!-- Language Proportion Bar & Footer -->
  <rect x="22" y="158" width="{bar_w}" height="4" rx="2" fill="{t['border']}"/>
  {"".join(bar_segs)}
  {"".join(leg_svg)}
  <text x="410" y="187" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">{escape(upd_lbl)}</text>
</svg>
'''
        fname = f"card-{idx}.svg"
        write_svg(fname, svg, subdir=theme_name)
        card_files.append((fname, repo["url"], rname, brief))
    return card_files


# ---------------------------------------------------------------------------
# 5. cloud-credentials.svg (05 // CLOUD & CREDENTIALS BENTO)
# ---------------------------------------------------------------------------
def build_cloud_credentials(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 456
    programs = [
        (t["amber"], "CAPGEMINI · IN PROGRESS", "AWS Cloud Computing", "IAM, EC2, S3, VPC, Lambda &amp; RDS", True),
        (t["cyan"], "ANUDIP FOUNDATION", "DeepTech Java Training", "Java, OOP, DSA, SQL, JDBC &amp; JUnit", False),
        (t["emerald"], "UNIV. OF HELSINKI", "Java Programming I &amp; II", "MOOC.fi OOP &amp; problem solving", False),
        (t["indigo"], "HACKATHONS · SPRINTS", "End-to-End Shipped Apps", "CrowdSense, VoteRoute, BrainByte", False),
    ]
    left_cards = []
    for i, (col, tag, title, desc, is_live) in enumerate(programs):
        py = 82 + i * 88
        pulse = live_radar_dot(344, py + 20, col, 3.0, "3.8s") if is_live else ""
        left_cards.append(
            f'<rect x="28" y="{py}" width="340" height="78" rx="11" fill="{t["panel"]}" fill-opacity="{t["panel_op"]}" stroke="{t["border"]}"/>'
            f'<rect x="28" y="{py+14}" width="3.5" height="50" rx="1.75" fill="{col}"/>'
            f'{pulse}'
            f'<text x="44" y="{py+24}" class="mono" font-size="12" font-weight="700" fill="{col}">{tag}</text>'
            f'<text x="44" y="{py+46}" class="sans" font-size="15.5" font-weight="800" fill="{t["text_hi"]}">{title}</text>'
            f'<text x="44" y="{py+65}" class="sans" font-size="12.5" fill="{t["text_mid"]}">{desc}</text>'
        )

    aws_rows = [
        (t["amber"], "IAM", "Identity &amp; Security", "Roles, least-privilege policies, MFA", "firestore.rules, JWT auth, Helmet"),
        (t["cyan"], "EC2 · LAMBDA", "Compute &amp; Serverless", "EC2 lifecycle, AMIs, event Lambda", "Multi-stage Docker, Cloud Functions"),
        (t["indigo"], "S3 · CF · RDS", "Storage, CDN &amp; Data", "S3 policies, CloudFront OAC, RDS", "Neon Postgres, Redis 7, MySQL JDBC"),
        (t["emerald"], "VPC · CW", "Networking &amp; Ops", "Subnets, IGW/NAT, CloudWatch logs", "Compose networks, Pino, GH Actions"),
    ]
    right_cards = []
    for i, (col, badge, domain, train, built) in enumerate(aws_rows):
        py = 82 + i * 88
        right_cards.append(
            f'<rect x="382" y="{py}" width="470" height="78" rx="11" fill="{t["panel"]}" fill-opacity="{t["panel_op"]}" stroke="{t["border"]}"/>'
            f'<rect x="396" y="{py+10}" width="102" height="22" rx="6" fill="{t["well"]}" stroke="{col}" stroke-opacity="0.48"/>'
            f'<text x="447" y="{py+25}" text-anchor="middle" class="mono" font-size="12" font-weight="700" fill="{col}">{badge}</text>'
            f'<text x="510" y="{py+25}" class="sans" font-size="15" font-weight="700" fill="{t["text_hi"]}">{domain}</text>'
            f'<text x="396" y="{py+48}" class="mono" font-size="12" fill="{t["text_mid"]}"><tspan fill="{t["text_muted"]}">TRAIN:</tspan> {train}</text>'
            f'<text x="396" y="{py+67}" class="mono" font-size="12" fill="{t["text_body"]}"><tspan fill="{t["emerald"]}">BUILT:</tspan> {built}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Cloud and Credentials summary for {escape(ctx['login'])}">
{card_shell(w, h, theme_name, "cloudBg", "76%", "28%")}
{card_header(w, "05", "CLOUD & CREDENTIALS", "CAPGEMINI AWS · ANUDIP · MOOC.FI", theme_name, t["amber"])}

  <!-- Left: Verified Programs & Training -->
{chr(10).join(left_cards)}

  <!-- Right: Capgemini AWS Training vs Hands-On Engineering -->
{chr(10).join(right_cards)}
</svg>
'''
    write_svg("cloud-credentials.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 6. contribution-city.svg (06 // UNIFIED 3D SKYLINE + 52-WEEK MATRIX)
# ---------------------------------------------------------------------------
def build_contribution_city(ctx, theme_name="dark"):
    t = THEMES[theme_name]
    w, h = 880, 534
    origin_x, origin_y = 378.0, 126.0
    tw, th = 8.0, 4.0
    is_light = theme_name == "light"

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
    edge_dark = t["iso_edge"]
    edge_light = t["iso_top_stroke"]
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
                f'<polygon points="{pts}" fill="{t["iso_zero"]}" fill-opacity="0.92" stroke="{t["iso_zero_stroke"]}" stroke-width="0.65"/>'
            )
        else:
            bh = 7.0 + ((cnt ** 0.72) / scale_denom) * max_tower_px
            ratio = cnt / peak_count
            is_peak = ratio >= 0.45
            if is_peak:
                c_top, c_left, c_right = t["iso_hi"]
            elif ratio >= 0.18:
                c_top, c_left, c_right = t["iso_mid"]
            else:
                c_top, c_left, c_right = t["iso_low"]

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
            if is_peak and cnt == peak_count:
                peak_idx += 1
                iso_polys.append(
                    f'<g>'
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="{edge_dark}" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="{edge_dark}" stroke-opacity="0.45" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="{edge_light}" stroke-opacity="0.55" stroke-width="0.45"/>'
                    f'<animate attributeName="opacity" values="0.82;1;0.82" dur="4.8s" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" repeatCount="indefinite"/>'
                    f'</g>'
                )
            else:
                iso_polys.append(
                    f'<polygon points="{left_face}" fill="{c_left}" stroke="{edge_dark}" stroke-opacity="0.42" stroke-width="0.45"/>'
                    f'<polygon points="{right_face}" fill="{c_right}" stroke="{edge_dark}" stroke-opacity="0.42" stroke-width="0.45"/>'
                    f'<polygon points="{top_face}" fill="{c_top}" stroke="{edge_light}" stroke-opacity="0.35" stroke-width="0.45"/>'
                )

    hm_x, hm_y = 86, 392
    hm_cell, hm_gap = 11.4, 3.0
    hm_pitch = hm_cell + hm_gap
    level_colors = {
        "NONE": t["hm_none"],
        "FIRST_QUARTILE": t["hm_1"],
        "SECOND_QUARTILE": t["hm_2"],
        "THIRD_QUARTILE": t["hm_3"],
        "FOURTH_QUARTILE": t["hm_4"],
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
            month_labels.append(
                f'<text x="{mx:.1f}" y="381" class="mono" font-size="12" font-weight="600" fill="{t["text_mid"]}">{m_abbr}</text>'
            )
            last_month = m_abbr

    hm_cells = []
    q4_idx = 0
    for c_idx, week in enumerate(ctx["weeks"]):
        for r_idx, day in enumerate(week["contributionDays"]):
            cx_p = hm_x + c_idx * hm_pitch
            cy_p = hm_y + r_idx * hm_pitch
            lv = day["contributionLevel"]
            fill = level_colors.get(lv, t["hm_none"])
            stroke_attr = f' stroke="{t["border"]}" stroke-width="0.7"' if lv == "NONE" else ""
            hm_cells.append(
                f'<rect x="{cx_p:.1f}" y="{cy_p:.1f}" width="{hm_cell}" height="{hm_cell}" rx="2.5" fill="{fill}"{stroke_attr}/>'
            )

    density = (ctx["active_days"] / max(1, ctx["total_days"])) * 100.0
    horizon_op = "0.09" if is_light else "0.14"
    extra_defs = f'''
    <radialGradient id="cityHorizon_{theme_name}" cx="68%" cy="38%" r="45%">
      <stop offset="0%" stop-color="{t['cyan']}" stop-opacity="{horizon_op}"/>
      <stop offset="55%" stop-color="{t['indigo']}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="{t['bg_a']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bigNumGrad_{theme_name}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['text_hi']}"/>
      <stop offset="55%" stop-color="{t['cyan']}"/>
      <stop offset="100%" stop-color="{t['indigo']}"/>
    </linearGradient>'''

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Unified 3D Contribution City and 52-week heatmap for {escape(ctx['login'])}">
{card_shell(w, h, theme_name, "cityBg", "66%", "38%", extra_defs)}
  <rect x="1.5" y="1.5" width="{w-3}" height="{h-3}" rx="15" fill="url(#cityHorizon_{theme_name})"/>
{card_header(w, "06", "CONTRIBUTION CITY & 52W MATRIX", f"{escape(ctx['date_range_label'])} · LIVE TELEMETRY", theme_name=theme_name, accent=t["cyan"], show_live=True)}

  <!-- Left Telemetry Panel -->
  <rect x="28" y="80" width="258" height="256" rx="12" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="46" y="108" class="mono" font-size="12" font-weight="700" fill="{t['cyan']}">ANNUAL OUTPUT</text>
  <text x="46" y="156" class="sans" font-size="46" font-weight="800" fill="url(#bigNumGrad_{theme_name})">{ctx['total_contributions']}</text>
  <text x="46" y="178" class="sans" font-size="13" font-weight="500" fill="{t['text_mid']}">contributions in 52 weeks</text>

  <line x1="46" y1="194" x2="268" y2="194" stroke="{t['border']}" stroke-width="1"/>

  <text x="46" y="218" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">ACTIVE DAYS</text>
  <text x="268" y="218" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="{t['text_hi']}">{ctx['active_days']} ({density:.1f}%)</text>

  <text x="46" y="244" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">BUSIEST DAY</text>
  <text x="268" y="244" text-anchor="end" class="mono" font-size="13" font-weight="700" fill="{t['amber']}">{ctx['peak_day']['contributionCount']} / day</text>

  <text x="46" y="270" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">PEAK DATE</text>
  <text x="268" y="270" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="{t['text_hi']}">{ctx['peak_day']['date']}</text>

  <text x="46" y="296" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">STREAKS</text>
  <text x="268" y="296" text-anchor="end" class="mono" font-size="12.5" font-weight="600" fill="{t['emerald']}">{ctx['cur_streak']}d cur · {ctx['best_streak']}d max</text>

  <text x="46" y="322" class="mono" font-size="12" font-weight="700" fill="{t['emerald']}">@{escape(ctx['login'])}</text>
  <text x="268" y="322" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">{len(ctx['weeks'])}w × 7d</text>

  <!-- 3D Isometric Skyline -->
  <g>
    {"".join(iso_polys)}
  </g>

  <!-- Bottom Unified 52-Week Heatmap Panel -->
  <rect x="28" y="352" width="824" height="156" rx="12" fill="{t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['border']}" stroke-width="1"/>
  {"".join(month_labels)}
  <text x="44" y="{hm_y + 1*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">Mon</text>
  <text x="44" y="{hm_y + 3*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">Wed</text>
  <text x="44" y="{hm_y + 5*hm_pitch + 9:.1f}" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">Fri</text>
  <g>
    {"".join(hm_cells)}
  </g>
  <text x="44" y="499" class="mono" font-size="12" font-weight="600" fill="{t['text_muted']}">52-WEEK CONTRIBUTION DENSITY</text>
  <text x="720" y="499" text-anchor="end" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">LESS</text>
  <rect x="728" y="489" width="11" height="11" rx="2.5" fill="{t['hm_none']}" stroke="{t['border']}"/>
  <rect x="743" y="489" width="11" height="11" rx="2.5" fill="{t['hm_1']}"/>
  <rect x="758" y="489" width="11" height="11" rx="2.5" fill="{t['hm_2']}"/>
  <rect x="773" y="489" width="11" height="11" rx="2.5" fill="{t['hm_3']}"/>
  <rect x="788" y="489" width="11" height="11" rx="2.5" fill="{t['hm_4']}"/>
  <text x="807" y="499" class="mono" font-size="12" font-weight="600" fill="{t['text_mid']}">MORE</text>
</svg>
'''
    write_svg("contribution-city.svg", svg, subdir=theme_name)


# ---------------------------------------------------------------------------
# 7. README.md (ADAPTIVE LIGHT + DARK EDITORIAL BENTO — ZERO DUPLICATION)
# ---------------------------------------------------------------------------
def _pic_svg(filename, alt, width="100%"):
    return (
        f'<picture>'
        f'<source media="(prefers-color-scheme: light)" srcset="./assets/light/{filename}" />'
        f'<source media="(prefers-color-scheme: dark)" srcset="./assets/dark/{filename}" />'
        f'<img src="./assets/dark/{filename}" width="{width}" alt="{alt}" />'
        f'</picture>'
    )


def _pic_url(light_url, dark_url, alt, extra_attrs=""):
    attr_str = f"{extra_attrs.strip()} " if extra_attrs.strip() else ""
    return (
        f'<picture>'
        f'<source media="(prefers-color-scheme: light)" srcset="{light_url}" />'
        f'<source media="(prefers-color-scheme: dark)" srcset="{dark_url}" />'
        f'<img src="{dark_url}" {attr_str}alt="{alt}" />'
        f'</picture>'
    )


def build_readme(ctx, card_files):
    peak_dt = datetime.strptime(ctx["peak_day"]["date"], "%Y-%m-%d").strftime("%b %d, %Y")
    ist_enc = urllib.parse.quote(ctx["ist_time"], safe="")
    utc_enc = urllib.parse.quote(f"{ctx['utc_time']} · {ctx['est_time']}", safe="")

    up_close_rows = []
    for i in range(0, len(card_files), 2):
        pair = card_files[i : i + 2]
        links = " ".join(
            f'<a href="{url}">{_pic_svg(fname, f"{escape(name)}: {escape(desc)}", width="49%")}</a>'
            for fname, url, name, desc in pair
        )
        up_close_rows.append(links)
    up_close_html = "\n  <br />\n  ".join(up_close_rows)

    views_pic = _pic_url(
        f"https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&amp;left_text=PROFILE%20VIEWS&amp;left_color=F1F5F9&amp;right_color=0284C7&amp;logo=github&amp;height=36&amp;radius=4",
        f"https://visitor-badge.laobi.icu/badge?page_id={ctx['login']}.gh_profile&amp;left_text=PROFILE%20VIEWS&amp;left_color=0F172A&amp;right_color=0284C7&amp;logo=github&amp;height=36&amp;radius=4",
        "Profile Views",
    )
    ist_pic = _pic_url(
        f"https://img.shields.io/badge/INDIA%20(IST)-{ist_enc}-0284C7?style=for-the-badge&amp;labelColor=F1F5F9&amp;color=0284C7",
        f"https://img.shields.io/badge/INDIA%20(IST)-{ist_enc}-38BDF8?style=for-the-badge&amp;labelColor=0F172A&amp;color=0284C7",
        "Indian Standard Time",
    )
    utc_pic = _pic_url(
        f"https://img.shields.io/badge/INTL%20TIME-{utc_enc}-4F46E5?style=for-the-badge&amp;labelColor=F1F5F9&amp;color=4F46E5",
        f"https://img.shields.io/badge/INTL%20TIME-{utc_enc}-818CF8?style=for-the-badge&amp;labelColor=0F172A&amp;color=4F46E5",
        "International Time",
    )

    nextjs_pic = _pic_url(
        "https://skillicons.dev/icons?i=nextjs&amp;theme=light",
        "https://skillicons.dev/icons?i=nextjs&amp;theme=dark",
        "Next.js",
        'width="36" height="36" title="Next.js"',
    )
    express_pic = _pic_url(
        "https://cdn.simpleicons.org/express/0F172A",
        "https://cdn.simpleicons.org/express/F8FAFC",
        "Express",
        'width="34" height="34" title="Express"',
    )
    fastify_pic = _pic_url(
        "https://cdn.simpleicons.org/fastify/0F172A",
        "https://cdn.simpleicons.org/fastify/F8FAFC",
        "Fastify",
        'width="34" height="34" title="Fastify"',
    )
    aws_pic = _pic_url(
        "https://skillicons.dev/icons?i=aws&amp;theme=light",
        "https://skillicons.dev/icons?i=aws&amp;theme=dark",
        "AWS Cloud",
        'width="36" height="36" title="AWS Cloud"',
    )

    portfolio_pic = _pic_url(
        "https://img.shields.io/badge/Portfolio-E2E8F0?style=for-the-badge&amp;logo=vercel&amp;logoColor=0284C7",
        "https://img.shields.io/badge/Portfolio-0F172A?style=for-the-badge&amp;logo=vercel&amp;logoColor=38BDF8",
        "Portfolio",
    )
    linkedin_pic = _pic_url(
        "https://img.shields.io/badge/LinkedIn-E2E8F0?style=for-the-badge&amp;logo=linkedin&amp;logoColor=4F46E5",
        "https://img.shields.io/badge/LinkedIn-0F172A?style=for-the-badge&amp;logo=linkedin&amp;logoColor=818CF8",
        "LinkedIn",
    )
    email_pic = _pic_url(
        "https://img.shields.io/badge/Email-E2E8F0?style=for-the-badge&amp;logo=gmail&amp;logoColor=059669",
        "https://img.shields.io/badge/Email-0F172A?style=for-the-badge&amp;logo=gmail&amp;logoColor=34D399",
        "Email",
    )

    readme = f'''<p align="center">
  {views_pic}
  &nbsp;&nbsp;
  {ist_pic}
  &nbsp;&nbsp;
  {utc_pic}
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
  {_pic_svg("hero-identity.svg", f"{escape(ctx['name'])} (@{escape(ctx['login'])}) — Live GitHub Profile Identity")}
</p>

<br />

<a id="about"></a>
<p align="center">
  {_pic_svg("about-bento.svg", "About Shivansh Mishra — Engineering DNA &amp; Stack Spec")}
</p>

<br />

<a id="stack"></a>
<h2>Tech Stack</h2>

<p align="center">
  {_pic_svg("tech-spectrum.svg", "Technology Spectrum — Live Byte-Weighted Language Telemetry")}
</p>

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg" width="36" height="36" alt="Java" title="Java" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/typescript/typescript-original.svg" width="36" height="36" alt="TypeScript" title="TypeScript" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/javascript/javascript-original.svg" width="36" height="36" alt="JavaScript" title="JavaScript" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/python/python-original.svg" width="36" height="36" alt="Python" title="Python" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/kotlin/kotlin-original.svg" width="36" height="36" alt="Kotlin" title="Kotlin" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/react/react-original.svg" width="36" height="36" alt="React" title="React" /> &nbsp;
  {nextjs_pic} &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/tailwindcss/tailwindcss-original.svg" width="36" height="36" alt="Tailwind CSS" title="Tailwind CSS" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/nodejs/nodejs-original.svg" width="36" height="36" alt="Node.js" title="Node.js" /> &nbsp;
  {express_pic} &nbsp;
  {fastify_pic} &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/postgresql/postgresql-original.svg" width="36" height="36" alt="PostgreSQL" title="PostgreSQL" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mysql/mysql-original.svg" width="36" height="36" alt="MySQL" title="MySQL" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/mongodb/mongodb-original.svg" width="36" height="36" alt="MongoDB" title="MongoDB" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/redis/redis-original.svg" width="36" height="36" alt="Redis" title="Redis" /> &nbsp;
  {aws_pic} &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/docker/docker-original.svg" width="36" height="36" alt="Docker" title="Docker" /> &nbsp;
  <img src="https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/linux/linux-original.svg" width="36" height="36" alt="Linux" title="Linux" />
</p>

<br />

<a id="projects"></a>
<h2>Featured Projects</h2>

<p align="center">
  {_pic_svg("project-atlas.svg", "Pinned Systems Atlas Summary")}
</p>

<p align="center">
  {up_close_html}
</p>

<details>
<summary><strong>Live Demos &amp; Additional Public Systems</strong></summary>
<br />

- <a href="https://github.com/sirshivansh/FitPal"><strong>FitPal</strong></a> — Offline-first Android fitness &amp; AI nutrition app showcase (privacy-focused UI, adaptive macros, barcode scanning).
- <a href="https://github.com/sirshivansh/crowdsense-ai"><strong>crowdsense-ai</strong></a> (<a href="https://crowdsense-ai-e3jr.onrender.com/">Live Demo ↗</a>) — Real-time crowd intelligence platform with density heatmaps &amp; smart routing.
- <a href="https://github.com/sirshivansh/vote-route"><strong>vote-route</strong></a> (<a href="https://vote-route.onrender.com/">Live Demo ↗</a>) — AI civic election dashboard built with TanStack Start, React 19 &amp; Gemini 2.0 Flash.
- <a href="https://github.com/sirshivansh/dialogpt-chatbot"><strong>dialogpt-chatbot</strong></a> (<a href="https://ai-chatbot-groq-gemini.onrender.com">Live Demo ↗</a>) — Fast multi-turn AI chatbot with Gradio UI powered by Groq (<code>openai/gpt-oss-120b</code>) &amp; Gemini 2.0 Flash.
- <a href="https://github.com/sirshivansh/footprint-lens"><strong>footprint-lens</strong></a> (<a href="https://footprint-lens.vercel.app">Live Demo ↗</a>) — Personal carbon intelligence platform (<code>Next.js</code> · <code>TypeScript</code> · <code>Drizzle ORM</code>).
- <a href="https://github.com/sirshivansh/pomodoro-focus"><strong>pomodoro-focus</strong></a> (<a href="https://pomodoro-focus.onrender.com">Live Demo ↗</a>) — Cloud-synced Pomodoro focus suite (<code>React</code> · <code>TypeScript</code> · <code>Neon PostgreSQL</code>).
- <a href="https://github.com/sirshivansh/payrecover-ai"><strong>payrecover-ai</strong></a> — AI-assisted failed-payment recovery monorepo (<code>Fastify</code> · <code>React</code> · <code>PostgreSQL 16</code> · <code>Redis 7</code> · <code>Docker</code>).
- <a href="https://github.com/sirshivansh/smart_library_system"><strong>smart_library_system</strong></a> — Java 11 MVC/DAO library management system backed by <code>MySQL</code>, <code>JDBC</code>, and <code>JUnit 4</code>.
- <a href="https://github.com/sirshivansh/TwogetherApp"><strong>TwogetherApp</strong></a> — Offline-first native Android app built with <code>Kotlin</code>, <code>Jetpack Compose Material 3</code>, and <code>Cloud Firestore</code>.
- <a href="https://github.com/sirshivansh/AuraHealth-AI"><strong>AuraHealth-AI</strong></a> (<a href="https://aurahealth-ai-jr6w.onrender.com/">Live Demo ↗</a>) — AI symptom checker &amp; wellness platform powered by Groq Llama 3.1.

</details>

<br />

<a id="cloud"></a>
<p align="center">
  {_pic_svg("cloud-credentials.svg", "Cloud &amp; Credentials — Capgemini AWS, Anudip DeepTech Java, MOOC.fi")}
</p>

<p align="center">
  <sub>Highlights: <a href="https://github.com/sirshivansh/FitPal"><code>FitPal</code></a> · <a href="https://github.com/sirshivansh/smart_library_system"><code>smart_library_system</code></a> · <a href="https://github.com/sirshivansh/moocfiJava"><code>moocfiJava</code></a> · <a href="https://github.com/sirshivansh/footprint-lens"><code>footprint-lens</code></a> · <a href="https://github.com/sirshivansh/dialogpt-chatbot"><code>dialogpt-chatbot</code></a> · <a href="https://github.com/sirshivansh/AuraHealth-AI"><code>AuraHealth-AI</code></a></sub>
</p>

<br />

<a id="activity"></a>
<h2>Activity &amp; Momentum</h2>

<p align="center">
  {_pic_svg("contribution-city.svg", f"Unified 3D Isometric Contribution Skyline &amp; 52-Week Heatmap for @{escape(ctx['login'])}")}
</p>

<p align="center">
  <sub>Trailing {len(ctx['weeks'])} weeks: <code>{ctx['total_contributions']}</code> contributions · <code>{ctx['active_days']}</code> active days · peak <code>{ctx['peak_day']['contributionCount']}</code> on {peak_dt}.</sub>
</p>

<br />

<p align="center">
  <a href="https://personal-portfolio-shivansh.vercel.app">{portfolio_pic}</a>
  &nbsp;
  <a href="https://www.linkedin.com/in/shivanshconnection/">{linkedin_pic}</a>
  &nbsp;
  <a href="mailto:shivanshconnection@gmail.com">{email_pic}</a>
  <br /><br />
  <sub><code>{ctx['location']}</code> &nbsp;·&nbsp; <code>Latest Activity: {ctx['last_active_date']}</code> &nbsp;·&nbsp; <code>Synced: {ctx['ist_time']} | {ctx['utc_time']}</code></sub>
</p>
'''
    with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(f"Wrote {README_PATH} ({len(readme)} bytes)")


def main():
    ctx = fetch_live_github_data()
    card_files = None
    for theme_name in ("dark", "light"):
        build_hero(ctx, theme_name)
        build_about_bento(ctx, theme_name)
        build_tech_spectrum(ctx, theme_name)
        build_project_atlas(ctx, theme_name)
        cards = build_project_cards(ctx, theme_name)
        if card_files is None:
            card_files = cards
        build_cloud_credentials(ctx, theme_name)
        build_contribution_city(ctx, theme_name)
    build_readme(ctx, card_files)


if __name__ == "__main__":
    main()
