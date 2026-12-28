"""编排器测试：mock 模式跑完整场辩论 + 持久化 + 重建 + 导出。"""
import asyncio

from app import config, storage
from app.orchestrator import DebateSession
from app.personas import make_personas


def test_mock_debate_runs_and_persists(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()
    monkeypatch.setattr(config, "MOCK", True)

    session = DebateSession(
        session_id="t1",
        topic="测试话题",
        rounds=1,
        personas=make_personas(),
    )
    asyncio.run(session.run())

    assert session.stage == "done"
    assert len(session.transcript) == 3 + 3 + 3
    assert session.verdict is not None

    stored = storage.load_session("t1")
    assert stored is not None
    assert stored["snapshot"]["topic"] == "测试话题"
    assert any(e["type"] == "done" for e in stored["events"])

    restored = DebateSession.from_snapshot(stored["snapshot"], stored["events"])
    assert restored.topic == "测试话题"
    assert len(restored.transcript) == 9
    assert restored.verdict is not None
    assert restored.done is True

    md = session.export_markdown()
    assert "论点反驳关系" in md
    assert "mermaid" in md
