# -*- coding: utf-8 -*-
"""정적 사이트 생성기. data/tickets.json(가수별 표 집계) + data/genrank.json(GenRank 주간 값)으로 site/ 를 만든다.
API 를 부르지 않는다. 사용: python -X utf8 build_site.py   (배포 주소가 정해지면 BASE_URL=https://... 를 준다)

파일 나눔
- sitelib.py      점수 계산, 산점도, 쪽 틀(제목, 설명, 공유 그림), 순위표 줄, 공유 카드
- page_home.py    첫 화면
- page_artist.py  가수 쪽(가수마다 따로 열리는 주소)
- page_misc.py    출처 쪽, 방법 쪽, data.json, feed.xml, weekly.ics
- page_findings.py 이번 주 찾은 것(findings.html)과 첫 화면 요약 칸
- page_quiz.py    첫 화면 맞히기 게임의 문제 묶음(quiz.json)   assets/quiz.js  게임 화면 스크립트
- assets/app.js   화면 스크립트(찾기, 저장, 상태 알림)   assets/style.css  화면 모양(휴대폰 배치 포함)
"""
import types

import sitelib
from sitelib import *
from page_home import build_home
from page_quiz import build_quiz
from page_artist import build_artists
from page_misc import build_sources, build_method, build_outputs
from page_findings import build_findings


def main():
    tickets, gen, rows = build_rows()
    WEEK = sitelib.WEEK = gen["week"]
    final, SITE = sitelib.SITE, ROOT / "site.tmp"  # 임시 폴더에 다 만든 뒤 한 번에 바꾼다
    shutil.rmtree(SITE, ignore_errors=True)
    for d in ("a", "card"):
        (SITE / d).mkdir(parents=True, exist_ok=True)
    for f in ("style.css", "app.js", "quiz.js"):  # 화면 모양과 화면 스크립트는 assets/ 의 파일을 그대로 싣는다
        shutil.copyfile(ROOT / "assets" / f, SITE / f)
    ranked = [r for r in rows if r["genre_rank"]]
    unranked = sorted([r for r in rows if not r["genre_rank"]], key=lambda r: -r["listings"])
    agree = sorted([r for r in ranked if r["heat"] >= 60 and r["ai_pct"] >= 85], key=lambda r: -r["listings"])[:6]
    lead = ranked[0]
    period = f'{tickets["from"][:4]}년 {int(tickets["from"][5:7])}월부터 {int(tickets["to"][5:7])}월까지'
    pages = []

    # 질문별: AI 6곳이 말한 이름 집계
    said = {}
    for s, qd in gen["questions"].items():
        cnt = collections.Counter()
        for resp in qd["responses"]:
            if resp["model_id"] not in MODEL_NAME:
                continue
            for e in resp["entities"]:
                cnt[e["name"]] += 1
        said[s] = cnt

    c = types.SimpleNamespace(tickets=tickets, gen=gen, rows=rows, ranked=ranked, unranked=unranked, agree=agree, lead=lead,
                              period=period, said=said, pages=pages, site=SITE, week=WEEK)
    c.quiz = build_quiz(c)  # 첫 화면 맞히기 게임과 quiz.json
    c.found = build_findings(c)  # 이번 주 찾은 것(findings.html)과 첫 화면 요약 칸
    build_home(c)
    build_artists(c)
    dom = build_sources(c)
    build_method(c)
    build_outputs(c)

    root = urllib.parse.urlparse(BASE_URL).path.rstrip("/") + "/"  # 어느 깊이에서 열려도 깨지지 않게 뿌리 경로로
    (SITE / "404.html").write_text(page(f"찾는 쪽이 없습니다 | {NAME}", "찾는 쪽이 없습니다.", f'<section class="hero"><h1>찾는 쪽이 없습니다</h1><div class="cta"><a class="btn fill" href="{root}index.html">첫 화면으로</a></div></section>', "404.html", up=root), encoding="utf-8")
    robots = "User-agent: *\nAllow: /\n"
    if BASE_URL:
        robots += f"Sitemap: {BASE_URL}/sitemap.xml\n"
        urls = "".join(f"<url><loc>{BASE_URL}/{q(p)}</loc><lastmod>{WEEK}</lastmod></url>" for p in pages)
        (SITE / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
    (SITE / "robots.txt").write_text(robots, encoding="utf-8")
    need = ["index.html", "artists.html", "sources.html", "method.html", "findings.html", "style.css", "app.js", "quiz.js", "quiz.json", "data.json", "feed.xml", "weekly.ics"] + [f"a/{r['slug']}.html" for r in rows]
    lost = [p for p in need if not (SITE / p).exists() or (SITE / p).stat().st_size < 200]
    if lost:
        raise SystemExit(f"빌드 검사 실패: {lost[:5]}")
    shutil.rmtree(final, ignore_errors=True)
    SITE.rename(final)
    SITE = final
    print("pages", len(pages), "| 순위:", [(r["artist"], r["gap"]) for r in ranked[:6]], "| 맞은:", [r["artist"] for r in agree], "| 출처", len(dom))


if __name__ == "__main__":
    main()
