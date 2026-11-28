"""환경변수 설정. 키 값은 서버 환경변수로만 받고 화면 코드에는 넣지 않는다."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# LLM: anthropic | rule(키워드 규칙만, 비상 스위치)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-opus-5-5")
LLM_EFFORT = os.getenv("LLM_EFFORT", "low")
LLM_TIMEOUT_SEC = float(os.getenv("LLM_TIMEOUT_SEC", "8"))

# 시간표: demo(시연용 가상 시간표) | seoul_api(서울교통공사 열차시간표 API, 키 필요 — 아직 미구현)
TIMETABLE_PROVIDER = os.getenv("TIMETABLE_PROVIDER", "demo")

# 설정돼 있으면 상태를 바꾸는 POST 요청에 X-Demo-Token 헤더가 필요하다(캠퍼스망에서 남이 초기화·LLM 호출을 못 하게)
DEMO_TOKEN = os.getenv("DEMO_TOKEN", "")

# 글 하나 최대 길이(비용·남용 방지)
MAX_TEXT_CHARS = 2000

# LLM 확신이 이 값보다 낮으면 알람을 옮기지 않고 알림만 한다
MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE", "0.6"))

# 사건 종류별로 더할 지연 범위(분). 공개 데이터로 잰 값이 아니라 가정값이다. 화면에도 「가정」으로 표시한다.
EVENT_EXTRA_MIN = {
    "strike": (15, 40),
    "work_to_rule": (5, 20),
    "breakdown": (10, 30),
    "accident": (5, 20),
    "protest": (5, 15),
    "weather": (5, 20),
    "delay": (5, 15),
}
