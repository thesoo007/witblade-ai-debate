"""编排器测试：mock 模式跑完整场辩论 + 持久化 + 重建 + 导出。"""
import asyncio

from app import config, storage
from app.characters import build_cast
from app.models import TurnOut
from app.orchestrator import DebateSession


def test_mock_debate_runs_and_persists(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()
    monkeypatch.setattr(config, "MOCK", True)

    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        host_id="jiangwen",
    )
    session = DebateSession(
        session_id="t1",
        topic="测试话题",
        rounds=1,
        personas=personas,
        host=host,
    )
    asyncio.run(session.run())

    assert session.stage == "done"
    assert len(session.transcript) == 3 + 3 + 3
    assert session.verdict is not None
    assert len(session.host_comments) == 1
    assert any(e["type"] == "host_comment" for e in session.events)

    stored = storage.load_session("t1")
    assert stored is not None
    assert stored["snapshot"]["topic"] == "测试话题"
    assert any(e["type"] == "done" for e in stored["events"])

    restored = DebateSession.from_snapshot(stored["snapshot"], stored["events"])
    assert restored.topic == "测试话题"
    assert len(restored.transcript) == 9
    assert restored.verdict is not None
    assert restored.done is True
    assert len(restored.host_comments) == 1

    md = session.export_markdown()
    assert "论点反驳关系" in md
    assert "mermaid" in md


def test_closing_requires_pending_response(monkeypatch):
    monkeypatch.setattr(config, "MOCK", False)
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        sides=["pro", "pro", "con"],
        host_id="jiangwen",
    )
    session = DebateSession(
        session_id="t2",
        topic="测试话题",
        rounds=1,
        personas=personas,
        host=host,
        persist=False,
    )
    session.claims = [
        {"id": "c1", "speaker": "socrates", "speaker_name": "苏格拉底", "side": "pro", "text": "A", "argument": "a"},
        {"id": "c2", "speaker": "zhuangzi", "speaker_name": "庄子", "side": "pro", "text": "B", "argument": "b"},
        {"id": "c3", "speaker": "luxun", "speaker_name": "鲁迅", "side": "con", "text": "C", "argument": "c"},
    ]
    session.attacks = [
        {
            "id": "a1",
            "from": "socrates",
            "from_name": "苏格拉底",
            "target_claim": "c3",
            "target_speaker": "luxun",
            "source_claim": "c1",
            "answered": False,
        }
    ]
    assert "c1" in session._pending_text("luxun")
    persona = next(p for p in personas if p["id"] == "luxun")

    good = TurnOut(
        stage="closing",
        stance="con",
        claim="回应你",
        argument="你说的有问题。",
        rebuttal_to="c1",
        one_liner="",
        confidence=0.8,
    )
    assert session._validate_turn(good, persona, "closing") is None

    bad = TurnOut(
        stage="closing",
        stance="con",
        claim="总结",
        argument="我就说这么多。",
        rebuttal_to=None,
        one_liner="",
        confidence=0.8,
    )
    assert "结辩" in session._validate_turn(bad, persona, "closing")

    session._record_turn(persona, good)
    assert session.attacks[0]["answered"] is True
    assert len(session.attacks) == 1  # 结辩不产生新攻击


def test_heckle_becomes_pending_and_is_cleared(monkeypatch):
    monkeypatch.setattr(config, "MOCK", True)
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        host_id="jiangwen",
    )
    session = DebateSession(
        session_id="t3",
        topic="猫和狗谁更好",
        rounds=1,
        personas=personas,
        host=host,
        persist=False,
    )
    session.add_heckle("猫赢了！")
    assert session.heckles[-1] == "猫赢了！"
    assert session.pending_heckle == "猫赢了！"

    from app.prompts import build_turn_messages

    msgs = build_turn_messages(
        persona=personas[0],
        topic="猫和狗谁更好",
        stage="opening",
        ledger_text="",
        recent_text="",
        votes={"pro": 0, "con": 0, "laugh": 0},
        heckles=session.heckles,
        required_heckle=session.pending_heckle,
    )
    assert "本轮必须回应的观众插话" in msgs[1]["content"]
    assert "猫赢了！" in msgs[1]["content"]

    asyncio.run(session.run())
    assert session.pending_heckle == ""
    assert any(e["type"] == "heckle_answered" for e in session.events)
