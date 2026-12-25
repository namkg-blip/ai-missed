# -*- coding: utf-8 -*-
"""재판매 글 원장(저장소 밖, 읽기 전용)을 가수별로 묶는다.
출력 data/tickets.json 에는 가수별 집계만 담는다(판매자, 게시글 번호 없음). 별칭표는 artists.json 으로 낸다.
사용: python -X utf8 build_gap.py
"""
import collections
import os
import math
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEDGER = Path(os.environ.get("TICKET_LEDGER", "LEDGER.md"))  # 저장소 밖의 원장

# 가수: (공연 제목에서 찾을 문자열, GenRank 이름 후보, 비고)  문자열은 norm() 뒤 기준
ARTISTS = {
    "더보이즈": (["theboyz", "더보이즈"], ["더보이즈", "theboyz"], ""),
    "데이식스": (["day6", "데이식스"], ["데이식스", "day6"], ""),
    "태연": (["taeyeon", "태연"], ["태연"], ""),
    "스트레이 키즈": (["straykids", "스트레이키즈"], ["스트레이키즈", "straykids"], ""),
    "엑소": (["exo", "엑소"], ["엑소", "exo"], "팬콘 포함"),
    "요네즈 켄시": (["요네즈켄시", "kenshiyonezu"], ["요네즈켄시", "kenshiyonezu"], ""),
    "투모로우바이투게더": (["tomorrowxtogether", "투모로우바이투게더"], ["투모로우바이투게더", "tomorrowxtogether", "txt"], ""),
    "세븐틴 (정한X조슈아)": (["jeonghanxjoshua", "정한x조슈아"], ["세븐틴", "seventeen"], "유닛 공연, 순위는 세븐틴"),
    "다비치": (["davichi", "다비치"], ["다비치", "davichi"], ""),
    "YOASOBI": (["yoasobi"], ["yoasobi", "요아소비"], ""),
    "우즈": (["woodz"], ["우즈", "woodz"], ""),
    "마룬5": (["마룬5", "maroon5"], ["maroon5", "마룬5"], ""),
    "이준호": (["이준호"], ["이준호"], ""),
    "크러쉬": (["crush", "크러쉬"], ["크러쉬", "crush"], ""),
    "몬스타엑스": (["monstax", "몬스타엑스"], ["몬스타엑스", "monstax"], ""),
    "슈퍼주니어": (["superjunior", "슈퍼주니어"], ["슈퍼주니어", "superjunior"], "유닛 공연 포함"),
    "태용": (["taeyong"], ["태용", "taeyong"], ""),
    "82MAJOR": (["82major"], ["82major", "82메이저"], ""),
    "크래비티": (["cravity"], ["cravity", "크래비티"], ""),
    "씨엔블루": (["cnblue"], ["cnblue", "씨엔블루"], ""),
    "혁오": (["hyukoh", "혁오"], ["혁오", "hyukoh"], ""),
    "이승윤": (["이승윤"], ["이승윤"], ""),
    "남우현": (["namwoohyun", "남우현"], ["남우현"], ""),
    "잔나비": (["잔나비"], ["잔나비"], ""),
    "리센느": (["rescene", "리센느"], ["리센느", "rescene"], ""),
    "위켄드": (["위켄드", "theweeknd"], ["theweeknd", "위켄드"], ""),
    "하이라이트": (["highlight", "하이라이트"], ["하이라이트", "highlight"], ""),
    "브루노 마스": (["브루노마스", "brunomars"], ["brunomars", "브루노마스"], ""),
    "마마무": (["마마무", "mamamoo"], ["mamamoo", "마마무"], ""),
    "루시": (["lucy", "루시"], ["루시", "lucy"], ""),
    "최유리": (["최유리"], ["최유리"], ""),
    "유우리": (["yuuri", "유우리"], ["유우리", "yuuri"], ""),
    "후지이 카제": (["후지이카제", "fujiikaze"], ["후지이카제", "fujiikaze"], ""),
    "도경수": (["도경수"], ["도경수", "디오"], ""),
    "포레스텔라": (["forestella", "포레스텔라"], ["포레스텔라", "forestella"], ""),
    "성시경": (["성시경"], ["성시경"], ""),
    "아이브": (["ive", "아이브"], ["아이브", "ive"], ""),
    "에이티즈": (["ateez", "에이티즈"], ["ateez", "에이티즈"], ""),
    "AKMU": (["akmu", "악동뮤지션"], ["akmu", "악동뮤지션"], ""),
    "김용빈": (["김용빈"], ["김용빈"], ""),
    "한로로": (["한로로"], ["한로로"], ""),
    "엔믹스": (["nmixx", "엔믹스"], ["nmixx", "엔믹스"], ""),
    "플레이브": (["plave", "플레이브"], ["plave", "플레이브"], ""),
    "박지현": (["박지현"], ["박지현"], ""),
    "엔시티 위시": (["nctwish", "엔시티위시"], ["엔시티위시", "nctwish"], ""),
    "조용필": (["조용필"], ["조용필"], ""),
    "임윤찬": (["임윤찬"], ["임윤찬"], ""),
    "이찬원": (["이찬원"], ["이찬원"], ""),
    "영탁": (["영탁"], ["영탁"], ""),
    "에픽하이": (["에픽하이", "epikhigh"], ["에픽하이", "epikhigh"], ""),
    "아일릿": (["illit", "아일릿"], ["illit", "아일릿"], ""),
    "김동률": (["김동률"], ["김동률"], ""),
    "규현": (["규현", "kyuhyun"], ["규현"], ""),
    "로이킴": (["roykim", "로이킴"], ["로이킴"], ""),
    "터치드": (["터치드", "touched"], ["터치드"], ""),
    "투어스": (["tws", "투어스"], ["투어스", "tws"], ""),
    "앤더블": (["and2ble", "앤더블"], ["앤더블", "and2ble"], ""),
    "아이유": (["아이유"], ["아이유", "iu"], ""),
    "임영웅": (["임영웅"], ["임영웅"], ""),
}
# 'ive' 처럼 짧은 영문은 다른 단어 안에 들어가므로 단어 단위로만 본다
WORD_ONLY = {"ive", "exo", "tws", "lucy", "crush", "highlight", "txt"}

PAT = re.compile(r"^\|\s*\d+\s*\|\s*(\d{4}-\d\d-\d\d)\s*\|\s*암표\s*\|\s*\[([^\]]+)\]\s*(.+?)\s*정가초과.*?정가\s*([\d,]+)원\s*\u2192\s*([\d,]+)원\s*\(([\d.]+)배\)")


def norm(s):
    return re.sub(r"[^0-9a-z가-힣]", "", s.lower())


def words(s):
    return set(re.findall(r"[0-9a-z]+|[가-힣]+", s.lower()))


FIRST = ["도경수", "규현", "태용", "엔시티 위시", "세븐틴 (정한X조슈아)"]  # 솔로와 유닛을 그룹보다 먼저 본다
ORDER = FIRST + [a for a in ARTISTS if a not in FIRST]


SKIP = ["웨이브투어스", "wave to earth", "터치드", "touched"]  # 이름이 겹치는 다른 가수


def artist_of(title):
    nt, ws = norm(title), words(title)
    if "뮤지컬" in title:
        return "__musical__"
    if any(norm(k) in nt for k in SKIP):
        return None
    for name in ORDER:
        keys = ARTISTS[name][0]
        for k in keys:
            if k in WORD_ONLY:
                if k in ws:
                    return name
            elif k in nt:
                return name
    return None


def main():
    (ROOT / "artists.json").write_text(json.dumps({a: v[1] for a, v in ARTISTS.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    rows = collections.defaultdict(list)
    total = other = musical = 0
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        m = PAT.match(line)
        if not m:
            continue
        if float(m[6]) < 1.5:
            continue  # 정가의 1.5배 이상을 부른 글만 센다
        total += 1
        a = artist_of(m[3])
        if a == "__musical__":
            musical += 1
        elif a:
            rows[a].append((m[1], float(m[6]), m[3]))
        else:
            other += 1
    out = []
    for a, v in rows.items():
        r = sorted(x[1] for x in v)
        out.append({
            "artist": a, "listings": len(v), "shows": len({x[2] for x in v}),
            "median": round(statistics.median(r), 2), "p90": round(r[math.ceil(0.9 * len(r)) - 1], 2), "max": round(r[-1], 1),
            "first": min(x[0] for x in v), "last": max(x[0] for x in v), "note": ARTISTS[a][2],
        })
    out.sort(key=lambda x: -x["listings"])
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "tickets.json").write_text(json.dumps({"from": min(o["first"] for o in out), "to": max(o["last"] for o in out), "total": total, "musical": musical, "unmatched": other, "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("전체", total, "뮤지컬", musical, "가수 못 정함", other, "가수로 묶음", total - other - musical, "가수", len(out))
    for a, v in rows.items():
        print(" ", a, len(v), sorted({x[2][:28] for x in v})[:3])


if __name__ == "__main__":
    main()
