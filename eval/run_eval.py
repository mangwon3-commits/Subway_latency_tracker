"""글 이해 평가: 키워드 규칙 대 LLM.

정답: data/items/*.jsonl의 label(사람이 검수한 것)이 있으면 그것, 없으면 draft_label(수집 때 붙인 초안).
초안으로 잰 숫자는 발표에 쓰기 전에 반드시 사람이 검수한다.

지표
- 알람 방향 정확도: 글 하나를 보고 알람을 「당김(earlier)/그대로(none)/되돌림(later)」 중 무엇으로 움직이나
- 함정 정확도: keyword_trap=true인 글(「파업 철회」처럼 낱말만 보면 틀리는 글)만 따로

실행: python -I eval/run_eval.py            (규칙만, 키 없이)
      LLM_PROVIDER=anthropic python eval/run_eval.py   (LLM까지. 글 수만큼 API를 부른다)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.engine.predict import GROUP  # noqa: E402
from app.engine.rules import keyword_extract  # noqa: E402
from app import config  # noqa: E402

LABOR_OPS = set(config.EVENT_EXTRA_MIN)


def effect(x) -> str:
    """추출 결과 → 알람을 어느 쪽으로 움직이나."""
    if x.event_type in ("settlement", "recovered", "normal") or (x.event_type in GROUP and x.status in ("cancelled", "ended")):
        return "later"
    if x.event_type in LABOR_OPS and x.affects_next_morning == "yes" and x.status in ("announced", "ongoing", "unknown"):
        return "earlier"
    return "none"


def main() -> None:
    rows = []
    for f in sorted((ROOT / "data/items").glob("*.jsonl")):
        rows += [json.loads(r) for r in f.read_text(encoding="utf-8").splitlines() if r.strip()]
    use_llm = os.getenv("LLM_PROVIDER", "rule") == "anthropic"
    if use_llm:
        from app.engine import llm
    stats = {"rule": [0, 0, 0, 0], "llm": [0, 0, 0, 0]}  # 맞음, 전체, 함정 맞음, 함정 전체
    draft = 0
    for r in rows:
        lab = r.get("label") or r.get("draft_label") or {}
        draft += "label" not in r
        gold = lab.get("commute_effect")
        if gold not in ("earlier", "none", "later"):
            continue
        trap = bool(lab.get("keyword_trap"))
        preds = {"rule": effect(keyword_extract(f"{r.get('title', '')} {r['text']}"))}
        if use_llm:
            res = llm.extract(r["text"], title=r.get("title", ""), published_at=r.get("published_at"),
                              now_iso=r.get("published_at") or "")
            preds["llm"] = effect(res.extraction) if res.source == "llm" else None
        for k, p in preds.items():
            if p is None:
                continue
            s = stats[k]
            s[0] += p == gold; s[1] += 1
            if trap:
                s[2] += p == gold; s[3] += 1
    print(f"글 {len(rows)}건 (정답이 초안인 글 {draft}건 — 발표 전 사람 검수 필요)")
    print("| 방식 | 알람 방향 정확도 | 함정 글 정확도 |\n|---|---|---|")
    for k, (ok, n, tok, tn) in stats.items():
        if n:
            print(f"| {'키워드 규칙' if k == 'rule' else 'LLM'} | {ok}/{n} = {ok / n:.0%} | "
                  f"{tok}/{tn} = {(tok / tn if tn else 0):.0%} |")


if __name__ == "__main__":
    main()
