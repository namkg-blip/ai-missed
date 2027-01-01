# -*- coding: utf-8 -*-
"""첫 화면의 맞히기 게임: 문제 묶음(quiz.json)과 첫 화면에 싣는 게임 칸.

문제는 손으로 적지 않고 매주 GenRank 값과 표 집계에서 만든다.
- 겨루기(duel): GenRank 질문 하나에 함께 오른 두 가수. 재판매 글 수를 실마리로 보여 주고, AI 6곳이 최근 4주 답에서 누구를 더 자주 말했는지 맞힌다.
  표가 더 뜨거운 쪽을 AI가 덜 말한 문제(miss)가 이 서비스가 찾는 "AI가 놓친 인기"다.
- 몇 번(count): 한 가수가 그 질문의 답 가운데 몇 번 나왔는지 구간으로 맞힌다.
"""
from sitelib import *

RANGES = [(0, 1, "1번 이하"), (2, 5, "2번에서 5번"), (6, 12, "6번에서 12번"), (13, 999, "13번 이상")]


def _side(r, x):
    """문제에 싣는 가수 한 명의 값."""
    return {"n": r["artist"], "s": r["slug"], "l": r["listings"], "max": up_int(r["max"]), "m": x["m"], "t": x["t"], "e": r["ai_slug"]}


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
    counts = []
    for r in sorted(ranked, key=lambda r: (-r["gap"], -r["listings"]))[:14]:
        xs = [x for x in r["questions"] if x["slug"] in gen["questions"] and x["t"] >= 12]
        if not xs:
            continue
        x = max(xs, key=lambda x: (x["t"], x["rate"]))
        counts.append({"type": "count", "q": x["text"], "qs": x["slug"], "a": _side(r, x), "g": r["genre"],
                       "ans": next(i for i, (lo, hi, _) in enumerate(RANGES) if lo <= x["m"] <= hi), "miss": r["gap"] >= 10})
    return duels, counts


def quiz_static(item, week):
    """스크립트가 돌기 전에도 보이는 첫 문제(assets/quiz.js 의 ask 와 같은 꼴)."""
    a, b = item["a"], item["b"]
    opt = lambda k, s: (f'<button type="button" class="opt" data-ans="{k}"><b>{esc(s["n"])}</b><span>재판매 글 {s["l"]:,}건, 최고 {s["max"]}배</span></button>')
    return (f'<div class="kicker">1번 문제, {esc(week)} 주 측정</div><p class="qq">AI 6곳에 물었습니다. "{esc(item["q"])}"</p>'
            f'<p class="sub" style="margin:0 0 12px">최근 4주 답 {a["t"]}개에서 AI가 더 자주 말한 쪽을 누르세요. 실마리는 공연 표에 붙은 웃돈입니다.</p>'
            f'<div class="opts">{opt("a", a)}{opt("b", b)}</div>')


def build_quiz(c):
    """quiz.json 을 쓰고 첫 화면에 넣을 게임 칸을 돌려준다."""
    duels, counts = make_pool(c.ranked, c.gen)
    data = {"week": c.week, "ranges": [r[2] for r in RANGES], "duels": duels, "counts": counts}
    (c.site / "quiz.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    first = next((d for d in duels if d["miss"]), duels[0] if duels else None)
    if not first:
        return ""
    miss = sum(1 for d in duels if d["miss"])
    # 장르 단추: 한 판(다섯 문제)을 채울 만큼 문제가 있는 장르만 낸다. 고른 장르에 따라 문제가 달라진다.
    per = collections.Counter(x["g"] for x in duels + counts)
    chips = "".join(f'<button type="button" data-genre="{esc(g)}" aria-pressed="false">{esc(g)}</button>' for g, n in per.most_common() if n >= 5)
    pick = (f'<div class="pick" id="qgenre" role="group" aria-label="문제 장르 고르기"><button type="button" data-genre="" aria-pressed="true">전체</button>{chips}</div>' if chips else "")
    return f"""<section class="quiz" id="quiz" aria-label="맞히기 게임" data-first="{esc(first['qs'])}|{esc(first['a']['n'])}|{esc(first['b']['n'])}">
<h1>표는 뜨거운데 AI는 말하지 않는 가수, 맞혀 보세요</h1>
<div class="qbox" id="qbox" aria-live="polite">{quiz_static(first, c.week)}</div>
<div id="qstate" aria-live="polite"></div>
{pick}
<noscript><p class="state">문제 풀기는 스크립트가 켜져 있어야 움직입니다. <a href="artists.html#rank">가수 자료의 전체 표</a>에서 답을 볼 수 있습니다.</p></noscript>
<p class="hint" id="qbest">AI 6곳의 {esc(c.week)} 주 실제 답으로 만든 다섯 문제입니다. 표가 더 뜨거운 가수를 AI가 덜 말한 문제가 이번 주에 {miss}개 있습니다. 문제는 GenRank 값이 바뀌는 주마다 새로 나오고, 이 기기에 이번 주 내 최고 점수를 남겨 둡니다.</p>
</section><script src="quiz.js" defer></script>"""
