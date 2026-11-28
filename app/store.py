"""메모리 저장과 처리 순서. 파드 1개(replicas: 1, strategy: Recreate)일 때만 맞는다.

LLM 판단과 키워드 규칙 판단을 나란히 굴려, 화면에 「키워드 규칙이었다면」을 같이 보여 준다.
"""
from __future__ import annotations

import datetime as dt
import json
import threading
from functools import lru_cache

from app import config
from app.engine import llm
from app.engine.predict import TYPE_KO, EventBook, decide
from app.engine.rules import keyword_extract
from app.schemas import Profile, SourceItem

KST = dt.timezone(dt.timedelta(hours=9))


@lru_cache(maxsize=1)
def profiles() -> list[Profile]:
    raw = json.loads((config.DATA / "profiles.json").read_text(encoding="utf-8"))
    return [Profile(**p) for p in raw]


def nights() -> dict[str, dict]:
    out = {}
    for f in sorted((config.DATA / "nights").glob("*.json")):
        n = json.loads(f.read_text(encoding="utf-8"))
        out[n["id"]] = n
    return out


class Engine:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self, night_id: str | None = None) -> None:
        with getattr(self, "lock", threading.Lock()):
            self.night_id = night_id
            self.book_llm = EventBook()
            self.book_rule = EventBook(min_conf=0.0)
            self.log: list[dict] = []
            night = nights().get(night_id) if night_id else None
            self.morning = dt.date.fromisoformat(night["morning"]) if night else None

    def _decisions(self, book: EventBook, now: dt.datetime | None) -> dict:
        out = {}
        for p in profiles():
            d = decide(p, book, now, self.morning)
            out[p.id] = d.model_dump() if d else None
        return out

    def process(self, item: SourceItem, now: dt.datetime | None = None) -> dict:
        now = now or dt.datetime.now(KST)
        res = llm.extract(item.text, title=item.title, published_at=item.published_at, now_iso=now.isoformat())
        rule_x = keyword_extract(f"{item.title} {item.text}")
        with self.lock:
            if res.source == "llm":
                changes = self.book_llm.apply(res.extraction, item.id)
            else:  # LLM이 꺼졌거나 실패 → 키워드 규칙 결과로 반영하고 그렇다고 표시
                changes = ["LLM 없음 → 키워드 규칙으로 처리"] + self.book_llm.apply(res.extraction, item.id, min_conf=0.0)
            rule_changes = self.book_rule.apply(rule_x, item.id)
            entry = {
                "at": now.isoformat(),
                "item": item.model_dump(),
                "llm": {"extraction": res.extraction.model_dump(), "source": res.source, "ms": res.ms,
                        "error": res.error, "model": res.model,
                        "type_ko": TYPE_KO.get(res.extraction.event_type, "")},
                "rule": {"extraction": rule_x.model_dump(), "type_ko": TYPE_KO.get(rule_x.event_type, "")},
                "changes": changes,
                "rule_changes": rule_changes,
                "decisions": self._decisions(self.book_llm, now),
                "rule_decisions": self._decisions(self.book_rule, now),
            }
            self.log.append(entry)
            return entry

    def state(self) -> dict:
        with self.lock:
            return {
                "night_id": self.night_id,
                "morning": self.morning.isoformat() if self.morning else None,
                "profiles": [p.model_dump() for p in profiles()],
                "decisions": self._decisions(self.book_llm, None),
                "rule_decisions": self._decisions(self.book_rule, None),
                "active": [{"group": g, "line": ln, "type": e.event_type, "summary": e.summary}
                           for (g, ln), e in self.book_llm.active.items()],
                "log_count": len(self.log),
            }


ENGINE = Engine()
