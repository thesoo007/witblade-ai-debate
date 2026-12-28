"""SQLite 持久化测试。"""
from app import storage


def _use_tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()


def test_save_load_list_cleanup(tmp_path, monkeypatch):
    _use_tmp_db(tmp_path, monkeypatch)
    snapshot = {
        "session_id": "s1",
        "topic": "测试话题",
        "rounds": 2,
        "stage": "done",
        "done": True,
        "personas": [{"id": "p1", "name": "杠精本精"}],
        "transcript": [],
        "claims": [],
        "attacks": [],
        "votes": {"pro": 1, "con": 0, "laugh": 0},
        "heckles": [],
        "verdict": {"best_debater": "p1"},
    }
    events = [{"type": "meta"}, {"type": "done"}]
    storage.save_session("s1", "测试话题", 2, snapshot, events, 1000.0)

    loaded = storage.load_session("s1")
    assert loaded is not None
    assert loaded["snapshot"]["topic"] == "测试话题"
    assert loaded["events"] == events

    rows = storage.list_sessions()
    assert len(rows) == 1
    assert rows[0]["session_id"] == "s1"
    assert rows[0]["best_debater"] == "杠精本精"
    assert rows[0]["done"] == 1

    # upsert：事件流变长
    storage.save_session(
        "s1", "测试话题", 2, snapshot, events + [{"type": "extra"}], 1000.0
    )
    loaded = storage.load_session("s1")
    assert len(loaded["events"]) == 3


def test_cleanup_by_age(tmp_path, monkeypatch):
    _use_tmp_db(tmp_path, monkeypatch)
    snapshot = {
        "session_id": "old",
        "topic": "旧场次",
        "done": True,
        "personas": [],
        "verdict": None,
    }
    storage.save_session("old", "旧场次", 1, snapshot, [], 1000.0)
    with storage._lock:
        conn = storage._connect()
        conn.execute("UPDATE sessions SET updated_at=1 WHERE session_id='old'")
        conn.commit()
        conn.close()
    deleted = storage.cleanup(max_age_days=30, max_sessions=200)
    assert deleted == 1
    assert storage.load_session("old") is None
