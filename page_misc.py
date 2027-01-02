# -*- coding: utf-8 -*-
"""AI가 읽는 출처, 어떻게 쟀나 쪽과 화면 스크립트가 읽는 data.json, 주간 피드 feed.xml, 달력 weekly.ics."""
from sitelib import *


def build_sources(c):
    tickets, gen, rows, ranked, unranked, agree, lead, period, said, pages, SITE, WEEK = c.tickets, c.gen, c.rows, c.ranked, c.unranked, c.agree, c.lead, c.period, c.said, c.pages, c.site, c.week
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
    qlist = "".join(f'<a href="{GR}/q/{q(s)}">{esc(qd["text"])}</a>' for s, qd in gen["questions"].items())
    body = f"""<section class="hero"><div class="kicker">AI가 읽는 출처</div><h1>AI는 누구 글을 읽고 가수를 추천할까</h1>
<p>가수들이 오른 질문 {len(gen['questions'])}개에 AI 6곳이 내놓은 답 {answers}개에서, 답과 함께 내놓은 출처를 모았습니다. AI가 가수를 말할 때 어떤 곳을 참고하는지 보입니다.</p></section>
{table('<th></th><th>출처</th><th>인용한 답 수</th><th class="h">인용한 AI</th>', drows)}
<h2>모은 질문</h2><p class="sub">질문을 누르면 GenRank의 그 질문 쪽으로 갑니다.</p><div class="names">{qlist}</div>
<div class="cta"><a class="btn fill" href="{GR}/sources">GenRank 출처 전체 보기</a><a class="btn" href="index.html">첫 화면</a></div>"""
    if gen.get("questions_missing"):
        body += f'<p class="sub" style="margin-top:20px">이번 주는 가수들이 오른 질문 {gen["questions_total"]}개 가운데 {len(gen["questions"])}개의 답을 실었습니다. 나머지는 다음 갱신 때 싣습니다.</p>'
    (SITE / "sources.html").write_text(page(f"AI가 읽는 출처: 가수 추천의 근거 | {NAME}", f"AI 6곳이 가수를 추천할 때 근거로 든 매체 {len(dom)}곳을 인용 횟수 순으로 모았습니다.", body, "sources.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("sources.html")
    return dom


def build_method(c):
    tickets, gen, rows, ranked, unranked, agree, lead, period, said, pages, SITE, WEEK = c.tickets, c.gen, c.rows, c.ranked, c.unranked, c.agree, c.lead, c.period, c.said, c.pages, c.site, c.week
    body = f"""<section class="hero"><div class="kicker">어떻게 쟀나</div><h1>두 숫자를 나란히 놓는 법</h1>
<p>한쪽은 AI가 누구를 추천하는가, 다른 쪽은 팬이 어느 공연 표를 얼마에 찾는가입니다.</p></section>
<div class="cols"><div class="box"><h3>AI 추천</h3><p><a href="{GR}">GenRank.com</a>이 같은 질문을 AI 6곳(GPT, Claude, Gemini, 구글 AI 개요, 네이버 AI 브리핑, 네이버 AI 탭)에 매주 묻고, 답에 나온 이름을 셉니다. 여기서는 {esc(WEEK)} 주 순위와 최근 4주 답을 씁니다. "N번 중 M번"은 그 가수가 오른 질문의 답 N개 가운데 이름이 나온 답 M개입니다.</p></div>
<div class="box"><h3>표 열기</h3><p>{period} 올라온 공연 표 재판매 글 가운데, 정가의 1.5배 이상을 부른 글 {sum(r['listings'] for r in rows):,}건을 가수별로 묶었습니다. 글 수와 웃돈 중앙값을 가수 {len(rows)}명 사이에서 견주어 0에서 100 사이 점수로 만들고 네 등급으로 나눴습니다. 값은 글에 적힌 부른 값입니다.</p></div></div>
<h2>틈</h2><p class="sub">표 열기 점수에서 AI 추천 점수를 뺀 값입니다. AI 추천 점수는 장르 안 순위를 100점으로 바꾼 값(1위가 100점)입니다. 틈이 클수록 표는 뜨거운데 AI는 덜 말합니다.</p>
<p class="sub">같은 기간에 본 글은 모두 {tickets["total"]:,}건입니다. 그중 뮤지컬 {tickets["musical"]:,}건과 가수를 정할 수 없는 글(축제, 여러 가수가 함께 서는 공연 등) {tickets["unmatched"]:,}건은 뺐습니다. 가수별 값은 가운데 값(중앙값), 열에 아홉이 그 아래인 값, 가장 높은 값 세 가지로 적습니다.</p>
<h2>맞히기 문제</h2><p class="sub">문제는 손으로 적지 않고 매주 위 두 숫자에서 만듭니다. 표를 보고 AI 맞히기는 같은 질문에 오른 두 가수 가운데 재판매 글이 3배 이상 많은 쪽과 적은 쪽을 놓고, AI가 더 자주 말한 쪽을 고릅니다. AI를 보고 웃돈 쪽 맞히기는 AI 언급이 4번 이상 차이 나고 웃돈 가운데 값이 0.4배 이상 차이 나는 두 가수를 놓고, 웃돈이 더 높은 쪽을 고릅니다. 웃돈 눈금은 한 가수의 웃돈 가운데 값을 눈금으로 맞히며 0.5배 안쪽이면 맞은 것으로 칩니다.</p>
<h2>갱신</h2><p class="sub">GenRank 지수가 바뀌는 주마다 다시 만듭니다. 지난주 값을 함께 남겨 두고 이번 주 값 옆에 적습니다. 장르에 든 팀 수가 주마다 달라, 자리가 움직였는지는 장르 안에서 앞에서 몇 퍼센트 자리인지로 견줍니다. 가수 묶음은 공연 이름으로 나누며, 유닛 공연은 그룹 순위와 맞댔습니다.</p>
<div class="cta"><a class="btn fill" href="{GR}">GenRank.com</a><a class="btn" href="index.html">첫 화면</a></div>"""
    (SITE / "method.html").write_text(page(f"어떻게 쟀나 | {NAME}", "AI 추천과 표 열기를 어떻게 쟀고 틈을 어떻게 계산했는지 적었습니다.", body, "method.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("method.html")


def build_outputs(c):
    tickets, gen, rows, ranked, unranked, agree, lead, period, said, pages, SITE, WEEK = c.tickets, c.gen, c.rows, c.ranked, c.unranked, c.agree, c.lead, c.period, c.said, c.pages, c.site, c.week
    moved, prev_week = c.moved, c.prev_week
    # 화면 스크립트가 읽는 값(쪽에 이미 보이는 가수별 값만)
    pv = lambda d: {"g": d["genre"], "gr": d["genre_rank"], "gt": d["genre_total"], "m": d["mentions"], "t": d["trials"]}
    arts = []
    for r in rows:
        tq = max(r["questions"], key=lambda x: x["rate"]) if r["questions"] else None
        arts.append({"n": r["artist"], "s": r["slug"], "l": r["listings"], "max": up_int(r["max"]), "heat": r["heat"], "hl": r["heat_label"], "ai": r["ai_pct"], "gap": r["gap"],
                     "g": r["genre"], "gk": r["genre_key"], "gr": r["genre_rank"], "gt": r["genre_total"], "m": r["mentions"], "t": r["trials"], "e": r["ai_slug"] if r["genre_rank"] else None,
                     "md": [[l, *r["models"].get(mid, [0, 0])] for mid, l in MODELS], "q": tq["text"] if tq else None,
                     "p": pv(r["prev"]) if r["prev"] and (r["prev"]["genre_rank"] or r["prev"]["trials"]) else None})
    (SITE / "data.json").write_text(json.dumps({"week": WEEK, "prev": prev_week, "artists": arts}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    home = BASE_URL or "."
    items = "".join(f'<li>{esc(r["artist"])}: {esc(r["genre"])} {r["prev"]["genre_total"]}팀 중 {r["prev"]["genre_rank"]}위에서 {r["genre_total"]}팀 중 {r["genre_rank"]}위</li>' for r in moved)
    summary = (f'<p>AI에게 {lead["trials"]}번 물어 {esc(lead["artist"])} 이름은 {lead["mentions"]}번 나왔고, 같은 때 표는 최고 {up_int(lead["max"])}배에 불렸습니다.</p>'
               + (f"<p>지난주와 견주어 자리가 크게 움직인 가수</p><ul>{items}</ul>" if items else "") + "<p>출처: GenRank.com</p>")
    (SITE / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>{esc(NAME)} 주간 갱신</title><id>{esc(home)}/</id>'
                                   f'<link href="{esc(home)}/"/><link rel="self" href="{esc(home)}/feed.xml"/><updated>{WEEK}T00:00:00+09:00</updated><author><name>{esc(NAME)}</name></author>'
                                   f'<entry><title>{WEEK} 주: {esc(lead["artist"])} AI {lead["trials"]}번 중 {lead["mentions"]}번, 표는 최고 {up_int(lead["max"])}배</title><id>{esc(home)}/#{WEEK}</id>'
                                   f'<link href="{esc(home)}/"/><updated>{WEEK}T00:00:00+09:00</updated><content type="html">{esc(summary)}</content></entry></feed>', encoding="utf-8")
    ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ai-missed//weekly//KO", "BEGIN:VEVENT", "UID:weekly@ai-missed", "DTSTAMP:20261227T000000Z",
           "DTSTART:20270106T000000Z", "DURATION:PT10M", "RRULE:FREQ=WEEKLY;BYDAY=WE", f"SUMMARY:{NAME} 이번 주 값 확인",
           f"DESCRIPTION:AI의 답은 매주 바뀝니다. 내 가수의 이번 주 자리를 확인합니다. {home}/", f"URL:{home}/", "END:VEVENT", "END:VCALENDAR"]
    (SITE / "weekly.ics").write_text("\r\n".join(ics) + "\r\n", encoding="utf-8")
