"""키워드 규칙(기준선). LLM과 같은 모양을 돌려준다.

일부러 단순하다. 「파업 철회」에서도 「파업」을 보고 파업으로 판단한다.
화면의 「키워드 규칙이었다면」 줄과 평가표의 기준선으로 쓰고, LLM이 실패할 때 비상용으로도 쓴다.
"""
from app.engine.lines import find_lines
from app.schemas import EventExtraction

# 앞에 있을수록 먼저 맞춘다
KEYWORDS = [
    ("파업", "strike"),
    ("준법", "work_to_rule"),
    ("안전운행", "work_to_rule"),
    ("태업", "work_to_rule"),
    ("고장", "breakdown"),
    ("장애", "breakdown"),
    ("단전", "breakdown"),
    ("사고", "accident"),
    ("시위", "protest"),
    ("무정차", "protest"),
    ("폭설", "weather"),
    ("대설", "weather"),
    ("한파", "weather"),
    ("지연", "delay"),
]


def keyword_extract(text: str) -> EventExtraction:
    event = "other"
    hit = ""
    for word, ev in KEYWORDS:
        if word in text:
            event, hit = ev, word
            break
    lines = find_lines(text)
    is_event = event != "other"
    return EventExtraction(
        is_transit_disruption_news=is_event,
        event_type=event,
        status="ongoing" if is_event else "unknown",
        operator="모름",
        lines=lines,
        starts=None,
        ends=None,
        affects_next_morning="yes" if is_event else "no",
        delay_min_in_text=None,
        evidence=hit,
        confidence=0.5,
        summary_ko=f"키워드 「{hit}」" if hit else "키워드 없음",
    )
