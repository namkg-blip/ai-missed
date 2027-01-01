# -*- coding: utf-8 -*-
"""가수 쪽(a/가수이름.html, 가수마다 주소와 제목, 설명, 공유 그림이 따로): 지금 할 수 있는 일, AI 6곳별 횟수, 지난주 비교, 질문마다의 답, 공유 카드."""
from sitelib import *
from page_home import next_step


def build_artists(c):
    tickets, gen, rows, ranked, unranked, agree, lead, period, said, pages, SITE, WEEK = c.tickets, c.gen, c.rows, c.ranked, c.unranked, c.agree, c.lead, c.period, c.said, c.pages, c.site, c.week
    for r in rows:
        has_card = make_card(r, SITE / "card" / f"{r['slug']}.png")
        if not has_card and os.environ.get("CI"):
            raise SystemExit("공유 카드 생성 실패: 글꼴(CARD_FONT) 확인")
        chips = []
        for mid, label in MODELS:
            m, t = r["models"].get(mid, [0, 0])
            chips.append(f'<div class="chip {"hit" if m else "zero"}"><b>{esc(label)}</b><span>{m}</span> / {t}번</div>' if t else f'<div class="chip zero"><b>{esc(label)}</b><span style="font-size:16px">물은 질문 없음</span></div>')
        qrows, instead = [], ""
        for x in sorted(r["questions"], key=lambda x: -x["rate"]):
            qd = gen["questions"].get(x["slug"])
            cells = ""
            if qd:
                by_model = {resp["model_id"]: {e["name"]: e["rank"] for e in resp["entities"]} for resp in qd["responses"]}
                for mid, _ in MODELS:
                    rk = by_model.get(mid, {}).get(r["ai_name"])
                    cells += f'<td class="c {"hit" if rk else "zero"}" data-l="{esc(MODEL_NAME[mid])}">{str(rk) + "번째" if rk else "없음"}</td>'
            else:
                cells = '<td class="c zero" colspan="6">이번 주 답변은 다음 갱신 때 싣습니다</td>'
            qrows.append(f'<tr><td><a href="{GR}/q/{q(x["slug"])}">{esc(x["text"])}</a><small>최근 4주 {x["t"]}번 중 {x["m"]}번, 누르면 GenRank의 이 질문 쪽으로 갑니다</small></td>{cells}</tr>')
            if qd and not instead:
                top = [(n, c) for n, c in said[x["slug"]].most_common(9) if n != r["ai_name"]][:8]
                instead = (f'<h2>같은 질문에 AI가 말한 이름</h2><p class="sub">"{esc(x["text"])}"에 AI 6곳 가운데 몇 곳이 말했는지입니다.</p><div class="names">'
                           + "".join(f"<span>{esc(n)}<b>{c}곳</b></span>" for n, c in top) + "</div>")
        qhead = "<th>질문</th>" + "".join(f"<th>{esc(l)}</th>" for _, l in MODELS)
        qhtml = f'<h2>질문마다 AI 6곳의 이번 주 답</h2><p class="sub">답에서 {esc(josa(r["artist"], "이가"))} 몇 번째로 나왔는지입니다.</p>{table(qhead, "".join(qrows), "qt")}' if qrows else ""
        if r["genre_rank"]:
            kicker = ", ".join(f'<a href="{GR}/c/{q(gk)}">{esc(g)} {t}팀 중 {k}위</a>' for g, k, t, gk in r["genres"]) + f', 음악 아티스트 {gen["music_total"]:,}명 중 {r["ai_rank"]:,}위'
            ai_big, ai_l = f'{r["mentions"]}번', f'{esc(josa(r["artist"], "이가"))} 오른 질문을 AI 6곳에 4주간 물은 답 {r["trials"]}번 가운데 이름이 나온 횟수'
            gr_url = f'{GR}/e/{q(r["ai_slug"])}'
        else:
            kicker = f'<a href="{GR}/c/content-music">GenRank 음악 아티스트 {gen["music_total"]:,}명</a> 순위에 없음'
            ai_big, ai_l = "없음", "AI 추천 음악 순위에 아직 이름이 없습니다"
            gr_url = f"{GR}/c/content-music"
        note = f" {esc(r['note'])}." if r["note"] else ""
        snap = esc(json.dumps({"n": r["artist"], "week": WEEK, "g": r["genre"], "gr": r["genre_rank"], "gt": r["genre_total"], "m": r["mentions"], "t": r["trials"]}, ensure_ascii=False))
        share_text = esc(f'{r["artist"]}: AI는 {ai_text(r) if r["trials"] else "아직 모름"}, 표는 최고 {up_int(r["max"])}배. 출처: GenRank.com')
        topq = max(r["questions"], key=lambda x: x["rate"]) if r["questions"] else None
        silent = [l for mid, l in MODELS if r["models"].get(mid, [0, 0])[1] and not r["models"][mid][0]]
        miss = (f'<p class="sub" style="margin-top:14px">최근 4주 동안 한 번도 말하지 않은 곳: <b>{esc(", ".join(silent))}</b>. AI가 어떤 글을 읽고 답하는지는 <a href="../sources.html">AI가 읽는 출처</a>에서 볼 수 있습니다.</p>'
                if silent and r["genre_rank"] else "")
        if topq:
            ask = f"""<div class="ask"><b>AI에게 직접 물어보기</b><q>{esc(topq['text'])}</q><span>GenRank가 AI 6곳에 매주 묻는 질문입니다. 같은 질문을 지금 물어 답에 {esc(josa(r['artist'], '이가'))} 나오는지 확인합니다.</span>
<div class="cta"><button class="btn fill" type="button" data-copy="{esc(topq['text'])}">질문 복사</button><a class="btn" href="https://search.naver.com/search.naver?query={q(topq['text'])}" rel="noopener">네이버에 묻기</a><a class="btn" href="https://www.google.com/search?q={q(topq['text'])}" rel="noopener">구글에 묻기</a><a class="btn" href="{GR}/q/{q(topq['slug'])}">GenRank의 이 질문</a></div></div>"""
        else:
            prop = f'{r["artist"]} 같은 가수가 답에 나올 만한 질문을 제안합니다: "요즘 콘서트 표 구하기 가장 어려운 가수는?"'
            ask = f"""<div class="ask"><b>GenRank에 질문 제안하기</b><q>요즘 콘서트 표 구하기 가장 어려운 가수는?</q><span>{esc(josa(r['artist'], '은는'))} 아직 AI 추천 순위에 없습니다. 이 가수가 나올 만한 질문을 지수에 넣어 달라고 제안할 수 있습니다.</span>
<div class="cta"><button class="btn fill" type="button" data-copy="{esc(prop)}">제안 글 복사</button><a class="btn" href="{GR}/proposals">GenRank 제안 쪽 열기</a></div></div>"""
        acts = f'<div class="cta" style="margin:0 0 14px"><button class="btn fill" type="button" data-save="{snap}">내 가수로 저장</button><button class="btn" type="button" data-share="{share_text}">결과 공유</button><a class="btn" href="../feed.xml">매주 피드로 받기</a></div>'
        card = f'<h2>공유 카드</h2><img class="share" src="../card/{q(r["slug"])}.png" width="1200" height="630" alt="{esc(r["artist"])}: AI는 {esc(ai_text(r))}, 표는 최고 {up_int(r["max"])}배"><div class="cta"><a class="btn" href="../card/{q(r["slug"])}.png" download>그림 저장</a><button class="btn" type="button" data-share="{share_text}">카드와 함께 공유</button><button class="btn" type="button" data-copy="">주소 복사</button></div>' if has_card else ""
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
<h1>{esc(r['artist'])}</h1><p>{esc(r['desc']) + ' ' if r['desc'] else ''}표 열기 <b>{esc(r['heat_label'])}</b>, AI 추천 <b>{esc(ai_text(r))}</b>.{note}</p>
<div class="pair"><div class="big hot"><div class="n">{r['listings']:,}건</div><div class="l">정가의 1.5배 이상을 부른 재판매 글. 중앙값 {r['median']}배, 열에 아홉은 {r['p90']}배 이하, 최고 {r['max']}배. 공연 {r['shows']}개, 글을 본 날짜 {r['first']}부터 {r['last']}까지</div></div>
<div class="big ai"><div class="n">{ai_big}</div><div class="l">{ai_l}</div></div></div></section>
<h2>지금 할 수 있는 일</h2><p class="sub">저장해 두면 다음에 열 때 첫 화면 맨 위에 이 가수의 그 주 자리가 먼저 보입니다.</p>
<p class="nextstep">{next_step(r, "../")}</p>
{acts}{ask}
<h2>AI 6곳은 각각 몇 번 말했나</h2><p class="sub">최근 4주 동안 이름을 말한 횟수와 물은 횟수입니다. 값은 <a href="{gr_url}">GenRank의 {esc(r['artist'] if r['genre_rank'] else '음악 아티스트')} 쪽</a>에서 왔습니다.</p><div class="chips">{''.join(chips)}</div>{miss}
{wk}{qhtml}{instead}{card}
<h2>더 할 수 있는 일</h2><div class="next">
<a href="{GR}/proposals"><b>GenRank에 질문 제안하기</b><span>이 가수가 나올 만한 질문이 지수에 없다면 제안할 수 있습니다.</span></a>
<a href="{gr_url}"><b>GenRank에서 매주 확인하기</b><span>AI의 답은 매주 바뀝니다. 다음 주 자리를 확인하세요.</span></a>
<a href="https://ent.kocca.kr/"><b>웃돈 붙은 표 신고하기</b><span>표는 공식 예매처에서 사고, 정가보다 비싼 재판매는 신고할 수 있습니다.</span></a></div>
<div class="cta"><a class="btn" href="../artists.html#rank">가수 {len(rows)}명 전체</a></div>"""
        desc = f"{r['artist']} AI 추천 순위: {ai_text(r)}. 표 재판매 글 {r['listings']:,}건, 최고 {up_int(r['max'])}배. GPT, Claude, Gemini, 네이버 AI가 각각 어떻게 답했는지 봅니다."
        path = f"a/{r['slug']}.html"
        (SITE / path).write_text(page(f"{r['artist']} AI 추천 순위와 실제 인기 | {NAME}", desc, body, path, depth=1, image=f"card/{r['slug']}.png" if has_card else None), encoding="utf-8")
        pages.append(path)
