"""SQLite 会话持久化：保存赛场快照与事件流，支持历史列表与事件级回放。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

from .config import ROOT

DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "witblade.db"

_lock = threading.Lock()
_initialized: set[str] = set()


def _connect() -> sqlite3.Connection:
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    path = str(DB_PATH)
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    rounds INTEGER NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    best_debater TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    state_json TEXT NOT NULL,
                    events_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_sessions_updated "
                "ON sessions(updated_at DESC)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS characters (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()
    _initialized.add(path)


def _ensure_db() -> None:
    if str(DB_PATH) not in _initialized:
        init_db()


def save_session(
    session_id: str,
    topic: str,
    rounds: int,
    snapshot: dict,
    events: list[dict],
    created_at: float,
) -> None:
    _ensure_db()
    now = time.time()
    done = 1 if snapshot.get("done") else 0
    verdict = snapshot.get("verdict") or {}
    best_id = str(verdict.get("best_debater") or "")
    names = {p.get("id"): p.get("name") for p in snapshot.get("personas", [])}
    best_name = str(names.get(best_id, best_id))

    snapshot = dict(snapshot)
    snapshot.setdefault("created_at", created_at)

    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO sessions
                    (session_id, topic, rounds, done, best_debater,
                     created_at, updated_at, state_json, events_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    topic=excluded.topic,
                    rounds=excluded.rounds,
                    done=excluded.done,
                    best_debater=excluded.best_debater,
                    updated_at=excluded.updated_at,
                    state_json=excluded.state_json,
                    events_json=excluded.events_json
                """,
                (
                    session_id,
                    topic,
                    rounds,
                    done,
                    best_name,
                    created_at,
                    now,
                    json.dumps(snapshot, ensure_ascii=False),
                    json.dumps(events, ensure_ascii=False),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def load_session(session_id: str) -> dict | None:
    """返回 {"snapshot": dict, "events": list}，不存在返回 None。"""
    _ensure_db()
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT state_json, events_json FROM sessions WHERE session_id=?",
                (session_id,),
            ).fetchone()
        finally:
            conn.close()
    if row is None:
        return None
    return {
        "snapshot": json.loads(row["state_json"]),
        "events": json.loads(row["events_json"]),
    }


def list_sessions(limit: int = 20) -> list[dict]:
    _ensure_db()
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT session_id, topic, rounds, done, best_debater, "
                "created_at, updated_at FROM sessions "
                "ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        finally:
            conn.close()
    return [dict(row) for row in rows]


def cleanup(max_age_days: int = 30, max_sessions: int = 200) -> int:
    """清理超期会话，并只保留最近的 max_sessions 场。返回删除数量。"""
    _ensure_db()
    cutoff = time.time() - max_age_days * 86400
    deleted = 0
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                "DELETE FROM sessions WHERE updated_at < ?", (cutoff,)
            )
            deleted += cur.rowcount
            cur = conn.execute(
                "DELETE FROM sessions WHERE session_id NOT IN ("
                "SELECT session_id FROM sessions ORDER BY updated_at DESC LIMIT ?)",
                (max_sessions,),
            )
            deleted += cur.rowcount
            conn.commit()
        finally:
            conn.close()
    return deleted


# ------------------------------------------------------------------ 自定义角色
def save_character(data: dict) -> str:
    _ensure_db()
    cid = str(data.get("id") or "")
    if not cid:
        raise ValueError("角色缺少 id")
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO characters (id, name, data_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    data_json=excluded.data_json,
                    updated_at=excluded.updated_at
                """,
                (
                    cid,
                    str(data.get("name") or ""),
                    json.dumps(data, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return cid


def load_character(cid: str) -> dict | None:
    _ensure_db()
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT data_json FROM characters WHERE id=?", (cid,)
            ).fetchone()
        finally:
            conn.close()
    if row is None:
        return None
    return json.loads(row["data_json"])


def list_custom_characters() -> list[dict]:
    _ensure_db()
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT data_json FROM characters ORDER BY created_at ASC"
            ).fetchall()
        finally:
            conn.close()
    return [json.loads(r["data_json"]) for r in rows]


def delete_character(cid: str) -> bool:
    _ensure_db()
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM characters WHERE id=?", (cid,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
