# -*- coding: utf-8 -*-
"""한 주 분량의 GenRank 값을 받아 data/ 에 정리한다. 주 1회 실행.
이미 받은 응답은 cache/<주>/ 에서 읽으므로 다시 부르지 않는다. 한도(429)나 인증 오류가 나면 gr.py 가 멈춘다.
사용: GR_WEEK=2027w01 python -X utf8 refresh.py   (GR_WEEK 를 안 주면 2026w52)
호출 수: 순위 17 + 가수 개요 약 45 + 질문 결과 약 42 = 약 104건. 기본 한도(하루 100건)면 GR_BUDGET 으로 여러 날에 나눠 받는다
"""
import json
import os
import re
from pathlib import Path

import gr

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)


def norm(s):
    return re.sub(r"[^0-9a-z가-힣]", "", re.sub(r"\(.*?\)", "", s).lower())


def model_sums(o):
    """가수 한 명의 질문들을 AI별로 더한 값: {model_id: [이름이 나온 수, 물은 수]}"""
    out = {}
    for x in o["questions"]:
        if x.get("status") != "active":
            continue
        for m in x.get("models") or []:
            a = out.setdefault(m["model_id"], [0, 0])
            a[0] += m.get("mentions") or 0
            a[1] += m.get("trials") or 0
    return out


def all_rankings(key):
    rows, off, total = [], 0, None
    while total is None or off < total:
        d = gr.get(f"/categories/{key}/rankings", limit=100, offset=off)
        total = d["total"]
        rows += d["rankings"]
        off += 100
    return rows, d.get("week_start")


def main():
    cats = gr.get("/categories")["categories"]
    music, week = all_rankings("content-music")
    by_name = {}
    for e in music:
        by_name.setdefault(norm(e["name"]), e)
    aliases = json.loads((ROOT / "artists.json").read_text(encoding="utf-8"))
    overviews, slugs = {}, set()
    have = {r["artist"] for r in json.loads((DATA / "tickets.json").read_text(encoding="utf-8"))["rows"]}
    for artist, names in aliases.items():
        if artist not in have:
            continue
        hits = {by_name[norm(n)]["id"]: by_name[norm(n)] for n in names if norm(n) in by_name}
        if len(hits) > 1:
            print("확인 필요: 이름 후보가 여럿", artist, [h["name"] for h in hits.values()])
        e = next(iter(hits.values()), None)
        if not e:
            continue
        d = gr.get(f"/entities/{e['id']}/overview")
        # 화면에 쓰는 값만 남긴다(지수 재배포를 줄이기 위해)
        overviews[artist] = {
            "rank": e["rank"],
            "entity": {k: d["entity"].get(k) for k in ("slug", "name", "description")},
            "categories": [{k: c.get(k) for k in ("key", "name_ko", "level", "rank", "total", "mentions_4w")} for c in d["categories"]],
            "questions": [{"slug": x["slug"], "text": x["text"], "status": x.get("status"), "mean_rank": x.get("mean_rank"),
                           "models": [{k: m.get(k) for k in ("model_id", "trials", "mentions")} for m in (x.get("models") or [])]}
                          for x in d["questions"]],
        }
        slugs.update(x["slug"] for x in d["questions"] if x.get("status") == "active")
    # 같은 주에 이미 정리해 둔 질문은 이어 쓴다(이틀에 나눠 받을 때)
    old = json.loads((DATA / "genrank.json").read_text(encoding="utf-8")) if (DATA / "genrank.json").exists() else {}
    questions = {k: v for k, v in (old.get("questions") or {}).items() if old.get("week") == week and k in slugs}
    budget = int(os.environ.get("GR_BUDGET", "999"))  # 새로 부를 수 있는 질문 결과 수(하루 한도가 빠듯할 때)
    for s in sorted(slugs, key=lambda x: ("kpop" not in x and "k-pop" not in x, x)):
        if not gr.cached(f"/questions/{s}/results"):
            if budget <= 0:
                continue
            budget -= 1
        d = gr.get(f"/questions/{s}/results")
        questions[s] = {
            "text": d["question"]["text"],
            "responses": [{"model_id": r["model_id"], "entities": [{"name": x["name"], "rank": x["rank"]} for x in r["entities"]],
                           "domains": sorted({c.get("domain") for c in (r.get("citations") or []) if c.get("domain")})}
                          for r in d["responses"]],
        }
    missing = sorted(slugs - set(questions))
    # 지난주 값: 주가 바뀔 때 앞 주의 가수별 값만 줄여서 남긴다(전주 대비 변동을 적기 위해). 같은 주 안에서는 그대로 둔다
    prev = old.get("prev")
    if old.get("week") and week and old["week"] < week and old.get("overviews"):  # 더 이른 주의 값이 실제로 있을 때만 바꾼다
        prev = {"week": old["week"], "music_total": old.get("music_total"),
                "overviews": {a: {"rank": o["rank"], "categories": [c for c in o["categories"] if c["level"] == 3], "models": model_sums(o)}
                              for a, o in (old.get("overviews") or {}).items()}}
    out = {"week": week, "music_total": len(music), "questions_total": len(slugs), "questions_missing": missing, "genre_questions": {c["key"]: c["questions"] for c in cats if c["key"].startswith("content-music")},
           "overviews": overviews, "questions": questions, "prev": prev}
    (DATA / "genrank.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("week", week, "| 가수", len(overviews), "| 질문", len(questions), "/", len(slugs))


if __name__ == "__main__":
    main()
