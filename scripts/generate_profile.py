#!/usr/bin/env python3
"""根据 config.toml 和 GitHub 数据生成主页终端卡片 assets/terminal-{dark,light}.svg。

只用标准库（Python 3.11+）。令牌取 PROFILE_TOKEN，其次 GITHUB_TOKEN。
输出里不包含任何仓库名，私有仓库只参与汇总数字。
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.toml"
ASSETS = ROOT / "assets"

W = 900
H = 786
FONT = "'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,'PingFang SC','Microsoft YaHei',monospace"

THEMES = {
    "dark": {
        "base": "#1c1a17", "mantle": "#171512", "surface0": "#2a2722", "surface1": "#3a362f",
        "overlay": "#7d7468", "subtext": "#b3a999", "text": "#ede4d3",
        "kinako": "#e0b872", "matcha": "#a3c46c", "sakura": "#f2a7b5", "azuki": "#d9837a",
        "sky": "#8fbcd4", "lavender": "#b9a6e0", "peach": "#f0a46e",
        "heat": ["#2a2722", "#3c4a2b", "#5a7a38", "#82a84e", "#b5d36b"],
        "shadow": "#000000",
    },
    "light": {
        "base": "#fbf7ef", "mantle": "#f3ecdf", "surface0": "#ece4d4", "surface1": "#d9cdb8",
        "overlay": "#9a8f7f", "subtext": "#6b6152", "text": "#3b342b",
        "kinako": "#a8772f", "matcha": "#5f8a2e", "sakura": "#c4566f", "azuki": "#a2483f",
        "sky": "#3d7fa3", "lavender": "#7a5fb8", "peach": "#c76a2a",
        "heat": ["#ebe3d2", "#cfe0a8", "#a9c97a", "#7fa84f", "#557d34"],
        "shadow": "#5a4a30",
    },
}

ACCENTS = ["kinako", "matcha", "sky", "lavender", "sakura", "peach"]
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def graphql(token: str, query: str, variables: dict | None = None) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "kinako-profile"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch(cfg: dict, token: str) -> dict:
    login = cfg["github"]["username"]
    base = graphql(token, """
      query($login: String!) {
        user(login: $login) {
          createdAt
          contributionsCollection {
            contributionCalendar {
              totalContributions
              weeks { contributionDays { date contributionCount contributionLevel } }
            }
          }
        }
      }""", {"login": login})["user"]

    created = dt.datetime.fromisoformat(base["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    parts = []
    for year in range(created.year, now.year + 1):
        start = max(created, dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc))
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        parts.append(
            f'y{year}: contributionsCollection(from: "{start:%Y-%m-%dT%H:%M:%SZ}", to: "{end:%Y-%m-%dT%H:%M:%SZ}") '
            "{ contributionCalendar { weeks { contributionDays { date contributionCount } } } }"
        )
    years = graphql(token, f'query($login: String!) {{ user(login: $login) {{ {" ".join(parts)} }} }}', {"login": login})["user"]
    daily: dict[str, int] = {}
    for coll in years.values():
        for week in coll["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                daily[day["date"]] = day["contributionCount"]

    privacy = "" if cfg["github"].get("include_private_languages") else ", privacy: PUBLIC"
    lang_bytes: dict[str, int] = {}
    cursor = None
    while True:
        page = graphql(token, f"""
          query($login: String!, $cursor: String) {{
            user(login: $login) {{
              repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false{privacy}) {{
                pageInfo {{ hasNextPage endCursor }}
                nodes {{ languages(first: 20) {{ edges {{ size node {{ name }} }} }} }}
              }}
            }}
          }}""", {"login": login, "cursor": cursor})["user"]["repositories"]
        for repo in page["nodes"]:
            for edge in repo["languages"]["edges"]:
                lang_bytes[edge["node"]["name"]] = lang_bytes.get(edge["node"]["name"], 0) + edge["size"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    calendar = base["contributionsCollection"]["contributionCalendar"]
    return {"created": created, "now": now, "calendar": calendar, "daily": daily, "languages": lang_bytes}


def summarize(data: dict) -> dict:
    daily = data["daily"]
    dates = sorted(daily)
    longest = run = 0
    prev = None
    for d in dates:
        day = dt.date.fromisoformat(d)
        if daily[d] > 0:
            run = run + 1 if prev is not None and (day - prev).days == 1 and daily[prev.isoformat()] > 0 else 1
            longest = max(longest, run)
        prev = day

    current = 0
    if dates:
        day = dt.date.fromisoformat(dates[-1])
        if daily[day.isoformat()] == 0:
            day -= dt.timedelta(days=1)
        while daily.get(day.isoformat(), 0) > 0:
            current += 1
            day -= dt.timedelta(days=1)

    year_days = [d for w in data["calendar"]["weeks"] for d in w["contributionDays"]]
    total_lang = sum(data["languages"].values()) or 1
    langs = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    top = [(name, size / total_lang * 100) for name, size in langs[:5]]
    rest = 100 - sum(p for _, p in top)
    if rest > 0.05:
        top.append(("Other", rest))

    return {
        "total": sum(daily.values()),
        "year_total": data["calendar"]["totalContributions"],
        "active_days": sum(1 for d in year_days if d["contributionCount"] > 0),
        "peak": max((d["contributionCount"] for d in year_days), default=0),
        "current": current,
        "longest": longest,
        "since": data["created"].date(),
        "weeks": data["calendar"]["weeks"],
        "languages": top,
        "uptime": uptime(data["created"], data["now"]),
        "synced": data["now"].strftime("%Y-%m-%d %H:%M UTC"),
    }


def uptime(start: dt.datetime, now: dt.datetime) -> str:
    months = (now.year - start.year) * 12 + now.month - start.month - (now.day < start.day)
    return f"{months // 12} 年 {months % 12} 个月"


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def shade(color: str, factor: float) -> str:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(min(255, int(c * factor)) for c in (r, g, b)))


def grass_block(cx: float, top: float) -> str:
    """16×16 像素的等距草方块。"""
    rng = random.Random(404)
    n = 16
    w = 5.5
    h = w * 0.5
    dz = w * 1.15
    greens = ["#5d9b3a", "#6aa84a", "#7cbd56", "#579037", "#8acb62", "#6aa84a"]
    dirts = ["#79553a", "#8b6243", "#6b4a32", "#966c4a", "#5c3f2b", "#79553a", "#8b6243"]
    stone = "#8f8a84"

    def quad(x: float, y: float, ux: float, uy: float, vx: float, vy: float, color: str) -> str:
        pts = [(x, y), (x + ux, y + uy), (x + ux + vx, y + uy + vy), (x + vx, y + vy)]
        p = " ".join(f"{a:.2f},{b:.2f}" for a, b in pts)
        return f'<polygon points="{p}" fill="{color}" stroke="{color}" stroke-width="0.35"/>'

    out = []
    for i in range(n):
        for j in range(n):
            x = cx + (i - j) * w
            y = top + (i + j) * h
            out.append(quad(x, y, w, h, -w, h, rng.choice(greens)))

    def side(origin_x: float, origin_y: float, ux: float, uy: float, factor: float) -> None:
        drip = [rng.choice([2, 3, 3, 4, 4, 5]) for _ in range(n)]
        for i in range(n):
            for k in range(n):
                if k < drip[i]:
                    color = rng.choice(greens)
                else:
                    color = stone if rng.random() < 0.04 else rng.choice(dirts)
                x = origin_x + i * ux
                y = origin_y + i * uy + k * dz
                out.append(quad(x, y, ux, uy, 0, dz, shade(color, factor)))

    side(cx - n * w, top + n * h, w, h, 0.82)
    side(cx, top + 2 * n * h, w, -h, 0.64)
    return "\n".join(out)


def render(theme: str, cfg: dict, s: dict) -> str:
    t = THEMES[theme]
    out: list[str] = []
    add = out.append

    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">')
    add(f"""<style>
  .bob {{ animation: bob 4s ease-in-out infinite; }}
  .shadow {{ transform-box: fill-box; transform-origin: center; animation: shadow 4s ease-in-out infinite; }}
  .cursor {{ animation: blink 1.1s steps(1) infinite; }}
  @keyframes bob {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-7px); }} }}
  @keyframes shadow {{ 0%, 100% {{ transform: scale(1); opacity: .35; }} 50% {{ transform: scale(.86); opacity: .22; }} }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ .bob, .shadow, .cursor {{ animation: none; }} }}
</style>""")

    add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="{t["base"]}" stroke="{t["surface1"]}"/>')
    add(f'<path d="M1 15 a14 14 0 0 1 14 -14 H{W - 15} a14 14 0 0 1 14 14 V42 H1 Z" fill="{t["mantle"]}"/>')
    add(f'<line x1="1" y1="42" x2="{W - 1}" y2="42" stroke="{t["surface1"]}"/>')
    for i, c in enumerate(("azuki", "kinako", "matcha")):
        add(f'<circle cx="{24 + i * 18}" cy="21.5" r="6" fill="{t[c]}"/>')
    add(f'<text x="88" y="26" font-size="12.5" fill="{t["subtext"]}">{esc(cfg["window"]["title"])}</text>')
    badge = cfg["window"]["badge"]
    bw = 34 + len(badge) * 7.6
    add(f'<rect x="{W - 20 - bw:.1f}" y="10" width="{bw:.1f}" height="23" rx="11.5" fill="{t["surface0"]}"/>')
    add(f'<circle cx="{W - 20 - bw + 15:.1f}" cy="21.5" r="3.5" fill="{t["matcha"]}"/>')
    add(f'<text x="{W - 20 - bw + 25:.1f}" y="25.5" font-size="11.5" font-weight="700" fill="{t["matcha"]}">{esc(badge)}</text>')

    add(f'<ellipse class="shadow" cx="170" cy="312" rx="78" ry="12" fill="{t["shadow"]}"/>')
    add(f'<g class="bob">{grass_block(170, 92)}</g>')
    add(f'<text x="170" y="346" font-size="11.5" text-anchor="middle" fill="{t["subtext"]}">{esc(cfg["hud"]["line1"])}</text>')
    add(f'<text x="170" y="366" font-size="11.5" text-anchor="middle" fill="{t["matcha"]}">● {esc(cfg["hud"]["line2"])}</text>')
    add(f'<line x1="330" y1="66" x2="330" y2="372" stroke="{t["surface1"]}"/>')

    x0 = 356
    add(f'<text x="{x0}" y="80" font-size="14"><tspan fill="{t["matcha"]}" font-weight="700">❯</tspan>'
        f'<tspan fill="{t["subtext"]}" dx="8">{esc(cfg["window"]["command"])}</tspan></text>')
    cursor_x = x0 + 22 + len(cfg["window"]["command"]) * 8.45
    add(f'<rect class="cursor" x="{cursor_x:.1f}" y="68" width="9" height="15" fill="{t["text"]}"/>')
    prof = cfg["profile"]
    add(f'<text x="{x0}" y="116" font-size="19" font-weight="700"><tspan fill="{t["kinako"]}">{esc(prof["handle"])}</tspan>'
        f'<tspan fill="{t["subtext"]}">@</tspan><tspan fill="{t["sky"]}">{esc(prof["host"])}</tspan></text>')
    add(f'<line x1="{x0}" y1="130" x2="{W - 28}" y2="130" stroke="{t["surface1"]}" stroke-dasharray="4 4"/>')

    y = 160
    for i, row in enumerate(prof["rows"]):
        key_color = t[ACCENTS[i % len(ACCENTS)]]
        value = row["value"].replace("{uptime}", s["uptime"])
        add(f'<text x="{x0}" y="{y}" font-size="13.5" font-weight="700" fill="{key_color}">{esc(row["key"])}</text>')
        add(f'<text x="{x0 + 96}" y="{y}" font-size="13.5" fill="{t["overlay"]}">:</text>')
        if "·" in value:
            segs = [p.strip() for p in value.split("·")]
            spans = []
            for k, seg in enumerate(segs):
                if k:
                    spans.append(f'<tspan fill="{t["overlay"]}"> · </tspan>')
                spans.append(f'<tspan fill="{t[ACCENTS[k % len(ACCENTS)]]}">{esc(seg)}</tspan>')
            add(f'<text x="{x0 + 116}" y="{y}" font-size="13.5">{"".join(spans)}</text>')
        else:
            add(f'<text x="{x0 + 116}" y="{y}" font-size="13.5" fill="{t["text"]}">{esc(value)}</text>')
        y += 30 if len(prof["rows"]) <= 6 else 25

    for i, c in enumerate(("azuki", "peach", "kinako", "matcha", "sky", "lavender", "sakura")):
        add(f'<rect x="{x0 + i * 30}" y="{y + 4}" width="24" height="12" rx="3" fill="{t[c]}"/>')
    add(f'<text x="{W - 28}" y="{y + 14}" font-size="11" text-anchor="end" fill="{t["overlay"]}">kinako-{theme}</text>')

    add(f'<path d="M1 392 V{H - 15} a14 14 0 0 0 14 14 H{W - 15} a14 14 0 0 0 14 -14 V392" fill="{t["mantle"]}" stroke="{t["surface1"]}"/>')
    add(f'<line x1="1" y1="392" x2="{W - 1}" y2="392" stroke="{t["surface1"]}"/>')
    add(f'<text x="28" y="422" font-size="12.5"><tspan fill="{t["matcha"]}" font-weight="700">$</tspan>'
        f'<tspan fill="{t["subtext"]}" dx="6">gh stats --live</tspan></text>')
    add(f'<text x="{W - 28}" y="422" font-size="11" text-anchor="end" fill="{t["overlay"]}">synced {esc(s["synced"])} · github actions</text>')

    tiles = [
        ("总贡献", f'{s["total"]:,}', f'since {s["since"]:%Y-%m-%d}', "kinako"),
        ("近一年", f'{s["year_total"]:,}', f'{s["active_days"]} 天有提交', "matcha"),
        ("当前连续", f'{s["current"]} 天', "keep going", "sakura"),
        ("最长连续", f'{s["longest"]} 天', f'单日最多 {s["peak"]}', "sky"),
    ]
    tw = (W - 56 - 3 * 12) / 4
    for i, (label, value, sub, color) in enumerate(tiles):
        tx = 28 + i * (tw + 12)
        add(f'<rect x="{tx:.1f}" y="438" width="{tw:.1f}" height="66" rx="8" fill="{t["base"]}" stroke="{t["surface1"]}"/>')
        add(f'<rect x="{tx + 10:.1f}" y="450" width="3" height="42" rx="1.5" fill="{t[color]}"/>')
        add(f'<text x="{tx + 24:.1f}" y="462" font-size="11" fill="{t["subtext"]}">{esc(label)}</text>')
        add(f'<text x="{tx + 24:.1f}" y="490" font-size="21" font-weight="700" fill="{t["text"]}">{esc(value)}</text>')
        add(f'<text x="{tx + tw - 12:.1f}" y="462" font-size="10.5" text-anchor="end" fill="{t["overlay"]}">{esc(sub)}</text>')

    hy = 520
    add(f'<rect x="28" y="{hy}" width="{W - 56}" height="188" rx="8" fill="{t["base"]}" stroke="{t["surface1"]}"/>')
    add(f'<text x="44" y="{hy + 24}" font-size="12"><tspan fill="{t["matcha"]}" font-weight="700">$</tspan>'
        f'<tspan fill="{t["subtext"]}" dx="6">git log --graph --since=1.year</tspan></text>')
    add(f'<text x="{W - 44}" y="{hy + 24}" font-size="11" text-anchor="end" fill="{t["matcha"]}">'
        f'{s["year_total"]:,} 次贡献 · {s["active_days"]} 个活跃日 · 单日最多 {s["peak"]}</text>')
    cell, gap = 12, 3
    gx, gy = 72, hy + 52
    last_month = None
    for wi, week in enumerate(s["weeks"]):
        days = week["contributionDays"]
        month = dt.date.fromisoformat(days[0]["date"]).month
        if month != last_month and wi < len(s["weeks"]) - 2:
            add(f'<text x="{gx + wi * (cell + gap)}" y="{gy - 8}" font-size="10" fill="{t["overlay"]}">{month}月</text>')
            last_month = month
        for day in days:
            wd = (dt.date.fromisoformat(day["date"]).weekday() + 1) % 7
            level = LEVELS.get(day["contributionLevel"], 0)
            add(f'<rect x="{gx + wi * (cell + gap)}" y="{gy + wd * (cell + gap)}" width="{cell}" height="{cell}" rx="2.5" fill="{t["heat"][level]}"/>')
    for wd, label in ((1, "一"), (3, "三"), (5, "五")):
        add(f'<text x="48" y="{gy + wd * (cell + gap) + 10}" font-size="10" fill="{t["overlay"]}">{label}</text>')
    lx = W - 44 - 5 * 15 - 30
    add(f'<text x="{lx - 8}" y="{hy + 175}" font-size="10" text-anchor="end" fill="{t["overlay"]}">少</text>')
    for i, c in enumerate(t["heat"]):
        add(f'<rect x="{lx + i * 15}" y="{hy + 166}" width="11" height="11" rx="2.5" fill="{c}"/>')
    add(f'<text x="{lx + 5 * 15 + 4}" y="{hy + 175}" font-size="10" fill="{t["overlay"]}">多</text>')

    by = 728
    bar_w = W - 56
    add(f'<clipPath id="bar-{theme}"><rect x="28" y="{by}" width="{bar_w}" height="8" rx="4"/></clipPath>')
    add(f'<g clip-path="url(#bar-{theme})">')
    bx = 28.0
    colors = [t[c] for c in ACCENTS[:5]] + [t["overlay"]]
    for (name, pct), color in zip(s["languages"], colors):
        seg = bar_w * pct / 100
        add(f'<rect x="{bx:.2f}" y="{by}" width="{seg + 0.5:.2f}" height="8" fill="{color}"/>')
        bx += seg
    add("</g>")
    lx = 28.0
    for (name, pct), color in zip(s["languages"], colors):
        add(f'<circle cx="{lx + 4:.1f}" cy="{by + 30}" r="4" fill="{color}"/>')
        label = f"{name} {pct:.1f}%"
        add(f'<text x="{lx + 14:.1f}" y="{by + 34}" font-size="11.5" fill="{t["subtext"]}">{esc(label)}</text>')
        lx += 30 + len(label) * 7.2

    add("</svg>")
    return "\n".join(out)


def main() -> int:
    cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("需要 PROFILE_TOKEN 或 GITHUB_TOKEN 环境变量", file=sys.stderr)
        return 1
    stats = summarize(fetch(cfg, token))
    ASSETS.mkdir(exist_ok=True)
    for theme in THEMES:
        path = ASSETS / f"terminal-{theme}.svg"
        path.write_text(render(theme, cfg, stats), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
