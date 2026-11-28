"""노선 이름 찾기와 운영사별 노선 묶음."""
import re

SEOUL_METRO = [f"{i}호선" for i in range(1, 9)]
# 코레일이 운영하는 수도권 광역전철. 1·3·4호선은 코레일 직결 구간만 해당한다.
KORAIL_METRO = ["1호선", "3호선", "4호선", "경의중앙선", "수인분당선", "경춘선", "경강선", "서해선"]
NAMED = ["경의중앙선", "수인분당선", "신분당선", "공항철도", "경춘선", "경강선", "서해선",
         "우이신설선", "신림선", "김포골드라인", "GTX-A", "9호선"]

_RANGE = re.compile(r"([1-9])\s*[~∼\-]\s*([1-9])\s*호선")
_ONE = re.compile(r"(?<![0-9~∼\-])([1-9])\s*호선")


def find_lines(text: str) -> list[str]:
    """글에서 노선 이름을 찾는다. 「1~8호선」은 펼친다. 순서는 처음 나온 순."""
    found: list[str] = []

    def add(name: str) -> None:
        if name not in found:
            found.append(name)

    for a, b in _RANGE.findall(text):
        for i in range(int(a), int(b) + 1):
            add(f"{i}호선")
    for n in _ONE.findall(text):
        add(f"{n}호선")
    for name in NAMED:
        if name in text:
            add(name)
    if not found and re.search(r"수도권\s*(광역)?전철|광역전철", text):
        found.extend(KORAIL_METRO)
    if not found and re.search(r"서울\s*지하철|서울교통공사", text):
        found.extend(SEOUL_METRO)
    return found


def lines_for(operator: str, lines: list[str]) -> list[str]:
    """LLM이 노선을 비워 두고 운영사만 알려 준 경우 운영사 노선 전체로 본다."""
    if lines:
        return lines
    if operator == "서울교통공사":
        return SEOUL_METRO
    if operator == "코레일":
        return KORAIL_METRO
    return []
