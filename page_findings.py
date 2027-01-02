# -*- coding: utf-8 -*-
"""이번 주 찾은 것(findings.html)과 첫 화면에 싣는 요약 칸.

문장과 숫자를 손으로 적지 않는다. 매주 data/tickets.json(표 집계)과 data/genrank.json(GenRank 주간 값)에서 다시 센다.
- 표가 많이 나온 가수와 적게 나온 가수의 AI 언급률 견주기, 두 순서의 상관계수(rank_corr)
- 웃돈이 높은 가수 가운데 AI가 모르거나 거의 말하지 않는 가수
- AI가 답의 근거로 든 출처 가운데 예매처가 차지하는 몫
- AI마다 한 번도 말하지 않은 가수 수, 한 곳만 말한 가수, 지난주보다 자리가 내려간 가수
"""
import statistics

from sitelib import *

TICKET_SITES = ("ticket", "interpark", "nol.yanolja")  # 출처 주소에 이 글자가 있으면 예매처로 센다
LOW = 0.15  # AI가 거의 말하지 않는다고 보는 언급률
PREMIUM = 3  # 웃돈 중앙값이 이 배수 이상이면 웃돈이 높은 가수


def rank_corr(a, b):
    """두 값의 순위 상관계수(스피어만). 1 이면 같은 순서, 0 이면 무관, -1 이면 거꾸로."""
    def rk(v):
        order, out, i = sorted(range(len(v)), key=lambda i: v[i]), [0] * len(v), 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return out
    ra, rb = rk(a), rk(b)
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / den if den else 0.0


def find_all(c):
    """찾은 것 목록. 한 건은 (큰 숫자, 제목, 풀이, 근거 링크 html)."""
    rows, gen = c.rows, c.gen
    rate = lambda r: r["mentions"] / r["trials"] if r["trials"] else 0
    pct = lambda x: f"{round(100 * x)}%"
    names = lambda rs: ", ".join(f'<a href="a/{q(r["slug"])}.html">{esc(r["artist"])}</a>' for r in rs)
    known = [r for r in rows if r["trials"]]
    absent = [r for r in rows if not r["trials"]]
    out = []

    # 1. 표가 많이 나온 가수라고 AI가 더 말하지 않는다
    by_l = sorted(known, key=lambda r: -r["listings"])
    k = len(by_l) // 4
    top, bot = statistics.median(map(rate, by_l[:k])), statistics.median(map(rate, by_l[-k:]))
    corr = rank_corr([r["listings"] for r in known], [rate(r) for r in known])
    out.append((f"{pct(top)} 대 {pct(bot)}", "표가 많이 나온 가수라고 AI가 더 자주 말하지 않습니다",
                f'재판매 글이 가장 많은 {k}명의 AI 언급률 가운데 값은 {pct(top)}, 가장 적은 {k}명은 {pct(bot)}입니다. 가수 {len(known)}명의 재판매 글 수 순서와 AI 언급률 순서의 상관계수는 {corr:+.2f}입니다(1이면 같은 순서, 0이면 무관).',
                f'글이 가장 많은 쪽: {names(by_l[:3])}'))

    # 같은 질문에 오른 두 가수: AI가 더 자주 말한 쪽의 웃돈이 더 낮다(게임의 웃돈 쪽 문제와 같은 짝)
    pairs = getattr(c, "pairs", [])
    if pairs:
        rev = [d for d in pairs if d["miss"]]
        ex = max(rev, key=lambda d: d["b"]["med"] - d["a"]["med"]) if rev else None
        out.append((f"{len(rev)} / {len(pairs)}쌍", f"같은 질문에 오른 두 가수 {len(pairs)}쌍 가운데 {len(rev)}쌍({round(100 * len(rev) / len(pairs))}%)에서, AI가 더 자주 말한 쪽의 표 웃돈이 더 낮았습니다",
                    "AI의 답을 보고 웃돈이 높은 쪽을 찍으면 이만큼 틀립니다. AI 언급이 4번 이상 차이 나고 웃돈 가운데 값이 0.4배 이상 차이 나는 짝입니다. 첫 화면 게임의 웃돈 맞히기 문제를 이 짝에서 고릅니다."
                    + (f' 예: "{esc(ex["q"])}"에 AI는 {esc(ex["a"]["n"])} {ex["a"]["m"]}번, {esc(ex["b"]["n"])} {ex["b"]["m"]}번을 말했는데 웃돈은 {ex["a"]["med"]}배와 {ex["b"]["med"]}배입니다.' if ex else ""),
                    f'<a href="index.html">문제로 풀어 보기</a>' + (f', <a href="{GR}/q/{q(ex["qs"])}">GenRank에서 이 질문 보기</a>' if ex else "")))

    # 2. 웃돈이 높은 가수일수록 AI는 모른다
    dear = sorted([r for r in rows if r["median"] >= PREMIUM], key=lambda r: -r["median"])
    gone = [r for r in dear if not r["trials"]]
    quiet = [r for r in dear if r["trials"] and rate(r) <= LOW]
    if dear:
        out.append((f"{len(gone) + len(quiet)} / {len(dear)}명", f"웃돈이 정가의 {PREMIUM}배 이상인 가수 {len(dear)}명 가운데 {len(gone) + len(quiet)}명은 AI가 모르거나 거의 말하지 않습니다",
                    f'재판매 글의 가운데 값이 정가의 {PREMIUM}배 이상인 가수입니다. {len(gone)}명은 <a href="{GR}/c/content-music">GenRank 음악 아티스트 {gen["music_total"]:,}명</a> 안에 없고, {len(quiet)}명은 AI 답 100개 가운데 {round(100 * LOW)}개 이하에만 나옵니다.',
                    (f'순위에 없음: {names(gone)}. ' if gone else "") + (f'거의 말하지 않음: {names(quiet)}' if quiet else "")))

    # 3. AI는 예매처를 읽지 않는다
    answers = [rs for qd in gen["questions"].values() for rs in qd["responses"]]
    cite = lambda keys: sum(1 for rs in answers if any(any(x in d for x in keys) for d in rs.get("domains") or []))
    t_n, b_n = cite(TICKET_SITES), cite(("blog.naver",))
    out.append((f"{t_n} / {len(answers)}편", f"AI의 답 {len(answers)}편 가운데 예매처를 근거로 든 답은 {t_n}편입니다",
                f'같은 답에서 네이버 블로그를 근거로 든 답은 {b_n}편입니다. AI가 가수를 추천하며 읽은 글에 표가 팔리는 곳은 거의 없습니다.',
                f'<a href="sources.html">AI가 읽는 출처 전체</a>, <a href="{GR}/sources">GenRank 출처</a>'))

    # 4. AI마다 빼먹는 가수 수가 다르다
    silent = sorted(((sum(1 for r in known if r["models"].get(mid, [0, 0])[1] and not r["models"][mid][0]), label) for mid, label in MODELS), reverse=True)
    worst = [l for n, l in silent if n == silent[0][0]]
    best = [l for n, l in silent if n == silent[-1][0]]
    out.append((f"{silent[0][0]}명", f'{esc(josa(", ".join(worst), "은는"))} 가수 {len(known)}명 가운데 {silent[0][0]}명을 한 번도 말하지 않았습니다',
                f'가장 적게 빼먹은 곳은 {esc(", ".join(best))}({silent[-1][0]}명)입니다. 곳마다 한 번도 말하지 않은 가수 수: ' + ", ".join(f"{esc(l)} {n}명" for n, l in silent) + ".",
                f'<a href="artists.html#rank">가수마다 AI 6곳의 횟수 보기</a>'))

    # 5. 한 곳만 아는 가수
    solo = [r for r in known if sum(1 for m in r["models"].values() if m[0]) == 1]
    if solo:
        out.append((f"{len(solo)}명", f"AI 6곳 가운데 한 곳만 말한 가수가 {len(solo)}명입니다",
                    "나머지 다섯 곳에 물으면 이 가수들의 이름은 나오지 않습니다. 어느 AI에게 묻느냐에 따라 있는 가수가 없는 가수가 됩니다.", names(solo)))

    # 6. 지난주와 견주기
    moved = [r for r in rows if r["step"] is not None]
    prev_week = (gen.get("prev") or {}).get("week")
    if moved and prev_week:
        dn, up = [r for r in moved if r["step"] < 0], [r for r in moved if r["step"] > 0]
        out.append((f"{len(dn)} / {len(moved)}명", f"지난주와 견줄 수 있는 {len(moved)}명 가운데 {len(dn)}명이 장르 안 자리에서 뒤로 밀렸습니다",
                    f'{esc(prev_week)} 주와 {esc(c.week)} 주를 견주었습니다. 앞으로 간 가수는 {len(up)}명입니다. 장르에 든 팀 수가 달라져, 앞에서 몇 퍼센트 자리인지로 셌습니다.',
                    f'가장 많이 밀린 쪽: {names(sorted(dn, key=lambda r: r["step"])[:3])}' if dn else ""))

    # 7. 순위에 아예 없는 가수
    if absent:
        out.append((f"{len(absent)} / {len(rows)}명", f"표에 웃돈이 붙은 가수 {len(rows)}명 가운데 {len(absent)}명은 AI 추천 순위에 이름이 없습니다",
                    f'<a href="{GR}/c/content-music">GenRank 음악 아티스트 순위</a> {gen["music_total"]:,}명 안에 없습니다. 이 가수가 나올 만한 질문을 <a href="{GR}/proposals">GenRank에 제안</a>할 수 있습니다.',
                    names(sorted(absent, key=lambda r: -r["listings"]))))
    return out


def build_findings(c):
    """findings.html 을 쓰고 첫 화면에 넣을 요약 칸을 돌려준다."""
    items = find_all(c)
    card = lambda i, f: (f'<li class="fd"><div class="fn">{esc(f[0])}</div><div><h3>{i}. {esc(f[1])}</h3><p>{f[2]}</p>'
                         + (f'<p class="cap">{f[3]}</p>' if f[3] else "") + "</div></li>")
    body = f"""<section class="hero"><div class="kicker">{esc(c.week)} 주 측정, 출처: <a href="{GR}">GenRank.com</a></div><h1>표 시장과 AI의 답을 맞대어 찾은 것 {len(items)}가지</h1>
<p>사람들이 웃돈을 주고 찾는 가수와 AI가 추천하는 가수는 같은 이름이 아니었습니다. {c.period} 올라온 재판매 글 {sum(r['listings'] for r in c.rows):,}건과 AI 6곳의 최근 4주 답을 가수 {len(c.rows)}명으로 맞대어 센 숫자입니다. 값이 바뀌는 주마다 다시 셉니다.</p></section>
<ol class="fds">{"".join(card(i, f) for i, f in enumerate(items, 1))}</ol>
<p class="sub">세는 법은 <a href="method.html">어떻게 쟀나</a>에, 가수마다의 값은 <a href="artists.html">가수 자료</a>에 있습니다. 표 값은 거래된 값이 아니라 재판매 글에 적힌 부른 값입니다.</p>
<div class="cta"><a class="btn fill" href="index.html">이 숫자로 만든 문제 풀기</a><a class="btn" href="{GR}/c/content-music">GenRank 음악 아티스트 순위</a></div>"""
    desc = f"{items[0][1]}. {items[2][1]}. 표 재판매 글과 AI 6곳의 {c.week} 주 답을 맞대어 찾은 것 {len(items)}가지."
    (c.site / "findings.html").write_text(page(f"표 시장과 AI의 답을 맞대어 찾은 것 {len(items)}가지 | {NAME}", desc, body, "findings.html", image=f"card/{c.lead['slug']}.png"), encoding="utf-8")
    c.pages.append("findings.html")
    c.findings = items
    top = "".join(f'<li class="fd"><div class="fn">{esc(f[0])}</div><div><h3>{esc(f[1])}</h3><p>{f[2]}</p></div></li>' for f in items[:3])
    return f"""<h2 id="found3">이번 주 찾은 것</h2><p class="sub">문제를 만든 숫자에서 나온 사실입니다. {esc(c.week)} 주 측정, 출처: <a href="{GR}">GenRank.com</a></p>
<ol class="fds">{top}</ol><div class="cta"><a class="btn" href="findings.html">찾은 것 {len(items)}가지 모두 보기</a></div>"""
