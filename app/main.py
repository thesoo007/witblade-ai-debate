"""FastAPI 入口：会话、SSE 流式、投票/插话、导出、静态前端。"""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, storage
from .characters import DEFAULT_DEBATER_IDS, DEFAULT_HOST_ID, list_characters
from .orchestrator import DebateSession, SESSIONS, create_session
from .personas import TOPICS, random_topic
from .security import sanitize_topic

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "Connection": "keep-alive",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.init_db()
    storage.cleanup(max_age_days=30, max_sessions=200)
    yield


app = FastAPI(title="辞锋 Witblade", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateIn(BaseModel):
    topic: str = ""
    rounds: int = 0
    debater_ids: list[str] = []
    sides: list[str] = []
    host_id: str = ""


class VoteIn(BaseModel):
    choice: str


class HeckleIn(BaseModel):
    text: str


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "mock": config.MOCK,
        "model": config.MODEL,
        "has_key": bool(config.API_KEY),
    }


@app.get("/api/topics")
async def topics():
    return {"topics": TOPICS}


@app.get("/api/characters")
async def characters():
    return {
        "characters": list_characters(),
        "default_debaters": list(DEFAULT_DEBATER_IDS),
        "default_host": DEFAULT_HOST_ID,
    }


@app.post("/api/session")
async def new_session(body: CreateIn):
    try:
        config.ensure_key()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    raw_topic = (body.topic or "").strip()
    try:
        topic = sanitize_topic(raw_topic) if raw_topic else ""
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    topic = topic or random_topic()
    rounds = body.rounds or config.DEFAULT_ROUNDS
    rounds = max(1, min(5, int(rounds)))
    try:
        session = create_session(
            topic,
            rounds,
            debater_ids=body.debater_ids,
            host_id=body.host_id,
            sides=body.sides,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "session_id": session.session_id,
        "topic": session.topic,
        "rounds": session.rounds,
        "personas": session.personas,
        "host": session.host,
        "mock": config.MOCK,
    }


@app.get("/api/sessions")
async def list_sessions(limit: int = 20):
    limit = max(1, min(100, int(limit)))
    return {"sessions": storage.list_sessions(limit=limit)}


def _session(sid: str):
    session = SESSIONS.get(sid)
    if session is not None:
        return session
    stored = storage.load_session(sid)
    if stored is None:
        raise HTTPException(status_code=404, detail="session not found")
    session = DebateSession.from_snapshot(stored["snapshot"], stored["events"])
    SESSIONS[sid] = session
    return session


@app.get("/api/session/{sid}/stream")
async def stream(sid: str, replay: bool = False):
    session = _session(sid)

    if replay:
        events = list(session.events)

        async def replay_gen():
            for event in events:
                kind = event.get("type")
                if kind in ("turn_token", "turn_start"):
                    await asyncio.sleep(0.012)
                elif kind == "turn_done":
                    await asyncio.sleep(0.15)
                elif kind in ("stage", "verdict"):
                    await asyncio.sleep(0.35)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            replay_gen(),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )

    async def gen():
        async for event in session.subscribe():
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@app.post("/api/session/{sid}/vote")
async def vote(sid: str, body: VoteIn):
    session = _session(sid)
    try:
        votes = session.add_vote(body.choice)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "votes": votes}


@app.post("/api/session/{sid}/heckle")
async def heckle(sid: str, body: HeckleIn):
    session = _session(sid)
    try:
        session.add_heckle(body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


@app.get("/api/session/{sid}/state")
async def state(sid: str):
    return _session(sid).snapshot()


@app.get("/api/session/{sid}/export")
async def export(sid: str, format: str = "md"):
    session = _session(sid)
    if format == "json":
        return JSONResponse(session.snapshot())
    return JSONResponse(
        {
            "filename": f"辞锋Witblade_{session.session_id}.md",
            "content": session.export_markdown(),
        }
    )


if WEB.exists():
    app.mount("/static", StaticFiles(directory=str(WEB)), name="static")


@app.get("/")
async def index():
    idx = WEB / "index.html"
    if not idx.exists():
        return JSONResponse({"message": "web/index.html 未找到"}, status_code=404)
    return FileResponse(str(idx))
