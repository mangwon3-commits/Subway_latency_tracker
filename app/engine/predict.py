"""사건 장부 → 열차 지연 예측 → 알람 판단.

1) EventBook: 글에서 알아낸 사건을 (묶음, 노선) 단위로 쌓고, 철회·복구 글이 오면 지운다.
2) predict: 기준표(노선·방향·시간대의 평소 지연) + 그 노선에 걸린 사건으로 「내 열차」 지연 범위를 낸다.
3) decide: 늦게 도착할 것 같으면 앞 열차를 권하고 알람을 당긴다(상한 있음). 사건이 풀리면 평소 알람으로 되돌린다.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from functools import lru_cache

from app import config
from app.engine.lines import lines_for
from app.engine.timetable import earlier_than, first_at_or_after, to_hhmm, to_min, trains_for
from app.schemas import AlarmDecision, EventExtraction, Prediction, Profile, Train

GROUP = {
    "strike": "labor", "work_to_rule": "labor", "settlement": "labor",
    "breakdown": "ops", "accident": "ops", "protest": "ops", "delay": "ops", "recovered": "ops",
    "weather": "weather",
}
GROUP_KO = {"labor": "노사", "ops": "운행 장애", "weather": "날씨"}
TYPE_KO = {
    "strike": "파업", "work_to_rule": "준법·안전운행 투쟁", "settlement": "타결·철회", "breakdown": "장애",
    "accident": "사고", "protest": "시위", "weather": "기상", "delay": "지연", "recovered": "복구",
    "normal": "정상 운행", "other": "관계없음",
}


@dataclass
class ActiveEvent:
    event_type: str
    extra_lo: int
    extra_hi: int
    summary: str
    item_id: str


@dataclass
class EventBook:
    min_conf: float = config.MIN_CONFIDENCE
    active: dict[tuple[str, str], ActiveEvent] = field(default_factory=dict)
    notices: list[str] = field(default_factory=list)

    def apply(self, x: EventExtraction, item_id: str, min_conf: float | None = None) -> list[str]:
        """사건을 장부에 반영하고, 바뀐 것을 사람이 읽을 줄로 돌려준다.

        min_conf: 이번 글에만 쓸 확신 기준. LLM이 실패해 키워드 규칙 결과가 들어올 때 0으로 준다.
        """
        min_conf = self.min_conf if min_conf is None else min_conf
        lines = lines_for(x.operator, x.lines)
        clear: set[str] = set()
        if x.event_type == "normal":
            clear = {"labor", "ops", "weather"}
        elif x.event_type in ("settlement", "recovered"):
            clear = {GROUP[x.event_type]}
        elif x.event_type in GROUP and x.status in ("cancelled", "ended"):
            clear = {GROUP[x.event_type]}

        if clear:
            removed = [k for k in self.active if k[0] in clear and k[1] in lines]
            for k in removed:
                del self.active[k]
            return [f"해제 {k[1]} {GROUP_KO[k[0]]}" for k in removed] or ["해제할 사건 없음"]

        if x.event_type not in config.EVENT_EXTRA_MIN or not lines:
            return ["반영 안 함(출근 열차와 무관하거나 노선 모름)"]
        if x.affects_next_morning != "yes":
            self.notices.append(x.summary_ko)
            return ["알림만(다음 날 아침 영향 불분명)"]
        if x.confidence < min_conf:
            self.notices.append(x.summary_ko)
            return [f"알림만(확신 {x.confidence:.2f} < {min_conf})"]

        lo, hi = config.EVENT_EXTRA_MIN[x.event_type]
        if x.delay_min_in_text:
            hi = max(hi, x.delay_min_in_text)
        group = GROUP[x.event_type]
        for line in lines:
            self.active[(group, line)] = ActiveEvent(x.event_type, lo, hi, x.summary_ko, item_id)
        return [f"반영 {', '.join(lines)} {TYPE_KO[x.event_type]} +{lo}~{hi}분"]

    def for_line(self, line: str) -> list[ActiveEvent]:
        return [ev for (g, ln), ev in self.active.items() if ln == line]


@lru_cache(maxsize=1)
def base_table() -> dict:
    return json.loads((config.DATA / "base_delay.json").read_text(encoding="utf-8"))


def slot_of(hhmm: str) -> str:
    m = to_min(hhmm)
    if m < 9 * 60:
        return "첫차~09시"
    return "09시~18시" if m < 18 * 60 else "18시~막차"


def predict(p: Profile, train: Train, book: EventBook) -> Prediction:
    basis: list[str] = []
    slot = slot_of(train.depart)
    cell = base_table()["table"].get(p.line, {}).get(p.direction, {}).get(slot)
    if cell:
        lo, hi = cell["q50"], cell["q80"]
        basis.append(f"평소: {p.line} {p.direction} 평일 {slot}에 5분 이상 지연 기록이 있던 날 "
                     f"{cell['p_delay5']:.0%} (지연증명서 기준 시간대 최대 지연, 보수적)")
    else:
        lo, hi = 0, 5
        basis.append(f"평소: {p.line} {p.direction} 기준표 없음 → 0~5분으로 둠")

    events = book.for_line(p.line)
    if events:
        top = max(events, key=lambda e: e.extra_hi)
        lo, hi = lo + top.extra_lo, hi + top.extra_hi
        basis.append(f"사건: {top.summary} → +{top.extra_lo}~{top.extra_hi}분(가정값)")
    return Prediction(
        delay_lo=lo, delay_hi=hi,
        arrive_lo=to_hhmm(to_min(train.arrive) + lo), arrive_hi=to_hhmm(to_min(train.arrive) + hi),
        basis=basis, events=[e.summary for e in events],
    )


def decide(p: Profile, book: EventBook, now: dt.datetime | None = None,
           morning: dt.date | None = None) -> AlarmDecision | None:
    trains = trains_for(p)
    target = first_at_or_after(trains, p.desired_departure)
    if target is None:
        return None
    pred = predict(p, target, book)
    recommended, rec_pred = target, pred

    if to_min(pred.arrive_hi) > to_min(p.arrive_by):
        for t in earlier_than(trains, target):
            if to_min(target.depart) - to_min(t.depart) > p.max_earlier_min:
                break
            recommended, rec_pred = t, predict(p, t, book)
            if to_min(rec_pred.arrive_hi) <= to_min(p.arrive_by):
                break

    shift = to_min(target.depart) - to_min(recommended.depart)
    wake = to_hhmm(to_min(p.usual_wake) - shift)

    notice_only = False
    if shift > 0 and now is not None and morning is not None:
        deadline = dt.datetime.combine(morning, dt.time.fromisoformat(p.usual_wake), now.tzinfo) \
            - dt.timedelta(minutes=p.max_earlier_min)
        if now >= deadline:
            notice_only, wake = True, p.usual_wake

    msg = (f"{target.depart} {p.from_station} 출발 열차는 약 {pred.delay_lo}~{pred.delay_hi}분 지연될 예정이라, "
           f"{p.to_station}에 {pred.arrive_lo}~{pred.arrive_hi}에 도착할 예정입니다.")
    if recommended.train_no != target.train_no:
        msg += (f" {p.arrive_by}까지 가려면 {recommended.depart} 열차를 타세요"
                f"({p.to_station} {rec_pred.arrive_lo}~{rec_pred.arrive_hi} 도착 예상).")
        if notice_only:
            msg += " 알람을 옮길 마감이 지나 평소대로 깨웠어요. 서두르세요."
        else:
            msg += f" 그래서 알람을 {shift}분 당겨 {wake}에 깨웠어요."
        if to_min(rec_pred.arrive_hi) > to_min(p.arrive_by):
            msg += " 당길 수 있는 최대치라 그래도 늦을 수 있어요."

    return AlarmDecision(profile_id=p.id, target=target, prediction=pred, recommended=recommended,
                         wake=wake, shift_min=0 if notice_only else shift, message=msg, notice_only=notice_only)
