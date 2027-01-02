# -*- coding: utf-8 -*-
"""쪽들이 함께 쓰는 값과 도구: 데이터 읽기, 점수 계산(build_rows), 산점도, 쪽 틀(page), 순위표 줄, 사례 칸, 공유 카드.
원래 설명: 정적 사이트 생성기. data/tickets.json(가수별 표 집계) + data/genrank.json(GenRank 주간 값)으로 site/ 를 만든다.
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
    out["genres"] = sorted([(c["name_ko"], c["rank"], c["total"], c["key"]) for c in l3], key=lambda x: x[1] / x[2])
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
    """넓은 화면용과 휴대폰용 두 그림을 함께 싣고 화면 너비에 따라 하나만 보인다."""
    return ('<div class="tw sc-w" style="padding:14px 10px 6px">' + scatter_svg(rows, marks, hot) + "</div>"
            + '<div class="tw sc-n" style="padding:10px 4px 4px">' + scatter_svg(rows, marks[:5], hot, narrow=True) + "</div>")


def scatter_svg(rows, marks, hot, narrow=False):
    """표 열기(세로)와 AI 추천(가로)을 한 그림에. 왼쪽 위가 표는 뜨거운데 AI는 덜 말하는 자리."""
    W, H, L, T, R, B = (360, 430, 40, 30, 12, 46) if narrow else (720, 440, 56, 34, 20, 52)
    X = lambda v: L + (W - L - R) * v / 100
    Y = lambda v: T + (H - T - B) * (1 - v / 100)
    out = [f'<svg viewBox="0 0 {W} {H}" role="group" aria-label="가수 {len(rows)}명의 표 열기와 AI 추천을 한 그림에 놓았습니다. 왼쪽 위에 있을수록 표는 뜨거운데 AI는 덜 말합니다." style="display:block;width:100%;height:auto">',
           f'<rect x="{X(0):.0f}" y="{Y(100):.0f}" width="{X(50) - X(0):.0f}" height="{Y(50) - Y(100):.0f}" fill="#fbe9ec"/>',
           f'<rect x="{X(0):.0f}" y="{Y(100):.0f}" width="{X(100) - X(0):.0f}" height="{Y(0) - Y(100):.0f}" fill="none" stroke="#ded6c6"/>',
           f'<line x1="{X(50):.0f}" y1="{Y(100):.0f}" x2="{X(50):.0f}" y2="{Y(0):.0f}" stroke="#ded6c6"/><line x1="{X(0):.0f}" y1="{Y(50):.0f}" x2="{X(100):.0f}" y2="{Y(50):.0f}" stroke="#ded6c6"/>',
           f'<text x="{X(0):.0f}" y="{T - 12}" font-size="13" font-weight="700" fill="#e4002b">{"표는 뜨겁고 AI는 덜 말함" if narrow else "표는 뜨거운데 AI는 덜 말함"}</text>',
           f'<text x="{X(100):.0f}" y="{T - 12}" font-size="13" fill="#6b645a" text-anchor="end">{"AI도 말함" if narrow else "표도 뜨겁고 AI도 말함"}</text>',
           f'<text x="{X(50):.0f}" y="{H - 12}" font-size="13" fill="#6b645a" text-anchor="middle">{"AI 추천 점수 (오른쪽일수록 앞)" if narrow else "AI 추천 점수 (오른쪽일수록 AI가 앞에서 말함)"}</text>',
           f'<text x="{11 if narrow else 16}" y="{Y(50):.0f}" font-size="13" fill="#6b645a" text-anchor="middle" transform="rotate(-90 {11 if narrow else 16} {Y(50):.0f})">표 열기 점수</text>']
    for v in (0, 50, 100):
        out.append(f'<text x="{X(v):.0f}" y="{Y(0) + 16:.0f}" font-size="12" fill="#6b645a" text-anchor="middle">{v}</text><text x="{L - 8}" y="{Y(v) + 4:.0f}" font-size="12" fill="#6b645a" text-anchor="end">{v}</text>')
    shown, kept = [], []  # 이름표가 겹치면 뒤의 것은 적지 않는다
    for r in marks:
        x, y = X(r["ai_pct"]), Y(r["heat"])
        if all(abs(y - b) >= 20 or abs(x - a) >= (150 if narrow else 130) for a, b in shown):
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
            right = r["ai_pct"] < (66 if narrow else 70)
            label = f'<text x="{x + (11 if right else -11):.1f}" y="{y + 5:.1f}" font-size="14" font-weight="700" fill="#16130f" text-anchor="{"start" if right else "end"}" paint-order="stroke" stroke="#fffdf8" stroke-width="4">{esc(r["artist"])}</text>'
        tip = f'{r["artist"]}: 표 열기 {r["heat"]}점, AI 추천 {r["ai_pct"]}점'
        out.append(f'<a href="a/{q(r["slug"])}.html" aria-label="{esc(tip)}"><title>{esc(tip)}</title>{dot}{label}</a>')
    out.append("</svg>")
    return "".join(out)

WEEK = ""  # build_site.main 이 이번 측정 주를 넣는다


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
<link rel="alternate" type="application/atom+xml" title="{NAME} 주간 갱신" href="{up}feed.xml">
<link rel="icon" href="{FAVICON}"><link rel="stylesheet" href="{up}style.css"><script src="{up}app.js" defer></script></head>
<body data-up="{up}" data-week="{esc(WEEK)}"><div class="wrap">
<header class="top"><a class="logo" href="{up}index.html">AI가 <b>놓친 인기</b></a><nav><a href="{up}index.html">맞히기</a><a href="{up}findings.html">찾은 것</a><a href="{up}artists.html">가수 자료</a><a href="{up}sources.html">AI가 읽는 출처</a><a href="{up}method.html">어떻게 쟀나</a></nav></header>
<main>
<div id="notice"></div>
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
        cap = (f'<a href="{GR}/c/{q(r["genre_key"])}">{esc(r["genre"])} {r["genre_total"]}팀</a> 중 {r["genre_rank"]}위, {esc(ai_text(r))}' if r["genre_rank"]
               else f'<a href="{GR}/c/content-music">AI 추천 음악 순위</a>에 없음')
        if step_text(r):
            cap += f'<br>{step_text(r)}'
        if r["ai_slug"]:
            cap += f' <a class="gl" href="{GR}/e/{q(r["ai_slug"])}">GenRank에서 {esc(r["artist"])} 보기</a>'
        gap_cell = f'<span class="gap {"pos" if r["gap"] > 0 else ""}">{r["gap"]:+d}</span>' if r["genre_rank"] else '<span class="cap">순위 밖</span>'
        out.append(f"""<tr class="row" data-g="{esc(r['genre'] or '')}"><td class="no">{i}</td><td class="name"><a href="a/{q(r['slug'])}.html">{esc(r['artist'])}</a><small>{esc(r['genre'] or '음악')}{', ' + esc(r['note']) if r['note'] else ''}</small></td>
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
