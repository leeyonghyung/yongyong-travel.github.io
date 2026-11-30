#!/usr/bin/env python3
"""용브로 오피스 · 수입차실 엔카 시세 스캐너

엔카 사이트가 매물 목록을 불러올 때 쓰는 검색 JSON(api.encar.com)을 조회해
담당 모델별 매물 중위가(만원)를 계산하고 office/car-market.json 으로 저장한다.

- 표준 라이브러리만 사용 (GitHub Actions에서 pip 설치 없이 실행)
- 모델 하나가 실패해도 나머지는 계속 진행
- 전부 실패하면 기존 파일을 건드리지 않고 종료 코드 0 (워크플로가 빨갛게 멈추지 않게)

참고: bermmie1000/sk_encar, markolofsen/carapis-encar-pypi,
      Apify의 Encar 스크레이퍼들이 쓰는 검색 쿼리 구조
"""
import json
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.encar.com/search/car/list/general"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "car-market.json")
KST = timezone(timedelta(hours=9))

# brand 키는 office/index.html 의 BRANDS 키와 같아야 카드에 붙는다.
# maker / group 은 엔카 검색 필터에 쓰이는 이름. Count 0 이 나오면
# encar.com 에서 해당 모델을 검색한 뒤 주소창의 Manufacturer / ModelGroup 값으로 고친다.
TARGETS = [
    {"brand": "bmw",   "maker": "BMW",     "group": "5시리즈",   "years": (2023, 2023), "km": 80000},
    {"brand": "bmw",   "maker": "BMW",     "group": "3시리즈",   "years": (2023, 2023), "km": 80000},
    {"brand": "bmw",   "maker": "BMW",     "group": "X5",        "years": (2023, 2023), "km": 80000},
    {"brand": "mini",  "maker": "미니",    "group": "컨트리맨",  "years": (2023, 2023), "km": 80000},
    {"brand": "mini",  "maker": "미니",    "group": "쿠퍼",      "years": (2023, 2023), "km": 80000},
    {"brand": "benz",  "maker": "벤츠",    "group": "E-클래스",  "years": (2023, 2023), "km": 80000},
    {"brand": "benz",  "maker": "벤츠",    "group": "GLE-클래스", "years": (2023, 2023), "km": 80000},
    {"brand": "audi",  "maker": "아우디",  "group": "A6",        "years": (2023, 2023), "km": 80000},
    {"brand": "audi",  "maker": "아우디",  "group": "Q5",        "years": (2023, 2023), "km": 80000},
    {"brand": "vw",    "maker": "폭스바겐", "group": "투아렉",   "years": (2022, 2024), "km": 80000},
    {"brand": "volvo", "maker": "볼보",    "group": "XC90",      "years": (2023, 2023), "km": 80000},
    {"brand": "volvo", "maker": "볼보",    "group": "XC60",      "years": (2023, 2023), "km": 80000},
    {"brand": "lexus", "maker": "렉서스",  "group": "ES",        "years": (2023, 2023), "km": 80000},
    {"brand": "tesla", "maker": "테슬라",  "group": "모델 Y",    "years": (2023, 2024), "km": 80000},
    {"brand": "zeekr", "maker": "지커",    "group": "7X",        "years": (2026, 2026), "km": 30000},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://www.encar.com/",
    "Accept": "application/json, text/plain, */*",
}


def build_query(t):
    y0, y1 = t["years"]
    return (
        "(And.Hidden.N._.(C.CarType.N._.(C.Manufacturer.{maker}._.ModelGroup.{group}.))"
        "_.Year.range({y0}00..{y1}99)._.Mileage.range(..{km}).)"
    ).format(maker=t["maker"], group=t["group"], y0=y0, y1=y1, km=t["km"])


def fetch(t, size=200):
    params = {"count": "true", "q": build_query(t), "sr": "|ModifiedDate|0|%d" % size}
    url = API + "?" + urllib.parse.urlencode(params, safe="|()._")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def pct(sorted_vals, q):
    if not sorted_vals:
        return 0
    i = (len(sorted_vals) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo)


def label(t):
    y0, y1 = t["years"]
    yr = "%d년식" % y0 if y0 == y1 else "%d~%d년식" % (y0 % 100, y1 % 100)
    return "%s · %s · %d만km 이하" % (t["group"], yr, t["km"] // 10000)


def main():
    models, ok = [], 0
    for t in TARGETS:
        row = {"brand": t["brand"], "label": label(t), "count": 0, "median": 0, "p25": 0, "p75": 0}
        try:
            data = fetch(t)
            prices = sorted(
                float(c.get("Price") or 0)
                for c in data.get("SearchResults", [])
                if 100 < float(c.get("Price") or 0) < 90000  # 만원 단위, 상담·이상값 제외
            )
            row["total"] = int(data.get("Count") or 0)
            row["count"] = len(prices)
            if prices:
                row["median"] = round(statistics.median(prices))
                row["p25"] = round(pct(prices, 0.25))
                row["p75"] = round(pct(prices, 0.75))
                ok += 1
            print("[ok] %-28s 매물 %4d / 표본 %3d / 중위 %s만" % (row["label"], row["total"], row["count"], row["median"]))
        except Exception as e:  # noqa: BLE001
            row["error"] = str(e)[:120]
            print("[fail] %s: %s" % (row["label"], e), file=sys.stderr)
        models.append(row)
        time.sleep(1.2)  # 엔카 서버에 부담 주지 않게 천천히

    if ok == 0:
        print("스캔 성공 모델이 없어 기존 car-market.json 을 유지합니다.", file=sys.stderr)
        return 0

    out = {
        "updated": datetime.now(KST).isoformat(timespec="minutes"),
        "source": "encar search api",
        "basis": "무사고 여부 미필터 · 표본 최대 200대 · 만원",
        "models": models,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("saved", OUT, "(%d/%d models)" % (ok, len(TARGETS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
