# -*- coding: utf-8 -*-
"""첫 화면의 맞히기 게임: 문제 묶음(quiz.json)과 첫 화면에 싣는 게임 칸.

문제는 손으로 적지 않고 매주 GenRank 값과 표 집계에서 만든다. 두 방향으로 맞힌다.
- 표를 보고 AI의 답 맞히기(duel): GenRank 질문 하나에 함께 오른 두 가수. 재판매 글 수를 실마리로, AI 6곳이 최근 4주 답에서 누구를 더 자주 말했는지 맞힌다.
  표가 더 뜨거운 쪽을 AI가 덜 말한 문제(miss)가 이 서비스가 찾는 "AI가 놓친 인기"다.
- AI의 답을 보고 표값 맞히기(price): 같은 질문에 오른 두 가수의 AI 언급 횟수를 실마리로, 표에 웃돈이 더 높게 붙은 쪽을 맞힌다. 답은 표 집계가 정한다.
- 웃돈 눈금(mark): 한 가수의 AI 언급 횟수를 보고, 표가 정가의 몇 배에 나왔는지 눈금을 밀어 맞힌다. 0.5배 안쪽이면 맞은 것으로 친다.
"""
from sitelib import *



def _side(r, x):
    """문제에 싣는 가수 한 명의 값."""
    return {"n": r["artist"], "s": r["slug"], "l": r["listings"], "max": up_int(r["max"]), "m": x["m"], "t": x["t"], "e": r["ai_slug"], "med": r["median"]}


def make_pool(ranked, gen):
    """이번 주 문제 묶음. 같은 값이면 늘 같은 묶음이 나오게 정렬해 고른다."""
    by_q = collections.defaultdict(list)
    for r in ranked:
        for x in r["questions"]:
            if x["slug"] in gen["questions"] and x["t"] >= 12:
                by_q[x["slug"]].append((r, x))
    duels, used = [], collections.Counter()
    for slug in sorted(by_q, key=lambda s: (-len(by_q[s]), s)):
        cand = []
        for ra, xa in by_q[slug]:
            for rb, xb in by_q[slug]:
                # ra 는 표가 훨씬 뜨거운 쪽(재판매 글 3배 이상), 두 가수의 AI 언급은 4번 이상 차이
                if ra["listings"] >= 3 * rb["listings"] and abs(xa["m"] - xb["m"]) >= 4:
                    cand.append((ra, xa, rb, xb))
        cand.sort(key=lambda c: (-abs(c[1]["m"] - c[3]["m"]), -c[0]["listings"], c[0]["artist"], c[2]["artist"]))
        took = 0
        for ra, xa, rb, xb in cand:
            if took >= 3 or used[ra["artist"]] >= 3 or used[rb["artist"]] >= 3:
                continue
            used[ra["artist"]] += 1
            used[rb["artist"]] += 1
            took += 1
            duels.append({"type": "duel", "q": gen["questions"][slug]["text"], "qs": slug, "a": _side(ra, xa), "b": _side(rb, xb), "g": ra["genre"],
                          "miss": xb["m"] > xa["m"]})  # miss: 표가 뜨거운 a 를 AI가 덜 말함
    # AI의 답을 보고 표값 맞히기: a 는 AI가 더 자주 말한 쪽(4번 이상 차이), 두 가수의 웃돈 가운데 값은 0.4배 이상 차이
    prices, used, every = [], collections.Counter(), []  # every: 고르기 전의 모든 짝(찾은 것 쪽에서 치우침 없이 센다)
    for slug in sorted(by_q, key=lambda s: (-len(by_q[s]), s)):
        cand = [(ra, xa, rb, xb) for ra, xa in by_q[slug] for rb, xb in by_q[slug]
                if xa["m"] - xb["m"] >= 4 and abs(ra["median"] - rb["median"]) >= 0.4]
        every += [{"q": gen["questions"][slug]["text"], "qs": slug, "a": _side(ra, xa), "b": _side(rb, xb), "miss": rb["median"] > ra["median"]} for ra, xa, rb, xb in cand]
        # AI가 덜 말한 쪽에 웃돈이 더 높은 문제를 먼저 고른다
        cand.sort(key=lambda c: (c[2]["median"] <= c[0]["median"], -abs(c[0]["median"] - c[2]["median"]), c[0]["artist"], c[2]["artist"]))
        took = 0
        for ra, xa, rb, xb in cand:
            if took >= 3 or used[ra["artist"]] >= 3 or used[rb["artist"]] >= 3:
                continue
            used[ra["artist"]] += 1
            used[rb["artist"]] += 1
            took += 1
            prices.append({"type": "price", "q": gen["questions"][slug]["text"], "qs": slug, "a": _side(ra, xa), "b": _side(rb, xb), "g": ra["genre"],
                           "miss": rb["median"] > ra["median"]})  # miss: AI가 덜 말한 b 의 웃돈이 더 높음
    # 웃돈 눈금: 틈이 큰 가수와, AI 추천 순위에 이름이 없는 가수(재판매 글이 많은 순)
    marks = []
    for r in sorted(ranked, key=lambda r: (-r["gap"], -r["listings"]))[:14]:
        xs = [x for x in r["questions"] if x["slug"] in gen["questions"] and x["t"] >= 12]
        if not xs:
            continue
        x = max(xs, key=lambda x: (x["t"], x["rate"]))
        marks.append({"type": "mark", "q": x["text"], "qs": x["slug"], "a": _side(r, x), "g": r["genre"], "miss": x["m"] / x["t"] <= 0.15})
    return duels, prices, marks, every


def absent_marks(unranked):
    """AI 추천 순위에 이름이 없는 가수의 눈금 문제(질문이 없어 가수 이름만 싣는다)."""
    return [{"type": "mark", "q": "", "qs": "", "a": _side(r, {"m": 0, "t": 0}), "g": None, "miss": True} for r in unranked[:4]]


def quiz_static(item, week):
    """스크립트가 돌기 전에도 보이는 첫 문제(assets/quiz.js 의 ask 와 같은 꼴)."""
    a, b = item["a"], item["b"]
    opt = lambda k, s: (f'<button type="button" class="opt" data-ans="{k}"><b>{esc(s["n"])}</b><span>재판매 글 {s["l"]:,}건, 최고 {s["max"]}배</span></button>')
    return (f'<div class="kicker">1번 문제, {esc(week)} 주 측정</div><p class="qq">AI 6곳에 물었습니다. "{esc(item["q"])}"</p>'
            f'<p class="sub" style="margin:0 0 12px">최근 4주 답 {a["t"]}개에서 AI가 더 자주 말한 쪽을 누르세요. 실마리는 공연 표에 붙은 웃돈입니다.</p>'
            f'<div class="opts">{opt("a", a)}{opt("b", b)}</div>')


def build_quiz(c):
    """quiz.json 을 쓰고 첫 화면에 넣을 게임 칸을 돌려준다."""
    from page_findings import rank_corr
    duels, prices, marks, every = make_pool(c.ranked, c.gen)
    marks += absent_marks(c.unranked)
    c.pairs = every  # 찾은 것 쪽에서 센다(문제로 고르기 전의 모든 짝)
    known = [r for r in c.rows if r["trials"]]
    corr = rank_corr([r["listings"] for r in known], [r["mentions"] / r["trials"] for r in known])
    note = f'이번 주 가수 {len(known)}명에서 재판매 글 수 순서와 AI 언급률 순서의 상관계수는 {corr:+.2f}입니다. 한쪽을 알아도 다른 쪽을 맞히기 어렵습니다.'
    data = {"week": c.week, "duels": duels, "prices": prices, "marks": marks, "note": note}
    (c.site / "quiz.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    first = next((d for d in duels if d["miss"]), duels[0] if duels else None)
    if not first:
        return ""
    miss = sum(1 for d in duels if d["miss"])
    # 장르 단추: 한 판(다섯 문제)을 채울 만큼 문제가 있는 장르만 낸다. 고른 장르에 따라 문제가 달라진다.
    per = collections.Counter(x["g"] for x in duels + marks if x["g"])  # 웃돈 쪽 문제는 가수가 겹치면 빠지므로 세지 않는다
    chips = "".join(f'<button type="button" data-genre="{esc(g)}" aria-pressed="false">{esc(g)}</button>' for g, n in per.most_common() if n >= 5)
    pick = (f'<div class="pick" id="qgenre" role="group" aria-label="문제 장르 고르기"><button type="button" data-genre="" aria-pressed="true">전체</button>{chips}</div>' if chips else "")
    return f"""<section class="quiz" id="quiz" aria-label="맞히기 게임" data-first="{esc(first['qs'])}|{esc(first['a']['n'])}|{esc(first['b']['n'])}">
<h1>표는 뜨거운데 AI는 말하지 않는 가수, 맞혀 보세요</h1>
<div class="qbox" id="qbox" aria-live="polite">{quiz_static(first, c.week)}</div>
<div id="qstate" aria-live="polite"></div>
{pick}
<noscript><p class="state">문제 풀기는 스크립트가 켜져 있어야 움직입니다. <a href="artists.html#rank">가수 자료의 전체 표</a>에서 답을 볼 수 있습니다.</p></noscript>
<p class="hint" id="qbest">표를 보고 AI의 답을, AI의 답을 보고 표값을 맞히는 다섯 문제입니다. AI 6곳의 {esc(c.week)} 주 실제 답과 공연 표 재판매 글로 만들었고, 표와 AI가 어긋난 문제가 이번 주에 {miss + sum(1 for d in prices if d["miss"])}개 있습니다. 문제는 GenRank 값이 바뀌는 주마다 새로 나오고, 이 기기에 이번 주 내 최고 점수를 남겨 둡니다.</p>
</section><script src="quiz.js" defer></script>"""
