"""LLM 어댑터: 진짜 API를 부르지 않고 가짜 HTTP로 요청 모양과 실패 처리만 본다."""
import json

import anthropic
import httpx2

from app import config
from app.engine import llm

GOOD = {
    "is_transit_disruption_news": True, "event_type": "settlement", "status": "cancelled", "operator": "서울교통공사",
    "lines": [], "starts": None, "ends": None, "affects_next_morning": "yes", "delay_min_in_text": None,
    "evidence": "파업 철회", "confidence": 0.93, "summary_ko": "서울지하철 노사 타결, 파업 철회",
}


def fake_client(handler):
    return anthropic.Anthropic(api_key="test-key", max_retries=0,
                               http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))


def test_parse_request_shape_and_result(monkeypatch):
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        seen["beta"] = request.headers.get("anthropic-beta", "")
        return httpx2.Response(200, json={
            "id": "msg_test", "type": "message", "role": "assistant", "model": config.LLM_MODEL,
            "content": [{"type": "text", "text": json.dumps(GOOD, ensure_ascii=False)}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 10}})

    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(llm, "_client", fake_client(handler))
    res = llm.extract("노사가 합의서에 서명해 첫차부터 정상 운행한다.", title="파업 철회", now_iso="2026-11-25T03:10+09:00")
    assert res.source == "llm" and res.extraction.event_type == "settlement"
    body = seen["body"]
    assert body["model"] == config.LLM_MODEL
    assert body["output_config"]["effort"] == config.LLM_EFFORT
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in seen["beta"]
    assert "<article>" in body["messages"][0]["content"]   # 남의 글은 태그 안에


def test_api_error_falls_back_to_rule(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(llm, "_client", fake_client(lambda r: httpx2.Response(500, json={"type": "error", "error": {"type": "api_error", "message": "boom"}})))
    res = llm.extract("4호선 열차 고장으로 지연", title="")
    assert res.source == "rule" and res.error.startswith("api_500")
    assert res.extraction.event_type == "breakdown"
