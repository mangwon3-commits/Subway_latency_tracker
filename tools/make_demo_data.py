"""시연용 사용자 3명과 가상 시간표를 만든다(data/profiles.json, data/timetable_demo.json).

시간표는 실제 열차 번호·시각이 아니다(배차 간격만 비슷하게). 실제 시간표는 서울교통공사 열차시간표 API로 바꾼다.
같은 밤이라도 노선이 다르면 결과가 갈리는 것을 보이려고 운영사가 다른 세 경로를 고른다.

실행: python -I tools/make_demo_data.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROFILES = [
    # 4호선 산본은 코레일 구간(안산·과천선), 사당은 서울교통공사 구간이라 두 노사 소식에 모두 걸린다
    dict(id="sanbon", name="산본 → 사당 (4호선 상행)", line="4호선", direction="상행선",
         from_station="산본", to_station="사당", desired_departure="07:32", arrive_by="08:30",
         usual_wake="06:40", minutes_to_station=25, max_earlier_min=30,
         _headway=5, _travel=32),
    # 2호선은 서울교통공사만 운영 → 철도노조(코레일) 소식에는 안 걸린다
    dict(id="sindorim", name="신도림 → 강남 (2호선 내선)", line="2호선", direction="내선",
         from_station="신도림", to_station="강남", desired_departure="08:05", arrive_by="08:50",
         usual_wake="07:00", minutes_to_station=20, max_earlier_min=30,
         _headway=3, _travel=26),
    # 1호선 구로~서울역은 코레일, 서울역~시청은 서울교통공사
    dict(id="guro", name="구로 → 시청 (1호선 상행)", line="1호선", direction="상행선",
         from_station="구로", to_station="시청", desired_departure="07:50", arrive_by="08:40",
         usual_wake="06:50", minutes_to_station=20, max_earlier_min=30,
         _headway=4, _travel=22),
]


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def main() -> None:
    routes = {}
    for i, p in enumerate(PROFILES):
        trains = []
        for k, dep in enumerate(range(6 * 60 + 2, 9 * 60 + 31, p["_headway"])):
            trains.append({"no": f"D{i + 1}{k:03d}", "dep": hhmm(dep), "arr": hhmm(dep + p["_travel"])})
        routes[p["id"]] = {"demo": True, "headway_min": p["_headway"], "travel_min": p["_travel"], "trains": trains}
    profiles = [{k: v for k, v in p.items() if not k.startswith("_")} for p in PROFILES]
    (ROOT / "data/profiles.json").write_text(json.dumps(profiles, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "data/timetable_demo.json").write_text(json.dumps(
        {"note": "시연용 가상 시간표. 실제 열차 번호·시각이 아니다.", "routes": routes},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"ok  사용자 {len(profiles)}명, 경로 {len(routes)}개")


if __name__ == "__main__":
    main()
