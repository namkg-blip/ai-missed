# -*- coding: utf-8 -*-
"""정적 사이트 생성기. data/tickets.json(가수별 표 집계) + data/genrank.json(GenRank 주간 값)으로 site/ 를 만든다.
API 를 부르지 않는다. 사용: python -X utf8 build_site.py   (배포 주소가 정해지면 BASE_URL=https://... 를 준다)
"""
import collections
import html
import json
import os
import re
import shutil
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
NAME = "AI가 놓친 인기"
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
GR = "https://www.genrank.com/ko-kr"
MODELS = [
    ("openai/gpt-6-luna", "GPT"),
    ("anthropic/claude-haiku-5.5", "Claude"),
    ("google/gemini-3.5-flash-lite", "Gemini"),
    ("serpapi/google-ai-overview", "구글 AI 개요"),
    ("serpapi/naver-ai-overview", "네이버 AI 브리핑"),
    ("serpapi/naver-ai-mode", "네이버 AI 탭"),
]
MODEL_NAME = dict(MODELS)


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def up_int(v):
    """사사오입(파이썬 기본 반올림은 4.5 를 4 로 만든다)."""
    return int(v + 0.5)


def pctl(values, v):
    return 100.0 * sum(1 for x in values if x <= v) / len(values)


def esc(s):
    return html.escape(str(s), quote=True)


def slug(name):
    return re.sub(r"[^0-9A-Za-z가-힣]+", "-", name).strip("-")


def q(s):
    return urllib.parse.quote(s)


def josa(word, pair):
    """받침에 맞는 조사. pair 는 '은는', '이가', '을를' 처럼 받침 있을 때 것을 먼저 적는다."""
    w = re.sub(r"[^0-9A-Za-z가-힣]", "", word) or word  # 괄호 안 이름까지 읽은 끝소리로 고른다
    ch = w[-1]
    if "가" <= ch <= "힣":
        final = (ord(ch) - 0xAC00) % 28 != 0
    else:
        final = ch in "013678" or ch.lower() in "lmn" or w.lower().endswith("ng")
    return word + (pair[0] if final else pair[1])


def stats(o):
    """GenRank 가수 개요 한 건에서 화면에 쓰는 값만 뽑는다. 이번 주와 지난주에 같은 셈법을 쓴다."""
    out = dict(ai_rank=o.get("rank"), genre=None, genre_key=None, genre_rank=None, genre_total=None, genres=[], models={}, mentions=0, trials=0)
    l3 = [c for c in o.get("categories") or [] if c["level"] == 3]
    out["genres"] = sorted([(c["name_ko"], c["rank"], c["total"]) for c in l3], key=lambda x: x[1] / x[2])
    if l3:
        c = max(l3, key=lambda c: c.get("mentions_4w") or 0)
        out["genre"], out["genre_key"], out["genre_rank"], out["genre_total"] = c["name_ko"], c["key"], c["rank"], c["total"]
    if "models" in o:  # 지난주 값은 AI별로 이미 더해 둔 꼴
        out["models"] = {k: list(v) for k, v in o["models"].items() if k in MODEL_NAME}
    for x in ([] if "models" in o else o.get("questions") or []):
        if x.get("status") != "active":
            continue
        for m in x.get("models") or []:
            if m["model_id"] not in MODEL_NAME:
                continue
            a = out["models"].setdefault(m["model_id"], [0, 0])
            a[0] += m.get("mentions") or 0
            a[1] += m.get("trials") or 0
    out["mentions"] = sum(v[0] for v in out["models"].values())
    out["trials"] = sum(v[1] for v in out["models"].values())
    return out


def build_rows():
    tickets, gen = load("tickets.json"), load("genrank.json")
    rows = tickets["rows"]
    ls = [r["listings"] for r in rows]
    ms = [r["median"] for r in rows]
    for r in rows:
        r["slug"] = slug(r["artist"])
        r["heat"] = round(0.6 * pctl(ls, r["listings"]) + 0.4 * pctl(ms, r["median"]))
        r["heat_label"] = "매우 뜨거움" if r["heat"] >= 80 else "뜨거움" if r["heat"] >= 60 else "보통" if r["heat"] >= 40 else "잔잔함"
        o = gen["overviews"].get(r["artist"])
        r.update(genre=None, genre_key=None, genre_rank=None, genre_total=None, ai_rank=None, ai_slug=None, ai_name=None, desc="",
                 mentions=0, trials=0, models={}, questions=[], genres=[], prev=None, step=None)
        if o:
            r["ai_slug"], r["ai_name"] = o["entity"]["slug"], o["entity"]["name"]
            r["desc"] = o["entity"].get("description") or ""
            # GenRank 가수 쪽의 "언급한 답변" 과 같은 셈법: 이 가수가 오른 질문들의 답변 수와 그중 이름이 나온 수(지금 재는 6곳만)
            r.update(stats(o))
            for x in o["questions"]:
                if x.get("status") != "active":
                    continue
                ms6 = [m for m in x.get("models") or [] if m["model_id"] in MODEL_NAME]
                qm, qt = sum(m.get("mentions") or 0 for m in ms6), sum(m.get("trials") or 0 for m in ms6)
                r["questions"].append({"text": x["text"], "slug": x["slug"], "m": qm, "t": qt, "rate": qm / qt if qt else 0, "mean_rank": x.get("mean_rank")})
        # 지난주 값(있을 때만). 같은 장르 안에서만 계단 수를 센다
        po = ((gen.get("prev") or {}).get("overviews") or {}).get(r["artist"])
        if po:
            r["prev"] = stats(po)
            if r["genre_rank"] and r["prev"]["genre_key"] == r["genre_key"] and r["prev"]["genre_rank"]:
                # 장르에 든 팀 수가 주마다 달라, 계단 수가 아니라 장르 안 위치(앞에서 몇 %)가 얼마나 움직였는지로 본다. 양수면 앞으로 감
                r["step"] = round(100 * (r["prev"]["genre_rank"] / r["prev"]["genre_total"] - r["genre_rank"] / r["genre_total"]))
        # AI 점수: 장르 안 순위를 100점으로 바꾼 값(1위 100). 순위에 없으면 0
        r["ai_pct"] = round(100 * (1 - (r["genre_rank"] - 1) / r["genre_total"])) if r["genre_rank"] else 0
        r["gap"] = r["heat"] - r["ai_pct"]
    rows.sort(key=lambda r: (-r["gap"], -r["listings"]))
    return tickets, gen, rows


def ai_text(r):
    return f'{r["trials"]}번 중 {r["mentions"]}번' if r["trials"] else "순위에 없음"


def step_text(r):
    """지난주의 장르 순위. 지난주 값이 없거나 장르가 바뀌었으면 빈 글. 팀 수가 주마다 달라 팀 수도 함께 적는다."""
    if r["step"] is None:
        return ""
    return f'지난주 {r["prev"]["genre_total"]}팀 중 {r["prev"]["genre_rank"]}위'


def scatter(rows, marks, hot):
    """표 열기(세로)와 AI 추천(가로)을 한 그림에. 왼쪽 위가 표는 뜨거운데 AI는 덜 말하는 자리."""
    W, H, L, T, R, B = 720, 440, 56, 34, 20, 52
    X = lambda v: L + (W - L - R) * v / 100
    Y = lambda v: T + (H - T - B) * (1 - v / 100)
    out = [f'<svg viewBox="0 0 {W} {H}" role="group" aria-label="가수 {len(rows)}명의 표 열기와 AI 추천을 한 그림에 놓았습니다. 왼쪽 위에 있을수록 표는 뜨거운데 AI는 덜 말합니다." style="display:block;width:100%;min-width:560px;height:auto">',
           f'<rect x="{X(0):.0f}" y="{Y(100):.0f}" width="{X(50) - X(0):.0f}" height="{Y(50) - Y(100):.0f}" fill="#fbe9ec"/>',
           f'<rect x="{X(0):.0f}" y="{Y(100):.0f}" width="{X(100) - X(0):.0f}" height="{Y(0) - Y(100):.0f}" fill="none" stroke="#ded6c6"/>',
           f'<line x1="{X(50):.0f}" y1="{Y(100):.0f}" x2="{X(50):.0f}" y2="{Y(0):.0f}" stroke="#ded6c6"/><line x1="{X(0):.0f}" y1="{Y(50):.0f}" x2="{X(100):.0f}" y2="{Y(50):.0f}" stroke="#ded6c6"/>',
           f'<text x="{X(0):.0f}" y="{T - 12}" font-size="13" font-weight="700" fill="#e4002b">표는 뜨거운데 AI는 덜 말함</text>',
           f'<text x="{X(100):.0f}" y="{T - 12}" font-size="13" fill="#6b645a" text-anchor="end">표도 뜨겁고 AI도 말함</text>',
           f'<text x="{X(50):.0f}" y="{H - 14}" font-size="13" fill="#6b645a" text-anchor="middle">AI 추천 점수 (오른쪽일수록 AI가 앞에서 말함)</text>',
           f'<text x="16" y="{Y(50):.0f}" font-size="13" fill="#6b645a" text-anchor="middle" transform="rotate(-90 16 {Y(50):.0f})">표 열기 점수</text>']
    for v in (0, 50, 100):
        out.append(f'<text x="{X(v):.0f}" y="{Y(0) + 16:.0f}" font-size="12" fill="#6b645a" text-anchor="middle">{v}</text><text x="{L - 8}" y="{Y(v) + 4:.0f}" font-size="12" fill="#6b645a" text-anchor="end">{v}</text>')
    shown, kept = [], []  # 이름표가 겹치면 뒤의 것은 적지 않는다
    for r in marks:
        x, y = X(r["ai_pct"]), Y(r["heat"])
        if all(abs(y - b) >= 20 or abs(x - a) >= 130 for a, b in shown):
            shown.append((x, y))
            kept.append(r)
    marks, seen = kept, collections.Counter()
    for r in sorted(rows, key=lambda r: r in marks):
        x, y, on = X(r["ai_pct"]), Y(r["heat"]), r in marks
        seen[(r["ai_pct"], r["heat"])] += 1
        x -= 9 * (seen[(r["ai_pct"], r["heat"])] - 1) * (1 if r["ai_pct"] >= 50 else -1)  # 같은 자리에 겹친 점은 옆으로 비켜 그린다
        dot = (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 if on else 5}" fill="{"#e4002b" if r in hot else "#2447d8"}" fill-opacity="{1 if on else .45}" stroke="#16130f" stroke-width="{1.5 if on else 0}"/>'
               if r["genre_rank"] else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="none" stroke="#6b645a" stroke-width="1.5"/>')
        label = ""
        if on:
            right = r["ai_pct"] < 70
            label = f'<text x="{x + (11 if right else -11):.1f}" y="{y + 5:.1f}" font-size="14" font-weight="700" fill="#16130f" text-anchor="{"start" if right else "end"}" paint-order="stroke" stroke="#fffdf8" stroke-width="4">{esc(r["artist"])}</text>'
        tip = f'{r["artist"]}: 표 열기 {r["heat"]}점, AI 추천 {r["ai_pct"]}점'
        out.append(f'<a href="a/{q(r["slug"])}.html" aria-label="{esc(tip)}"><title>{esc(tip)}</title>{dot}{label}</a>')
    out.append("</svg>")
    return '<div class="tw" style="padding:14px 10px 6px">' + "".join(out) + "</div>"


CSS = """
:root{--ink:#16130f;--paper:#f6f1e7;--card:#fffdf8;--hot:#e4002b;--ai:#2447d8;--mute:#6b645a;--line:#ded6c6}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Pretendard,"Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;line-height:1.55;word-break:keep-all}
a{color:inherit}.wrap{max-width:1040px;margin:0 auto;padding:0 20px}
a:focus-visible,.btn:focus-visible{outline:3px solid var(--ai);outline-offset:2px}
header.top{display:flex;justify-content:space-between;align-items:center;padding:18px 0;border-bottom:2px solid var(--ink);gap:12px;flex-wrap:wrap}
.logo{font-weight:900;font-size:20px;letter-spacing:-.02em;text-decoration:none}.logo b{color:var(--hot)}
nav a{margin-left:18px;font-size:14px;text-decoration:none;color:var(--mute)}nav a:first-child{margin-left:0}nav a:hover{color:var(--ink)}
.hero{padding:56px 0 36px}.kicker{font-size:13px;font-weight:700;letter-spacing:.04em;color:var(--mute)}
.hero h1{font-size:clamp(32px,6.2vw,68px);line-height:1.14;letter-spacing:-.035em;margin:14px 0 18px;font-weight:900}
.hero h1 .ai{color:var(--ai)}.hero h1 .hot{color:var(--hot)}
.hero p{font-size:18px;max-width:700px;color:#3a352e;margin:0}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:32px 0 8px}
.big{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px}
.big .n{font-size:clamp(40px,7vw,76px);font-weight:900;letter-spacing:-.04em;line-height:1}
.big.ai .n{color:var(--ai)}.big.hot .n{color:var(--hot)}.big .l{font-size:14px;color:var(--mute);margin-top:8px}
h2{font-size:26px;letter-spacing:-.02em;margin:52px 0 6px}.sub{color:var(--mute);margin:0 0 18px;font-size:15px;max-width:760px}
.tw{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--card)}
table{width:100%;border-collapse:collapse}
th{font-size:12px;text-align:left;color:var(--mute);font-weight:700;padding:12px 14px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:13px 14px;border-bottom:1px solid var(--line);vertical-align:middle;font-size:15px}
tr:last-child td{border-bottom:0}tr.row:hover{background:#fbf6ea}
td.no{width:38px;color:var(--mute);font-variant-numeric:tabular-nums}td.name a{font-weight:800;text-decoration:none;font-size:17px}
td.name small,td small{display:block;color:var(--mute);font-size:12px;font-weight:400}
td.c{text-align:center;font-variant-numeric:tabular-nums;white-space:nowrap}td.c.hit{color:var(--ai);font-weight:800}td.c.zero{color:#b3aa9a}
.bar{height:10px;border-radius:5px;background:#ece5d6;position:relative;min-width:110px}
.bar i{position:absolute;left:0;top:0;bottom:0;border-radius:5px}.bar.hot i{background:var(--hot)}.bar.ai i{background:var(--ai)}
.cap{font-size:12px;color:var(--mute);margin-top:4px;font-variant-numeric:tabular-nums}.names .up{color:var(--ai)}.names .dn{color:var(--hot)}
.gap{font-weight:900;font-variant-numeric:tabular-nums;font-size:17px}.gap.pos{color:var(--hot)}
.chips{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.chip{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--card)}
.chip b{display:block;font-size:14px}.chip span{font-size:22px;font-weight:900;font-variant-numeric:tabular-nums}
.chip.zero span{color:#b3aa9a}.chip.hit span{color:var(--ai)}
.names{display:flex;flex-wrap:wrap;gap:8px}.names a,.names span{border:1px solid var(--line);background:var(--card);border-radius:99px;padding:6px 12px;font-size:14px;text-decoration:none}
.names b{color:var(--ai);margin-left:6px;font-variant-numeric:tabular-nums}
.share{display:block;max-width:560px;width:100%;height:auto;border-radius:16px;border:1px solid var(--line)}
.cta{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}.btn{display:inline-block;padding:11px 16px;border-radius:10px;border:1.5px solid var(--ink);text-decoration:none;font-weight:700;font-size:14px;background:transparent;cursor:pointer;font-family:inherit;color:inherit}
.btn.fill{background:var(--ink);color:#fff}
.case{background:var(--card);border:2px solid var(--ink);border-radius:16px;padding:24px;margin-top:8px}.case h3{font-size:clamp(22px,3.4vw,32px);margin:8px 0 16px;letter-spacing:-.02em}
.mini{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.mini a{display:block;text-decoration:none;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}.mini a:hover{border-color:var(--ink)}
.mini b{font-size:20px;display:block}.mini i{font-style:normal;display:block;font-size:14px;margin-top:6px}.mini i.hot{color:var(--hot)}.mini i.ai{color:var(--ai)}
.next{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.next a{display:block;text-decoration:none;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}.next a:hover{border-color:var(--ink)}.next b{display:block;font-size:16px;margin-bottom:4px}.next span{font-size:14px;color:var(--mute)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:18px}.box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px}
.box h3{margin:0 0 6px;font-size:18px}.box p{margin:0;color:#3a352e;font-size:15px}
footer{margin:64px 0 40px;padding-top:18px;border-top:1px solid var(--line);font-size:13px;color:var(--mute)}
@media(max-width:720px){.mini,.next{grid-template-columns:1fr}table.rank thead{display:none}table.rank tr{display:grid;grid-template-columns:30px 1fr;padding:10px 4px;border-bottom:1px solid var(--line)}table.rank td{border:0;padding:3px 8px}table.rank td.no{grid-row:1/4}table.rank td:nth-child(n+3){grid-column:2}table.rank td.h{display:none}.pair,.cols{grid-template-columns:1fr}.chips{grid-template-columns:repeat(2,1fr)}.h{display:none}.hero{padding:34px 0 18px}td,th{padding:11px 10px}h2{margin-top:40px}}
"""

FAVICON = "data:image/svg+xml," + q('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#16130f"/><rect x="7" y="9" width="18" height="5" rx="2.5" fill="#e4002b"/><rect x="7" y="18" width="7" height="5" rx="2.5" fill="#6f8bff"/></svg>')


def page(title, desc, body, path, depth=0, image=None, up=None):
    up = "../" * depth if up is None else up
    canon = f'<link rel="canonical" href="{esc(BASE_URL)}/{q(path)}">' if BASE_URL else ""
    img = f'{BASE_URL}/{q(image)}' if (BASE_URL and image) else (up + q(image) if image else "")
    og_img = f'<meta property="og:image" content="{esc(img)}"><meta name="twitter:card" content="summary_large_image">' if img else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{NAME}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">{og_img}{canon}
<link rel="icon" href="{FAVICON}"><link rel="stylesheet" href="{up}style.css"></head>
<body><div class="wrap">
<header class="top"><a class="logo" href="{up}index.html">AI가 <b>놓친 인기</b></a><nav><a href="{up}index.html">첫 화면</a><a href="{up}sources.html">AI가 읽는 출처</a><a href="{up}method.html">어떻게 쟀나</a></nav></header>
<main>
{body}
</main>
<footer>출처: <a href="{GR}">GenRank.com</a> 지수, {esc(WEEK)} 주 측정(최근 4주 답변). 표 값은 재판매 글에 적힌 부른 값입니다. 표는 공식 예매처에서 사세요.</footer>
</div></body></html>
"""


def table(head, rows_html, cls=""):
    return f'<div class="tw"><table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{rows_html}</tbody></table></div>'


def rank_rows(rs):
    out = []
    for i, r in enumerate(rs, 1):
        cap = f'{esc(r["genre"])} {r["genre_total"]}팀 중 {r["genre_rank"]}위, {esc(ai_text(r))}' if r["genre_rank"] else "AI 추천 순위에 없음"
        if step_text(r):
            cap += f'<br>{step_text(r)}'
        gap_cell = f'<span class="gap {"pos" if r["gap"] > 0 else ""}">{r["gap"]:+d}</span>' if r["genre_rank"] else '<span class="cap">순위 밖</span>'
        out.append(f"""<tr class="row"><td class="no">{i}</td><td class="name"><a href="a/{q(r['slug'])}.html">{esc(r['artist'])}</a><small>{esc(r['genre'] or '음악')}{', ' + esc(r['note']) if r['note'] else ''}</small></td>
<td><div class="bar hot"><i style="width:{r['heat']}%"></i></div><div class="cap">{esc(r['heat_label'])}, 재판매 글 {r['listings']:,}건, 최고 {up_int(r['max'])}배</div></td>
<td><div class="bar ai"><i style="width:{r['ai_pct']}%"></i></div><div class="cap">{cap}</div></td>
<td class="h">{gap_cell}</td></tr>""")
    return "".join(out)


def case_block(r, gen, said, up=""):
    """한 가수의 근거 묶음: 질문, AI 6곳의 답에서 몇 번째였나, 같은 질문에 AI가 말한 이름."""
    x = next((x for x in sorted(r["questions"], key=lambda x: -x["rate"]) if x["slug"] in gen["questions"]), None)
    if not x:
        return "", 0
    qd = gen["questions"][x["slug"]]
    by_model = {resp["model_id"]: {e["name"]: e["rank"] for e in resp["entities"]} for resp in qd["responses"]}
    cells, hits = "", 0
    for mid, label in MODELS:
        rk = by_model.get(mid, {}).get(r["ai_name"])
        hits += 1 if rk else 0
        cells += f'<div class="chip {"hit" if rk else "zero"}"><b>{esc(label)}</b><span>{str(rk) + "번째" if rk else "말 안 함"}</span></div>'
    top = [(n, c) for n, c in said[x["slug"]].most_common(8) if n != r["ai_name"]][:6]
    names = "".join(f"<span>{esc(n)}<b>{c}곳</b></span>" for n, c in top)
    return f"""<div class="case"><div class="kicker">{esc(WEEK)} 주, AI 6곳에 물었습니다</div>
<h3>"{esc(x['text'])}"</h3><div class="chips">{cells}</div>
<p class="sub" style="margin:14px 0 8px">AI가 대신 말한 이름</p><div class="names">{names}</div>
<p class="sub" style="margin:16px 0 0">같은 가수의 공연 표에는 정가의 1.5배 이상을 부른 재판매 글이 <b>{r['listings']:,}건</b> 올라왔고, 가장 높게는 <b>{up_int(r['max'])}배</b>를 불렀습니다. <a href="{up}a/{q(r['slug'])}.html">{esc(r['artist'])} 자세히 보기</a> <a href="{GR}/q/{q(x['slug'])}">GenRank에서 이 질문 보기</a></p></div>""", hits


def make_card(r, path):
    """공유 카드(1200x630 PNG). 글꼴이 없으면 건너뛴다."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        bold = os.environ.get("CARD_FONT") or ("C:/Windows/Fonts/malgunbd.ttf" if Path("C:/Windows/Fonts/malgunbd.ttf").exists() else "")
        f = lambda s: ImageFont.truetype(bold, s)
        f(10)
    except Exception:
        return False
    im = Image.new("RGB", (1200, 630), "#16130f")
    d = ImageDraw.Draw(im)
    d.text((70, 60), f"{NAME}  |  {WEEK} 주", font=f(30), fill="#c9c1b3")
    name = r["artist"]
    size = 108 if len(name) <= 8 else 84 if len(name) <= 12 else 64
    d.text((70, 120), name, font=f(size), fill="#ffffff")
    y = 120 + size + 44
    d.text((70, y), "AI는", font=f(64), fill="#ffffff")
    d.text((70 + d.textlength("AI는 ", font=f(64)), y), ai_text(r), font=f(64), fill="#9db2ff")
    y += 96
    d.text((70, y), "표는 최고", font=f(64), fill="#ffffff")
    d.text((70 + d.textlength("표는 최고 ", font=f(64)), y), f"{up_int(r['max'])}배", font=f(64), fill="#ff6b84")
    d.rectangle((70, 512, 70 + int(10.6 * r["heat"]), 528), fill="#e4002b")
    d.rectangle((70, 538, 70 + max(int(10.6 * r["ai_pct"]), 6), 554), fill="#6f8bff")
    d.text((70, 572), "빨강: 표 열기   파랑: AI 추천", font=f(24), fill="#c9c1b3")
    im.save(path, optimize=True)
    return True


def main():
    global WEEK
    tickets, gen, rows = build_rows()
    WEEK = gen["week"]
    global SITE
    final, SITE = SITE, ROOT / "site.tmp"  # 임시 폴더에 다 만든 뒤 한 번에 바꾼다
    shutil.rmtree(SITE, ignore_errors=True)
    for d in ("a", "card"):
        (SITE / d).mkdir(parents=True, exist_ok=True)
    (SITE / "style.css").write_text(CSS, encoding="utf-8")
    ranked = [r for r in rows if r["genre_rank"]]
    unranked = sorted([r for r in rows if not r["genre_rank"]], key=lambda r: -r["listings"])
    agree = sorted([r for r in ranked if r["heat"] >= 60 and r["ai_pct"] >= 85], key=lambda r: -r["listings"])[:6]
    lead = ranked[0]
    period = f'{tickets["from"][:4]}년 {int(tickets["from"][5:7])}월부터 {int(tickets["to"][5:7])}월까지'
    pages = []

    # 질문별: AI 6곳이 말한 이름 집계
    said = {}
    for s, qd in gen["questions"].items():
        c = collections.Counter()
        for resp in qd["responses"]:
            if resp["model_id"] not in MODEL_NAME:
                continue
            for e in resp["entities"]:
                c[e["name"]] += 1
        said[s] = c

    # 첫 화면
    others = [r for r in ranked[1:] if r["gap"] >= 10][:5] + unranked[:1]
    mini = "".join(f'<a href="a/{q(r["slug"])}.html"><b>{esc(r["artist"])}</b><i class="hot">재판매 글 {r["listings"]:,}건, 최고 {up_int(r["max"])}배</i><i class="ai">AI {esc(ai_text(r))}{", " + esc(r["genre"]) + " " + str(r["genre_rank"]) + "위" if r["genre_rank"] else ""}</i></a>' for r in others)
    lq = [x for x in lead["questions"] if x["t"]]
    hero_q = f'"{lq[0]["text"]}" 최근 4주 AI 6곳의 답' if len(lq) == 1 else f'{josa(lead["artist"], "이가")} 나오는 질문 {len(lq)}개, 최근 4주 AI 6곳의 답'
    case_html, hits = case_block(lead, gen, said)
    case_sub = "이번 주 답은 다음 갱신 때 싣습니다." if not case_html else (f'이번 주에는 AI 6곳 가운데 {esc(josa(lead["artist"], "을를"))} 말한 곳이 한 곳도 없습니다.' if hits == 0
                else f'이번 주에는 AI 6곳 가운데 {hits}곳이 {esc(josa(lead["artist"], "을를"))} 말했습니다.')
    marks = [lead] + others[:4] + agree[:3]
    moved = sorted([r for r in ranked if r["step"] and abs(r["step"]) >= 5 and abs(r["prev"]["genre_rank"] - r["genre_rank"]) >= 3], key=lambda r: -abs(r["step"]))[:6]
    moved_html = "".join(f'<a href="a/{q(r["slug"])}.html">{esc(r["artist"])}<b class="{"up" if r["step"] > 0 else "dn"}">{esc(r["genre"])} {r["prev"]["genre_total"]}팀 중 {r["prev"]["genre_rank"]}위에서 {r["genre_total"]}팀 중 {r["genre_rank"]}위, {"앞으로" if r["step"] > 0 else "뒤로"}</b></a>' for r in moved)
    prev_week = (gen.get("prev") or {}).get("week")
    moved_sec = (f'<h2>지난주와 달라진 자리</h2><p class="sub">AI의 답은 매주 바뀝니다. {esc(prev_week)} 주와 견주어 장르 안 자리가 크게 움직인 가수입니다. 장르에 든 팀 수가 주마다 달라 팀 수를 함께 적었습니다. 파랑은 앞으로 간 가수, 빨강은 뒤로 간 가수입니다.</p><div class="names">{moved_html}</div>'
                 if moved and prev_week else "")
    head = '<th></th><th>가수</th><th>표 열기</th><th>AI 추천</th><th class="h">틈</th>'
    agree_html = "".join(f'<a href="a/{q(r["slug"])}.html">{esc(r["artist"])}<b>{esc(r["genre"])} {r["genre_rank"]}위</b></a>' for r in agree)
    body = f"""<section class="hero"><div class="kicker">{esc(hero_q)}</div>
<h1>AI에게 <span class="ai">{lead['trials']}번</span> 물었습니다.<br>{esc(josa(lead['artist'], '은는'))} <span class="ai">{lead['mentions']}번</span> 나왔습니다.<br>같은 때 표는 최고 <span class="hot">{up_int(lead['max'])}배</span>에 불렸습니다.</h1>
<p>AI가 말하지 않는 가수의 표에도 웃돈이 붙습니다. 재판매 글이 많이 올라온 가수 {len(rows)}명을 AI 6곳의 추천과 맞대어, AI가 아직 말하지 않는 인기를 찾아냅니다.</p>
<div class="pair"><div class="big hot"><div class="n">{lead['listings']:,}건</div><div class="l">{esc(lead['artist'])} 공연 표에 정가의 1.5배 이상을 부른 재판매 글. 중앙값 {lead['median']}배</div></div>
<div class="big ai"><div class="n">{lead['genre_rank']}위</div><div class="l">AI 추천 {esc(lead['genre'])} {lead['genre_total']}팀 중 {esc(lead['artist'])}의 자리</div></div></div>
</section>
<h2>AI는 이렇게 답했습니다</h2><p class="sub">순위표가 아니라 실제 답을 봅니다. {case_sub}</p>
{case_html}
<h2>같은 일이 벌어진 가수</h2><p class="sub">재판매 글은 많은데 AI의 답에는 드물게 나옵니다.</p><div class="mini">{mini}</div>
<h2>한 그림으로 보면</h2><p class="sub">점 하나가 가수 한 명입니다. 왼쪽 위에 있을수록 표는 뜨거운데 AI는 덜 말합니다. 빨강은 표 열기 점수가 AI 추천 점수보다 10점 넘게 높은 가수, 파랑은 그 밖의 가수, 빈 동그라미는 AI 추천 순위에 아직 없는 가수입니다. 점을 누르면 그 가수 쪽으로 갑니다.</p>
{scatter(rows, marks, [r for r in ranked if r["gap"] >= 10])}
{moved_sec}
<h2 id="rank">가수 {len(rows)}명 전체</h2><p class="sub">재판매 글은 많은데 AI는 덜 말하는 순서입니다. 이름을 누르면 AI 6곳이 각각 어떻게 답했는지 볼 수 있습니다.</p>
{table(head, rank_rows(ranked), "rank")}
<h2>AI 추천에 아직 이름이 없는 가수</h2><p class="sub">표는 팔리는데 GenRank 음악 아티스트 {gen['music_total']:,}명 안에 없습니다.</p>
{table(head, rank_rows(unranked), "rank")}
<h2>AI도 아는 인기</h2><p class="sub">재판매 글도 많고 AI도 앞에서 말하는 가수입니다.</p><div class="names">{agree_html}</div>
<div class="cols" style="margin-top:52px"><div class="box"><h3>팬이라면</h3><p>내 가수가 AI에게 얼마나 불리는지 확인하고, 가수별 공유 카드를 퍼뜨릴 수 있습니다.</p></div>
<div class="box"><h3>기획사와 마케터라면</h3><p>어느 AI가 우리 가수를 빼먹는지, AI가 어떤 글을 읽고 답하는지 볼 수 있습니다. <a href="sources.html">AI가 읽는 출처</a></p></div></div>
<p class="sub" style="margin-top:28px">{period} 올라온 재판매 글을 봤습니다. <a href="method.html">어떻게 쟀나</a></p>"""
    desc0 = None
    desc = f"AI에게 {lead['trials']}번 물어 {lead['mentions']}번 나온 {lead['artist']}, 표는 최고 {up_int(lead['max'])}배. 표가 뜨거운 가수 {len(rows)}명을 AI 6곳의 추천과 맞대 본 순위."
    (SITE / "index.html").write_text(page(f"{NAME}: 표는 뜨거운데 AI는 말하지 않는 가수", desc, body, "index.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("index.html")

    # 가수 쪽
    for r in rows:
        has_card = make_card(r, SITE / "card" / f"{r['slug']}.png")
        if not has_card and os.environ.get("CI"):
            raise SystemExit("공유 카드 생성 실패: 글꼴(CARD_FONT) 확인")
        chips = []
        for mid, label in MODELS:
            m, t = r["models"].get(mid, [0, 0])
            chips.append(f'<div class="chip {"hit" if m else "zero"}"><b>{esc(label)}</b><span>{m}</span> / {t if t else 0}번</div>')
        qrows, instead = [], ""
        for x in sorted(r["questions"], key=lambda x: -x["rate"]):
            qd = gen["questions"].get(x["slug"])
            cells = ""
            if qd:
                by_model = {resp["model_id"]: {e["name"]: e["rank"] for e in resp["entities"]} for resp in qd["responses"]}
                for mid, _ in MODELS:
                    rk = by_model.get(mid, {}).get(r["ai_name"])
                    cells += f'<td class="c {"hit" if rk else "zero"}">{str(rk) + "번째" if rk else "없음"}</td>'
            else:
                cells = '<td class="c zero" colspan="6">이번 주 답변은 다음 갱신 때 싣습니다</td>'
            qrows.append(f'<tr><td><a href="{GR}/q/{q(x["slug"])}">{esc(x["text"])}</a><small>최근 4주 {x["t"]}번 중 {x["m"]}번</small></td>{cells}</tr>')
            if qd and not instead:
                top = [(n, c) for n, c in said[x["slug"]].most_common(9) if n != r["ai_name"]][:8]
                instead = (f'<h2>같은 질문에 AI가 말한 이름</h2><p class="sub">"{esc(x["text"])}"에 AI 6곳 가운데 몇 곳이 말했는지입니다.</p><div class="names">'
                           + "".join(f"<span>{esc(n)}<b>{c}곳</b></span>" for n, c in top) + "</div>")
        qhead = "<th>질문</th>" + "".join(f"<th>{esc(l)}</th>" for _, l in MODELS)
        qhtml = f'<h2>질문마다 AI 6곳의 이번 주 답</h2><p class="sub">답에서 {esc(josa(r["artist"], "이가"))} 몇 번째로 나왔는지입니다.</p>{table(qhead, "".join(qrows))}' if qrows else ""
        if r["genre_rank"]:
            kicker = ", ".join(f"{esc(g)} {t}팀 중 {k}위" for g, k, t in r["genres"]) + f', 음악 아티스트 {gen["music_total"]:,}명 중 {r["ai_rank"]:,}위'
            ai_big, ai_l = f'{r["mentions"]}번', f'{esc(josa(r["artist"], "이가"))} 오른 질문을 AI 6곳에 4주간 물은 답 {r["trials"]}번 가운데 이름이 나온 횟수'
            gr_url = f'{GR}/e/{q(r["ai_slug"])}'
        else:
            kicker = f'GenRank 음악 아티스트 {gen["music_total"]:,}명 순위에 없음'
            ai_big, ai_l = "없음", "AI 추천 음악 순위에 아직 이름이 없습니다"
            gr_url = f"{GR}/c/content-music"
        card = f'<h2>공유 카드</h2><img class="share" src="../card/{q(r["slug"])}.png" width="1200" height="630" alt="{esc(r["artist"])}: AI는 {esc(ai_text(r))}, 표는 최고 {up_int(r["max"])}배"><div class="cta"><a class="btn" href="../card/{q(r["slug"])}.png" download>그림 저장</a><button class="btn" onclick="navigator.clipboard.writeText(location.href).then(()=>this.textContent=\'주소 복사됨\')">주소 복사</button></div>' if has_card else ""
        note = f" {esc(r['note'])}." if r["note"] else ""
        pv, wk = r["prev"], ""
        if pv and (pv["genre_rank"] or pv["trials"]):
            fmt_g = lambda d: f'{esc(d["genre"])} {d["genre_total"]}팀 중 {d["genre_rank"]}위' if d["genre_rank"] else "순위에 없음"
            fmt_a = lambda d: f'{d["trials"]}번 중 {d["mentions"]}번' if d["trials"] else "없음"
            fmt_m = lambda d, tot: f'{tot:,}명 중 {d["ai_rank"]:,}위' if d["ai_rank"] else "순위에 없음"
            wrows = (f'<tr><td>장르 안 순위</td><td class="c">{fmt_g(pv)}</td><td class="c">{fmt_g(r)}</td></tr>'
                     f'<tr><td>AI의 답에 나온 횟수(최근 4주)</td><td class="c">{fmt_a(pv)}</td><td class="c">{fmt_a(r)}</td></tr>'
                     f'<tr><td>음악 아티스트 전체 순위</td><td class="c">{fmt_m(pv, gen["prev"]["music_total"])}</td><td class="c">{fmt_m(r, gen["music_total"])}</td></tr>')
            wk = (f'<h2>지난주와 견주면</h2><p class="sub">GenRank가 재는 가수와 질문은 매주 늘거나 줄어, 전체 수도 함께 적습니다.</p>'
                  + table(f'<th></th><th>{esc(gen["prev"]["week"])} 주</th><th>{esc(WEEK)} 주</th>', wrows))
        body = f"""<section class="hero"><div class="kicker">{kicker}</div>
<h1>{esc(r['artist'])}</h1><p>{esc(r['desc'])} 표 열기 <b>{esc(r['heat_label'])}</b>, AI 추천 <b>{esc(ai_text(r))}</b>.{note}</p>
<div class="pair"><div class="big hot"><div class="n">{r['listings']:,}건</div><div class="l">정가의 1.5배 이상을 부른 재판매 글. 중앙값 {r['median']}배, 열에 아홉은 {r['p90']}배 이하, 최고 {r['max']}배. 공연 {r['shows']}개, 글을 본 날짜 {r['first']}부터 {r['last']}까지</div></div>
<div class="big ai"><div class="n">{ai_big}</div><div class="l">{ai_l}</div></div></div></section>
<h2>AI 6곳은 각각 몇 번 말했나</h2><p class="sub">최근 4주 동안 이름을 말한 횟수와 물은 횟수입니다.</p><div class="chips">{''.join(chips)}</div>
{wk}{qhtml}{instead}{card}
<h2>지금 할 수 있는 일</h2><div class="next">
<a href="{GR}/proposals"><b>GenRank에 질문 제안하기</b><span>이 가수가 나올 만한 질문이 지수에 없다면 제안할 수 있습니다.</span></a>
<a href="{gr_url}"><b>GenRank에서 매주 확인하기</b><span>AI의 답은 매주 바뀝니다. 다음 주 자리를 확인하세요.</span></a>
<a href="https://ent.kocca.kr/"><b>웃돈 붙은 표 신고하기</b><span>표는 공식 예매처에서 사고, 정가보다 비싼 재판매는 신고할 수 있습니다.</span></a></div>
<div class="cta"><a class="btn" href="../index.html#rank">가수 {len(rows)}명 전체</a></div>"""
        desc = f"{r['artist']} AI 추천 순위: {ai_text(r)}. 표 재판매 글 {r['listings']:,}건, 최고 {up_int(r['max'])}배. GPT, Claude, Gemini, 네이버 AI가 각각 어떻게 답했는지 봅니다."
        path = f"a/{r['slug']}.html"
        (SITE / path).write_text(page(f"{r['artist']} AI 추천 순위와 실제 인기 | {NAME}", desc, body, path, depth=1, image=f"card/{r['slug']}.png" if has_card else None), encoding="utf-8")
        pages.append(path)

    # AI가 읽는 출처
    dom = {}
    for s, qd in gen["questions"].items():
        for resp in qd["responses"]:
            for k in resp["domains"]:
                d = dom.setdefault(k, {"n": 0, "models": set()})
                d["n"] += 1
                d["models"].add(MODEL_NAME.get(resp["model_id"], resp["model_id"]))
    answers = sum(len(qd["responses"]) for qd in gen["questions"].values())
    drows = "".join(
        f'<tr><td class="no">{i}</td><td><b>{esc(k)}</b></td><td class="c">{d["n"]}</td><td class="h">{esc(", ".join(sorted(d["models"])))}</td></tr>'
        for i, (k, d) in enumerate(sorted(dom.items(), key=lambda x: -x[1]["n"])[:30], 1))
    qlist = "".join(f'<span>{esc(qd["text"])}</span>' for qd in gen["questions"].values())
    body = f"""<section class="hero"><div class="kicker">AI가 읽는 출처</div><h1>AI는 누구 글을 읽고 가수를 추천할까</h1>
<p>가수들이 오른 질문 {len(gen['questions'])}개에 AI 6곳이 내놓은 답 {answers}개에서, 답과 함께 내놓은 출처를 모았습니다. AI가 가수를 말할 때 어떤 곳을 참고하는지 보입니다.</p></section>
{table('<th></th><th>출처</th><th>인용한 답 수</th><th class="h">인용한 AI</th>', drows)}
<h2>모은 질문</h2><div class="names">{qlist}</div>
<div class="cta"><a class="btn fill" href="{GR}/sources">GenRank 출처 전체 보기</a><a class="btn" href="index.html">첫 화면</a></div>"""
    if gen.get("questions_missing"):
        body += f'<p class="sub" style="margin-top:20px">이번 주는 가수들이 오른 질문 {gen["questions_total"]}개 가운데 {len(gen["questions"])}개의 답을 실었습니다. 나머지는 다음 갱신 때 싣습니다.</p>'
    (SITE / "sources.html").write_text(page(f"AI가 읽는 출처: K-Pop 추천의 근거 | {NAME}", f"AI 6곳이 K-Pop 가수를 추천할 때 근거로 든 매체 {len(dom)}곳을 인용 횟수 순으로 모았습니다.", body, "sources.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("sources.html")

    # 어떻게 쟀나
    body = f"""<section class="hero"><div class="kicker">어떻게 쟀나</div><h1>두 숫자를 나란히 놓는 법</h1>
<p>한쪽은 AI가 누구를 추천하는가, 다른 쪽은 팬이 어느 공연 표를 얼마에 찾는가입니다.</p></section>
<div class="cols"><div class="box"><h3>AI 추천</h3><p><a href="{GR}">GenRank.com</a>이 같은 질문을 AI 6곳(GPT, Claude, Gemini, 구글 AI 개요, 네이버 AI 브리핑, 네이버 AI 탭)에 매주 묻고, 답에 나온 이름을 셉니다. 여기서는 {esc(WEEK)} 주 순위와 최근 4주 답을 씁니다. "N번 중 M번"은 그 가수가 오른 질문의 답 N개 가운데 이름이 나온 답 M개입니다.</p></div>
<div class="box"><h3>표 열기</h3><p>{period} 올라온 공연 표 재판매 글 가운데, 정가의 1.5배 이상을 부른 글 {sum(r['listings'] for r in rows):,}건을 가수별로 묶었습니다. 글 수와 웃돈 중앙값을 가수 {len(rows)}명 사이에서 견주어 0에서 100 사이 점수로 만들고 네 등급으로 나눴습니다. 값은 글에 적힌 부른 값입니다.</p></div></div>
<h2>틈</h2><p class="sub">표 열기 점수에서 AI 추천 점수를 뺀 값입니다. AI 추천 점수는 장르 안 순위를 100점으로 바꾼 값(1위가 100점)입니다. 틈이 클수록 표는 뜨거운데 AI는 덜 말합니다.</p>
<p class="sub">같은 기간에 본 글은 모두 {tickets["total"]:,}건입니다. 그중 뮤지컬 {tickets["musical"]:,}건과 가수를 정할 수 없는 글(축제, 여러 가수가 함께 서는 공연 등) {tickets["unmatched"]:,}건은 뺐습니다. 가수별 값은 가운데 값(중앙값), 열에 아홉이 그 아래인 값, 가장 높은 값 세 가지로 적습니다.</p>
<h2>갱신</h2><p class="sub">GenRank 지수가 바뀌는 주마다 다시 만듭니다. 지난주 값을 함께 남겨 두고 이번 주 값 옆에 적습니다. 장르에 든 팀 수가 주마다 달라, 자리가 움직였는지는 장르 안에서 앞에서 몇 퍼센트 자리인지로 견줍니다. 가수 묶음은 공연 이름으로 나누며, 유닛 공연은 그룹 순위와 맞댔습니다.</p>
<div class="cta"><a class="btn fill" href="{GR}">GenRank.com</a><a class="btn" href="index.html">첫 화면</a></div>"""
    (SITE / "method.html").write_text(page(f"어떻게 쟀나 | {NAME}", "AI 추천과 표 열기를 어떻게 쟀고 틈을 어떻게 계산했는지 적었습니다.", body, "method.html"), encoding="utf-8")
    pages.append("method.html")

    root = urllib.parse.urlparse(BASE_URL).path.rstrip("/") + "/"  # 어느 깊이에서 열려도 깨지지 않게 뿌리 경로로
    (SITE / "404.html").write_text(page(f"찾는 쪽이 없습니다 | {NAME}", "찾는 쪽이 없습니다.", f'<section class="hero"><h1>찾는 쪽이 없습니다</h1><div class="cta"><a class="btn fill" href="{root}index.html">첫 화면으로</a></div></section>', "404.html", up=root), encoding="utf-8")
    robots = "User-agent: *\nAllow: /\n"
    if BASE_URL:
        robots += f"Sitemap: {BASE_URL}/sitemap.xml\n"
        urls = "".join(f"<url><loc>{BASE_URL}/{q(p)}</loc><lastmod>{WEEK}</lastmod></url>" for p in pages)
        (SITE / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
    (SITE / "robots.txt").write_text(robots, encoding="utf-8")
    need = ["index.html", "sources.html", "method.html", "style.css"] + [f"a/{r['slug']}.html" for r in rows]
    lost = [p for p in need if not (SITE / p).exists() or (SITE / p).stat().st_size < 200]
    if lost:
        raise SystemExit(f"빌드 검사 실패: {lost[:5]}")
    shutil.rmtree(final, ignore_errors=True)
    SITE.rename(final)
    SITE = final
    print("pages", len(pages), "| 순위:", [(r["artist"], r["gap"]) for r in ranked[:6]], "| 맞은:", [r["artist"] for r in agree], "| 출처", len(dom))


if __name__ == "__main__":
    main()
