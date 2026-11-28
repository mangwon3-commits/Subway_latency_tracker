"""서울교통공사 「노선별 지연시간 정보」 CSV로 노선·방향·시간대별 지연 기준표를 만든다.

입력: data/raw/seoulmetro_delay_2025-09_2026-08.csv (공공데이터포털 15123586, 지연증명서 기반)
출력: data/base_delay.json

주의: 원자료는 「그날 그 노선·방향·시간대에 등록된 최대 지연(5분 단위)」이다. 열차 한 대의 지연이 아니다.
그래서 여기서 나온 범위는 「내 열차가 이만큼 늦을 수 있다」의 보수적인(넉넉한) 상한으로만 쓴다.

실행: python -I tools/build_base_table.py
"""
import csv
import datetime as dt
import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/raw/seoulmetro_delay_2025-09_2026-08.csv"
OUT = ROOT / "data/base_delay.json"


def minutes(s: str) -> int:
    return int(s.replace("분 이상", "").replace("분", "").strip())


def pct(values: list[int], q: float) -> int:
    v = sorted(values)
    return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]


def main() -> None:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8-sig")))
    dates = [dt.date.fromisoformat(r["지연일자"][:10]) for r in rows]
    start, end = min(dates), max(dates)
    weekdays = [start + dt.timedelta(i) for i in range((end - start).days + 1)]
    weekdays = [d for d in weekdays if d.weekday() < 5]

    # (노선, 방향, 시간대) -> {날짜: 최대 지연}
    cell: dict[tuple, dict] = defaultdict(dict)
    for r in rows:
        name = r["노선"].strip()
        if "(" not in name or name.endswith("()"):
            continue
        line, direction = name.split(" (", 1)
        direction = direction.rstrip(")")
        d = dt.date.fromisoformat(r["지연일자"][:10])
        if d.weekday() >= 5:
            continue
        key = (line, direction, r["지연시간대"])
        cell[key][d] = max(cell[key].get(d, 0), minutes(r["최대지연시간"]))

    table = {}
    for (line, direction, slot), by_day in cell.items():
        series = [by_day.get(d, 0) for d in weekdays]
        on_delay = [m for m in series if m > 0]
        table.setdefault(line, {}).setdefault(direction, {})[slot] = {
            "p_delay5": round(len(on_delay) / len(series), 3),
            "q50": pct(series, 0.5),
            "q80": pct(series, 0.8),
            "q90": pct(series, 0.9),
            "median_when_delayed": int(statistics.median(on_delay)) if on_delay else 0,
            "weekdays": len(series),
        }
    OUT.write_text(json.dumps({
        "source": "서울교통공사_노선별 지연시간 정보(공공데이터포털 15123586), 지연증명서 기반",
        "period": f"{start}~{end} 평일",
        "note": "값은 그날 그 노선·방향·시간대의 최대 지연(분, 5분 단위). 지연 기록이 없는 날은 0. 열차 한 대 기준이 아니다.",
        "slots": ["첫차~09시", "09시~18시", "18시~막차"],
        "table": table,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"ok  {OUT.relative_to(ROOT)}  노선 {len(table)}개, 평일 {len(weekdays)}일")


if __name__ == "__main__":
    main()
