"""시간표에서 「내가 탈 열차」를 찾는다.

TIMETABLE_PROVIDER=demo: data/timetable_demo.json(시연용 가상 시간표). 화면에 「시연용」 배지를 단다.
TIMETABLE_PROVIDER=seoul_api: 서울교통공사 열차시간표 API(공공데이터포털)로 바꿀 자리. 키가 필요해 아직 비워 둔다.
"""
from __future__ import annotations

import json
from functools import lru_cache

from app import config
from app.schemas import Profile, Train


def to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def to_hhmm(minutes: int) -> str:
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@lru_cache(maxsize=1)
def _demo() -> dict:
    return json.loads((config.DATA / "timetable_demo.json").read_text(encoding="utf-8"))


def trains_for(p: Profile) -> list[Train]:
    """그 사람 구간(노선·방향·출발역·도착역)의 열차를 출발 시각 순으로."""
    if config.TIMETABLE_PROVIDER != "demo":
        raise NotImplementedError("seoul_api 시간표는 아직 연결하지 않았다. TIMETABLE_PROVIDER=demo를 쓴다")
    route = _demo()["routes"].get(p.id)
    if route is None:
        return []
    return [
        Train(train_no=t["no"], line=p.line, direction=p.direction, depart_station=p.from_station,
              depart=t["dep"], arrive_station=p.to_station, arrive=t["arr"], demo=True)
        for t in sorted(route["trains"], key=lambda t: to_min(t["dep"]))
    ]


def first_at_or_after(trains: list[Train], hhmm: str) -> Train | None:
    for t in trains:
        if to_min(t.depart) >= to_min(hhmm):
            return t
    return None


def earlier_than(trains: list[Train], train: Train) -> list[Train]:
    """그 열차보다 앞 열차들, 가까운 것부터."""
    return [t for t in reversed(trains) if to_min(t.depart) < to_min(train.depart)]
