"""FastAPI 앱. 화면(/app)과 API(/api)를 같은 주소로 내보낸다(#68과 같은 구조)."""
from __future__ import annotations

import datetime as dt
import hmac

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import config
from app.schemas import SourceItem
from app.store import ENGINE, KST, nights

app = FastAPI(title="새벽 알람 에이전트 (플랜 B)", docs_url="/docs")


def require_token(x_demo_token: str = Header(default="")) -> None:
    """DEMO_TOKEN이 설정돼 있으면 상태를 바꾸는 요청에 같은 값을 요구한다."""
    if config.DEMO_TOKEN and not hmac.compare_digest(x_demo_token, config.DEMO_TOKEN):
        raise HTTPException(status_code=401, detail="X-Demo-Token이 필요합니다")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse("/app/")


@app.get("/api/state")
def state() -> dict:
    return ENGINE.state()


@app.get("/api/nights")
def list_nights() -> list[dict]:
    return [{"id": n["id"], "title": n["title"], "morning": n["morning"], "count": len(n["items"]),
             "description": n.get("description", "")} for n in nights().values()]


@app.get("/api/nights/{night_id}")
def get_night(night_id: str) -> dict:
    n = nights().get(night_id)
    if n is None:
        raise HTTPException(404, "그런 밤 재생 자료가 없습니다")
    return n


@app.post("/api/nights/{night_id}/start", dependencies=[Depends(require_token)])
def start_night(night_id: str) -> dict:
    if night_id not in nights():
        raise HTTPException(404, "그런 밤 재생 자료가 없습니다")
    ENGINE.reset(night_id)
    return ENGINE.state()


@app.post("/api/nights/{night_id}/step/{index}", dependencies=[Depends(require_token)])
def step_night(night_id: str, index: int) -> dict:
    n = nights().get(night_id)
    if n is None or not 0 <= index < len(n["items"]):
        raise HTTPException(404, "그런 글이 없습니다")
    if ENGINE.night_id != night_id:
        ENGINE.reset(night_id)
    row = n["items"][index]
    return ENGINE.process(SourceItem(**row["item"]), dt.datetime.fromisoformat(row["at"]))


class CheckText(BaseModel):
    title: str = ""
    text: str = Field(min_length=5, max_length=config.MAX_TEXT_CHARS)


@app.post("/api/check-text", dependencies=[Depends(require_token)])
def check_text(body: CheckText) -> dict:
    """무대에서 기사·공지를 붙여 넣어 바로 판단해 보는 입구."""
    item = SourceItem(id=f"live-{dt.datetime.now(KST):%H%M%S}", source_type="live", title=body.title, text=body.text)
    return ENGINE.process(item)


@app.post("/api/demo/reset", dependencies=[Depends(require_token)])
def reset() -> dict:
    ENGINE.reset()
    return ENGINE.state()


app.mount("/app", StaticFiles(directory=config.ROOT / "app" / "static", html=True), name="static")
