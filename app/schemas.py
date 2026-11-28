"""데이터 모양. LLM 추출(EventExtraction)과 화면·API가 같이 쓴다."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "strike",        # 파업(예고·진행)
    "work_to_rule",  # 준법투쟁·안전운행 투쟁·태업
    "settlement",    # 노사 타결·파업 철회·유보
    "breakdown",     # 차량 고장·신호·선로 장애·단전
    "accident",      # 승객 사고 등
    "protest",       # 시위·무정차 통과
    "weather",       # 폭설·한파 등으로 운행 영향
    "delay",         # 원인 미상 지연
    "recovered",     # 복구 완료·정상 운행 재개
    "normal",        # 정상 운행 안내
    "other",         # 출근 열차와 무관
]
Status = Literal["announced", "ongoing", "cancelled", "ended", "unknown"]
Operator = Literal["서울교통공사", "코레일", "기타", "모름"]


class SourceItem(BaseModel):
    """밤사이 들어온 글 하나(공지·기사·노조 발표)."""
    id: str
    source_type: str = "news"
    publisher: str = ""
    url: str = ""
    published_at: str | None = None
    title: str = ""
    text: str = Field(max_length=4000)


class EventExtraction(BaseModel):
    """글 하나를 읽고 알아낸 것. LLM 구조화 출력과 키워드 규칙이 같은 모양을 돌려준다."""
    is_transit_disruption_news: bool
    event_type: EventType
    status: Status
    operator: Operator
    lines: list[str]                       # 예: ["1호선", "4호선"]. 글에 노선이 없으면 빈 목록
    starts: str | None                     # 자유 형식. 예: "2026-11-26 첫차"
    ends: str | None
    affects_next_morning: Literal["yes", "no", "unclear"]
    delay_min_in_text: int | None          # 글에 적힌 지연 분(없으면 null). 추측하지 않는다
    evidence: str                          # 판단 근거가 된 원문 구절 그대로
    confidence: float                      # 0~1
    summary_ko: str                        # 한 줄 요약


class Profile(BaseModel):
    """사용자 한 명의 출근·등교 설정."""
    id: str
    name: str
    line: str                  # "4호선"
    direction: str             # "상행" | "하행" | "내선" | "외선" ...
    from_station: str
    to_station: str
    desired_departure: str     # "07:32" 타고 싶은 열차 시각(이 시각 이후 첫 열차)
    arrive_by: str             # "08:50" 도착 마감
    usual_wake: str            # "06:40"
    minutes_to_station: int = 15   # 일어나서 역 승강장까지(준비 포함)
    max_earlier_min: int = 30      # 알람을 당길 수 있는 최대 분


class Train(BaseModel):
    train_no: str
    line: str
    direction: str
    depart_station: str
    depart: str      # "HH:MM"
    arrive_station: str
    arrive: str      # "HH:MM"
    demo: bool = True


class Prediction(BaseModel):
    """열차 하나의 지연 예측."""
    delay_lo: int
    delay_hi: int
    arrive_lo: str
    arrive_hi: str
    basis: list[str]          # 사람이 읽을 근거 줄
    events: list[str]         # 반영한 사건 요약


class AlarmDecision(BaseModel):
    profile_id: str
    target: Train
    prediction: Prediction
    recommended: Train          # 실제로 타라고 권하는 열차(앞 열차일 수 있음)
    wake: str                   # 최종 알람 시각
    shift_min: int              # 평소보다 몇 분 당겼나(+) / 늦췄나(-)
    message: str                # 알람이 울릴 때 읽어 줄 문장
    notice_only: bool = False   # 마감이 지나 알람은 못 옮기고 알림만
