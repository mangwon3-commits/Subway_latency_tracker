"""조용히 틀릴 수 있는 계산만 검사한다. LLM은 부르지 않는다."""
import datetime as dt

from fastapi.testclient import TestClient

from app.engine.lines import find_lines
from app.engine.predict import EventBook, decide
from app.engine.rules import keyword_extract
from app.main import app
from app.schemas import EventExtraction
from app.store import KST, profiles


def ev(event_type, status="ongoing", operator="모름", lines=(), affects="yes", conf=0.9, delay=None):
    return EventExtraction(
        is_transit_disruption_news=event_type != "other", event_type=event_type, status=status,
        operator=operator, lines=list(lines), starts=None, ends=None, affects_next_morning=affects,
        delay_min_in_text=delay, evidence="", confidence=conf, summary_ko=event_type)


def prof(pid):
    return next(p for p in profiles() if p.id == pid)


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_lines_range_and_operator_words():
    assert find_lines("서울 지하철 1~8호선 정상 운행") == [f"{i}호선" for i in range(1, 9)]
    assert "1호선" in find_lines("수도권 광역전철 445대 지연")
    assert find_lines("2호선 강남역") == ["2호선"]


def test_keyword_trap_is_kept_as_baseline():
    # 기준선은 일부러 단순하다: 「파업 철회」도 파업으로 본다. 이 함정이 화면의 비교 줄이 된다
    assert keyword_extract("서울지하철 노사 극적 타결, 파업 철회").event_type == "strike"


def test_normal_day_no_shift():
    for p in profiles():
        d = decide(p, EventBook())
        assert d.shift_min == 0 and d.wake == p.usual_wake


def test_korail_work_to_rule_moves_korail_lines_only():
    book = EventBook()
    book.apply(ev("work_to_rule", operator="코레일"), "a")
    assert decide(prof("guro"), book).shift_min > 0        # 1호선 코레일 구간
    assert decide(prof("sindorim"), book).shift_min == 0   # 2호선은 서울교통공사만


def test_settlement_restores_alarm():
    book = EventBook()
    book.apply(ev("strike", status="announced", operator="서울교통공사"), "a")
    assert decide(prof("sindorim"), book).shift_min > 0
    book.apply(ev("settlement", status="cancelled", operator="서울교통공사"), "b")
    assert decide(prof("sindorim"), book).shift_min == 0


def test_low_confidence_does_not_move_alarm():
    book = EventBook()
    book.apply(ev("strike", operator="서울교통공사", conf=0.3), "a")
    assert decide(prof("sindorim"), book).shift_min == 0


def test_shift_never_exceeds_cap():
    book = EventBook()
    book.apply(ev("breakdown", lines=["4호선"], delay=120), "a")
    p = prof("sanbon")
    assert 0 < decide(p, book).shift_min <= p.max_earlier_min


def test_after_deadline_notice_only():
    book = EventBook()
    book.apply(ev("strike", operator="서울교통공사"), "a")
    p = prof("sindorim")
    morning = dt.date(2026, 11, 25)
    late = dt.datetime(2026, 11, 25, 6, 50, tzinfo=KST)   # 07:00 알람, 최대 30분 → 06:30이 마감
    d = decide(p, book, late, morning)
    assert d.notice_only and d.wake == p.usual_wake
