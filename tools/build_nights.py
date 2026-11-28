"""수집한 글(JSONL)로 「밤 재생」 자료를 만든다.

입력: data/items/*.jsonl (한 줄에 글 하나: id, publisher, url, published_at, title, text, draft_label …)
출력: data/nights/<id>.json  — 화면의 [다음 글 ▶]이 이 순서대로 보낸다.

게시 시각(published_at)이 밤 구간 안에 있는 글만 넣고, 시각 순으로 늘어놓는다.
실행: python -I tools/build_nights.py
"""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = dt.timezone(dt.timedelta(hours=9))

NIGHTS = [
    dict(id="n1124", title="11/24 밤 → 11/25 아침 · 서울지하철 파업 예고와 새벽 타결",
         start="2026-11-23T12:00", end="2026-11-25T07:00", morning="2026-11-25",
         description="파업 예고에 알람을 당겼다가, 새벽 타결 소식에 평소대로 되돌린다. 키워드 규칙은 「파업 철회」의 「파업」을 보고 계속 당긴다."),
    dict(id="n1127", title="11/27 밤 → 11/28 아침 · 철도노조 안전운행 투쟁",
         start="2026-11-25T12:00", end="2026-11-28T07:00", morning="2026-11-28",
         description="코레일 구간(1호선, 4호선 산본)만 당기고 2호선은 그대로 둔다."),
]


def parse_time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=KST)


def load_items() -> list[dict]:
    items = []
    for f in sorted((ROOT / "data/items").glob("*.jsonl")):
        for raw in f.read_text(encoding="utf-8").splitlines():
            if raw.strip():
                items.append(json.loads(raw))
    return items


def main() -> None:
    items = load_items()
    out_dir = ROOT / "data/nights"
    out_dir.mkdir(parents=True, exist_ok=True)
    for spec in NIGHTS:
        start = parse_time(spec["start"])
        end = parse_time(spec["end"])
        rows = []
        for it in items:
            t = parse_time(it.get("published_at"))
            if t and start <= t <= end:
                rows.append({"at": t.astimezone(KST).isoformat(), "item": {
                    "id": it["id"], "source_type": it.get("source_type", "news"), "publisher": it.get("publisher", ""),
                    "url": it.get("url", ""), "published_at": it.get("published_at"), "title": it.get("title", ""),
                    "text": it["text"]}})
        rows.sort(key=lambda r: r["at"])
        night = {k: spec[k] for k in ("id", "title", "morning", "description")} | {"items": rows}
        (out_dir / f"{spec['id']}.json").write_text(json.dumps(night, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"ok  {spec['id']}  글 {len(rows)}건")


if __name__ == "__main__":
    main()
