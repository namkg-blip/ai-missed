# -*- coding: utf-8 -*-
"""첫 화면(index.html)은 맞히기 게임만 싣고, 가수 자료 쪽(artists.html)에 가수 찾기 칸, 여는 순간, 사례 칸, 산점도, 지난주와 달라진 자리, 장르 거르기와 순위표, 매주 받아 보기."""
from sitelib import *


def next_step(r, up=""):
    """결과에 따라 달라지는 다음 할 일(assets/app.js 의 nextStep 과 같은 규칙)."""
    if not r["genre_rank"]:
        return f'다음 할 일: 이 가수가 답에 나올 만한 질문을 <a href="{GR}/proposals">GenRank에 제안</a>합니다.'
    silent = [l for mid, l in MODELS if r["models"].get(mid, [0, 0])[1] and not r["models"][mid][0]]
    if r["gap"] >= 10:
        who = f'한 번도 말하지 않은 곳({esc(", ".join(silent))})이 읽는 글을 ' if silent else "AI가 읽는 글을 "
        return f'다음 할 일: 같은 질문을 AI에게 직접 물어 답을 확인하고, {who}<a href="{up}sources.html">AI가 읽는 출처</a>에서 살펴봅니다.'
    return "다음 할 일: 저장해 두고 다음 주에 자리가 움직이는지 봅니다."


def result_card(r, gen, prev_week):
    """찾기 칸 아래 결과. 스크립트가 돌기 전에는 틈이 가장 큰 가수를 예로 보여 주고, 이름을 고르면 app.js 가 같은 꼴로 바꿔 그린다."""
    week = gen["week"]
    chips = "".join(f'<div class="chip {"hit" if m else "zero"}"><b>{esc(l)}</b><span>{m}</span> / {t}번</div>' for l, (m, t) in ((l, r["models"].get(mid, [0, 0])) for mid, l in MODELS))
    verdict = (f'표는 뜨거운데 AI는 덜 말합니다. 틈 +{r["gap"]}점.' if r["gap"] >= 10 else f'AI가 표 열기보다 앞에서 말합니다. 틈 {r["gap"]}점.' if r["gap"] <= -10
               else f'표 열기와 AI 추천이 비슷합니다. 틈 {r["gap"]:+d}점.')
    pv = r["prev"]
    last = (f'<p class="hint">지난주({esc(prev_week)} 주): {esc(pv["genre"])} {pv["genre_total"]}팀 중 {pv["genre_rank"]}위, AI {pv["trials"]}번 중 {pv["mentions"]}번</p>'
            if pv and pv["genre_rank"] and prev_week else "")
    snap = esc(json.dumps({"n": r["artist"], "week": week, "g": r["genre"], "gr": r["genre_rank"], "gt": r["genre_total"], "m": r["mentions"], "t": r["trials"]}, ensure_ascii=False))
    topq = max(r["questions"], key=lambda x: x["rate"]) if r["questions"] else None
    ask = (f'<button class="btn" type="button" data-copy="{esc(topq["text"])}">AI에게 물을 질문 복사</button><a class="btn" rel="noopener" href="https://search.naver.com/search.naver?query={q(topq["text"])}">네이버에 묻기</a>'
           if topq else "")
    return f"""<div class="case res"><div class="kicker">{esc(week)} 주 측정, <a href="{GR}/c/{q(r['genre_key'])}">{esc(r['genre'])} {r['genre_total']}팀</a> 중 {r['genre_rank']}위</div><h3>{esc(r['artist'])}</h3>
<p class="say">AI 6곳에 {r['trials']}번 물어 <b>{r['mentions']}번</b> 나왔습니다. 표는 최고 <b>{up_int(r['max'])}배</b>에 불렸고 재판매 글은 {r['listings']:,}건입니다.</p>
<div class="duo"><div><div class="bar hot"><i style="width:{r['heat']}%"></i></div><div class="cap">표 열기 {r['heat']}점, {esc(r['heat_label'])}</div></div><div><div class="bar ai"><i style="width:{r['ai_pct']}%"></i></div><div class="cap">AI 추천 {r['ai_pct']}점</div></div></div>
<div class="chips">{chips}</div><p class="verdict">{verdict}</p>{last}<p class="nextstep">{next_step(r)}</p>
<div class="cta"><button class="btn fill" type="button" data-save="{snap}">내 가수로 저장</button><button class="btn" type="button" data-share="{esc(r['artist'] + ': AI는 ' + ai_text(r) + ', 표는 최고 ' + str(up_int(r['max'])) + '배. 출처: GenRank.com')}" data-url="{esc((BASE_URL + '/' if BASE_URL else '') + 'a/' + q(r['slug']) + '.html')}">결과 공유</button>{ask}<a class="btn" href="a/{q(r['slug'])}.html">AI 6곳의 답 자세히</a><a class="btn" href="{GR}/e/{q(r['ai_slug'])}">GenRank에서 보기</a></div></div>"""


def build_home(c):
    tickets, gen, rows, ranked, unranked, agree, lead, period, said, pages, SITE, WEEK = c.tickets, c.gen, c.rows, c.ranked, c.unranked, c.agree, c.lead, c.period, c.said, c.pages, c.site, c.week
    prev_week = (gen.get("prev") or {}).get("week")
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
    moved_sec = (f'<h2 id="moved">지난주와 달라진 자리</h2><p class="sub">AI의 답은 매주 바뀝니다. {esc(prev_week)} 주와 견주어 장르 안 자리가 크게 움직인 가수입니다. 장르에 든 팀 수가 주마다 달라 팀 수를 함께 적었습니다. 파랑은 앞으로 간 가수, 빨강은 뒤로 간 가수입니다.</p><div class="names">{moved_html}</div>'
                 if moved and prev_week else "")
    head = '<th></th><th>가수</th><th>표 열기</th><th>AI 추천</th><th class="h">틈</th>'
    gcount = collections.Counter(r["genre"] for r in ranked)
    filt = ('<div class="pick" id="filter" role="group" aria-label="장르로 거르기" style="margin:0 0 12px"><button type="button" data-g="" aria-pressed="true">전체</button>'
            + "".join(f'<button type="button" data-g="{esc(g)}" aria-pressed="false">{esc(g)} {c}</button>' for g, c in gcount.most_common())
            + f'<span class="cap" id="fcount" aria-live="polite" style="align-self:center">전체 {len(ranked)}명</span></div>')
    agree_html = "".join(f'<a href="a/{q(r["slug"])}.html">{esc(r["artist"])}<b>{esc(r["genre"])} {r["genre_rank"]}위</b></a>' for r in agree)
    quick = "".join(f'<button type="button" data-pick="{esc(r["artist"])}">{esc(r["artist"])}</button>' for r in sorted(rows, key=lambda r: -r["listings"])[:8])
    finder = f"""<form class="find" role="search" autocomplete="off"><label for="finder">표는 뜨거운데 AI는 말하지 않는 가수를 찾습니다. 내 가수 이름을 넣어 보세요</label>
<div class="in"><input id="finder" type="search" inputmode="search" placeholder="예: {esc(lead['artist'])}" aria-controls="found"><button class="btn fill" type="submit">찾기</button></div>
<div class="pick" id="sug" aria-live="polite"></div><div class="pick">{quick}</div>
<div id="fstate" aria-live="polite"></div>
<div id="found" aria-live="polite">{result_card(lead, gen, prev_week)}</div>
<noscript><p class="state">이름 찾기는 스크립트가 켜져 있어야 움직입니다. 아래 <a href="#rank">전체 표</a>에서 가수를 골라 보세요.</p></noscript>
<p class="hint">찾은 가수를 저장해 두면, 다음에 열 때 이 화면 맨 위에 그 주의 자리와 지난번과 달라진 점이 먼저 보입니다. 값은 매주 월요일에서 수요일 사이에 바뀝니다.</p></form>"""
    when = f"""<div class="cols" style="margin-top:14px"><div class="box"><h3>예매에 실패한 날의 팬</h3><p>표는 못 구했는데 AI에게 물으면 내 가수 이름이 나오지 않을 때 엽니다. 다섯 문제를 풀어 내 가수가 얼마나 빠져 있는지 보고, 점수를 팬 모임에 올려 견줍니다.</p></div>
<div class="box"><h3>컴백 주 월요일의 기획사와 마케터</h3><p>주간 보고 전에 문제를 풀며 우리 가수가 어느 질문에서 빠지는지 보고, <a href="artists.html">가수 자료</a>에서 지난주보다 자리가 움직였는지 확인합니다. AI가 읽는 글은 <a href="sources.html">AI가 읽는 출처</a>에 있습니다.</p></div></div>"""
    alarm = f"""<h2 id="again">매주 달라진 값 받아 보기</h2><p class="sub">AI의 답은 매주 바뀝니다. 새 값이 올라오면 받아 볼 수 있습니다.</p><div class="next">
<a href="feed.xml"><b>피드로 받기</b><span>피드 읽는 앱에 이 주소를 넣으면 주마다 달라진 자리를 받습니다.</span></a>
<a href="weekly.ics" download><b>달력에 넣기</b><span>매주 수요일 아침에 확인하도록 달력 일정을 넣습니다.</span></a>
<a href="#finder"><b>내 가수 저장하기</b><span>저장한 가수는 다음에 열 때 맨 위에 먼저 보입니다.</span></a></div>"""
    body = f"""<div id="mine"></div><section class="hero">
<h1 class="small">내 가수는 AI에 몇 번 나올까</h1>
{finder}
<div class="kicker" style="margin-top:30px">{esc(hero_q)}</div>
<p class="h1">AI에게 <span class="ai">{lead['trials']}번</span> 물었습니다.<br>{esc(josa(lead['artist'], '은는'))} <span class="ai">{lead['mentions']}번</span> 나왔습니다.<br>같은 때 표는 최고 <span class="hot">{up_int(lead['max'])}배</span>에 불렸습니다.</p>
<p>AI가 말하지 않는 가수의 표에도 웃돈이 붙습니다. 재판매 글이 많이 올라온 가수 {len(rows)}명을 AI 6곳의 추천과 맞대어, AI가 아직 말하지 않는 인기를 찾아냅니다.</p>
<div class="pair"><div class="big hot"><div class="n">{lead['listings']:,}건</div><div class="l">{esc(lead['artist'])} 공연 표에 정가의 1.5배 이상을 부른 재판매 글. 중앙값 {lead['median']}배</div></div>
<div class="big ai"><div class="n">{lead['genre_rank']}위</div><div class="l">AI 추천 <a href="{GR}/c/{q(lead['genre_key'])}">{esc(lead['genre'])} {lead['genre_total']}팀</a> 중 <a href="{GR}/e/{q(lead['ai_slug'])}">{esc(lead['artist'])}</a>의 자리</div></div></div>
</section>
<h2>AI는 이렇게 답했습니다</h2><p class="sub">순위표가 아니라 실제 답을 봅니다. {case_sub}</p>
{case_html}
<h2>같은 일이 벌어진 가수</h2><p class="sub">재판매 글은 많은데 AI의 답에는 드물게 나옵니다.</p><div class="mini">{mini}</div>
<h2>한 그림으로 보면</h2><p class="sub">점 하나가 가수 한 명입니다. 왼쪽 위에 있을수록 표는 뜨거운데 AI는 덜 말합니다. 빨강은 표 열기 점수가 AI 추천 점수보다 10점 넘게 높은 가수, 파랑은 그 밖의 가수, 빈 동그라미는 AI 추천 순위에 아직 없는 가수입니다. 점을 누르면 그 가수 쪽으로 갑니다. AI 추천 순위는 <a href="{GR}/c/content-music">GenRank 음악 아티스트</a>에서 왔습니다.</p>
{scatter(rows, marks, [r for r in ranked if r["gap"] >= 10])}
{moved_sec}
<h2 id="rank">가수 {len(rows)}명 전체</h2><p class="sub">재판매 글은 많은데 AI는 덜 말하는 순서입니다. 장르 단추로 거를 수 있고, 이름을 누르면 AI 6곳이 각각 어떻게 답했는지 볼 수 있습니다.</p>
{filt}{table(head, rank_rows(ranked), "rank")}
<h2>AI 추천에 아직 이름이 없는 가수</h2><p class="sub">표는 팔리는데 <a href="{GR}/c/content-music">GenRank 음악 아티스트 {gen['music_total']:,}명</a> 안에 없습니다. 이 가수가 나올 만한 질문을 <a href="{GR}/proposals">GenRank에 제안</a>할 수 있습니다.</p>
{table(head, rank_rows(unranked), "rank")}
<h2>AI도 아는 인기</h2><p class="sub">재판매 글도 많고 AI도 앞에서 말하는 가수입니다.</p><div class="names">{agree_html}</div>
{alarm}
<p class="sub" style="margin-top:28px">{period} 올라온 재판매 글을 봤습니다. <a href="method.html">어떻게 쟀나</a></p>"""
    desc = f"AI에게 {lead['trials']}번 물어 {lead['mentions']}번 나온 {lead['artist']}, 표는 최고 {up_int(lead['max'])}배. 표가 뜨거운 가수 {len(rows)}명을 AI 6곳의 추천과 맞대 본 자료."
    (SITE / "artists.html").write_text(page(f"가수 {len(rows)}명 자료: 표 열기와 AI 추천 | {NAME}", desc, body, "artists.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("artists.html")
    # 첫 화면은 맞히기 게임만 둔다. 표, 산점도, 찾기 칸은 위의 artists.html 에 있다.
    more = f"""<h2>문제의 답이 궁금하면</h2><div class="next">
<a href="artists.html"><b>가수 {len(rows)}명 자료</b><span>문제에 나온 가수를 찾아 AI 6곳이 각각 몇 번 말했는지 봅니다.</span></a>
<a href="sources.html"><b>AI가 읽는 출처</b><span>AI가 답의 근거로 든 매체를 봅니다.</span></a>
<a href="weekly.ics" download><b>다음 주 문제 달력에 넣기</b><span>GenRank 값이 바뀌는 주마다 문제가 새로 나옵니다.</span></a></div>"""
    home = f"""{c.quiz}<div id="mine"></div>
{c.found}
<h2>누가 언제 푸나</h2>{when}
{more}
<p class="sub" style="margin-top:28px">{period} 올라온 재판매 글과 <a href="{GR}/c/content-music">GenRank 음악 아티스트 순위</a> {esc(WEEK)} 주 측정으로 문제를 만듭니다. <a href="method.html">어떻게 쟀나</a></p>"""
    hdesc = f"표를 보고 AI의 답을, AI의 답을 보고 표값을 맞히는 다섯 문제. 표는 뜨거운데 AI는 말하지 않는 가수를 찾습니다. AI 6곳의 {WEEK} 주 실제 답과 공연 표 재판매 글 {len(rows)}명분으로 매주 새로 만듭니다."
    (SITE / "index.html").write_text(page(f"{NAME}: 표는 뜨거운데 AI는 말하지 않는 가수 맞히기", hdesc, home, "index.html", image=f"card/{lead['slug']}.png"), encoding="utf-8")
    pages.append("index.html")
    c.moved, c.prev_week = moved, prev_week
