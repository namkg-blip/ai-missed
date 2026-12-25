"""GenRank API v2 읽기 도구. 키는 환경 변수나 저장소 밖 키 파일에서만 읽고 출력하지 않는다. 응답은 cache/<주>/ 에 저장해 다시 부르지 않는다.
python -X utf8 gr.py <경로> [key=value ...]   예) python -X utf8 gr.py /categories q=콘서트
"""
import hashlib
import re
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import os

ROOT = Path(__file__).resolve().parent
# 응답은 주 단위 폴더에 둔다. 새 주에는 GR_WEEK 를 바꿔 새로 받는다(예: 2027w01)
WEEK_TAG = os.environ.get("GR_WEEK", "2026w52")
if not re.fullmatch(r"\d{4}w\d{2}", WEEK_TAG):
    raise SystemExit("GR_WEEK 형식은 2027w01 처럼")
CACHE = ROOT / "cache" / WEEK_TAG
CACHE.mkdir(parents=True, exist_ok=True)
KEY_FILE = Path.home() / ".config" / "genrank" / ".env"  # 저장소 밖
LOG = ROOT / "api_calls.csv"
BASE = "https://www.genrank.com/api/v2"
_last = [0.0]


def _key():
    if os.environ.get("GENRANK_API_KEY"):
        return os.environ["GENRANK_API_KEY"].strip()
    if not KEY_FILE.exists():
        raise SystemExit("GENRANK_API_KEY 없음(환경 변수 또는 저장소 밖 키 파일)")
    for line in KEY_FILE.read_text(encoding="utf-8-sig").splitlines():
        k, _, v = line.strip().partition("=")
        if k == "GENRANK_API_KEY":
            return v.strip().strip('"')
    raise SystemExit("GENRANK_API_KEY 없음(환경 변수 또는 저장소 밖 키 파일)")


def _file(path, params):
    params.setdefault("language", "ko")
    qs = urllib.parse.urlencode(sorted(params.items()))
    return qs, CACHE / (hashlib.sha1(f"{path}?{qs}".encode()).hexdigest()[:16] + ".json")


def cached(path, **params):
    """이미 받아 둔 응답이 있는지(호출 예산을 셀 때 씀)."""
    return _file(path, params)[1].exists()


def get(path, **params):
    qs, f = _file(path, params)
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    wait = 7.0 - (time.time() - _last[0])  # 분당 10건 한도 아래로(12-25 확인: 이 키는 분당 10건)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(f"{BASE}{path}?{qs}", headers={"Authorization": "Bearer " + _key(), "User-Agent": "genrank-contest-client"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8")
            status = r.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        status = e.code
    except (urllib.error.URLError, TimeoutError) as e:
        with LOG.open("a", encoding="utf-8") as w:
            w.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')},ERR,{path}?{qs}\n")
        raise SystemExit(f"중단: 연결 오류 {type(e).__name__} {path}")
    _last[0] = time.time()
    with LOG.open("a", encoding="utf-8") as w:
        w.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')},{status},{path}?{qs}\n")
    if status in (401, 403, 429):
        raise SystemExit(f"중단: HTTP {status} {path}")  # 차단·한도는 우회하지 않고 멈춘다
    if status != 200:
        raise SystemExit(f"중단: HTTP {status} {path}")
    try:
        data = json.loads(body)
    except ValueError:
        raise SystemExit(f"중단: JSON 이 아닌 응답 {path}")
    f.write_text(json.dumps({"_path": path, "_qs": qs, **data}, ensure_ascii=False), encoding="utf-8")
    return data


if __name__ == "__main__":
    p = sys.argv[1]
    kw = dict(a.split("=", 1) for a in sys.argv[2:])
    print(json.dumps(get(p, **kw), ensure_ascii=False, indent=1)[:6000])
