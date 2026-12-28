"""编排器测试：mock 模式跑完整场辩论 + 持久化 + 重建 + 导出。"""
import asyncio

from app import config, storage
from app.characters import build_cast
from app.models import TurnOut, VerdictOut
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
    assert all(
        t["evidence"] and t["warrant"] and t["impact"] for t in session.transcript
    )
    assert all(
        t["attack_type"] for t in session.transcript if t["stage"] == "debate"
    )
    assert all(
        t["attack_type"] is None
        for t in session.transcript
        if t["stage"] != "debate"
    )
    assert session.verdict["clash_rulings"]
    assert all(
        row["reason"] and row["claim_refs"] for row in session.verdict["scores"]
    )
    assert session._validate_verdict(VerdictOut.model_validate(session.verdict)) == []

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
    assert restored.transcript[0]["evidence"]
    assert restored.verdict["clash_rulings"]

    md = session.export_markdown()
    assert "论点反驳关系" in md
    assert "mermaid" in md
    assert "**论据**" in md
    assert "**推理**" in md
    assert "**影响**" in md
    assert "**攻击类型**" in md
    assert "**评分依据**" in md
    assert "**焦点裁决**" in md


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
        evidence="你前面的论点缺少论据。",
        warrant="没有论据支撑的断言不能直接推出结论。",
        impact="如果不回应，这个漏洞会让对方占上风。",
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
        evidence="综合本场已摆出的论据。",
        warrant="这些论据都指向反方。",
        impact="反方更值得支持。",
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


def test_turn_requires_argument_structure_and_attack_type(monkeypatch):
    monkeypatch.setattr(config, "MOCK", False)
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        sides=["pro", "pro", "con"],
        host_id="jiangwen",
    )
    session = DebateSession(
        session_id="t4",
        topic="测试话题",
        rounds=1,
        personas=personas,
        host=host,
        persist=False,
    )
    session.claims = [
        {
            "id": "c3",
            "speaker": "luxun",
            "speaker_name": "鲁迅",
            "side": "con",
            "text": "对方没有正面回答",
            "argument": "c",
        }
    ]
    persona = next(p for p in personas if p["id"] == "socrates")

    incomplete = TurnOut(
        stage="opening",
        stance="pro",
        claim="我的观点",
        argument="一段发言。",
    )
    error = session._validate_turn(incomplete, persona, "opening")
    assert error and "论证结构" in error

    opening = TurnOut(
        stage="opening",
        stance="pro",
        claim="我的观点",
        argument="一段发言。",
        evidence="一个具体的日常例子。",
        warrant="这个例子说明主张在现实中成立。",
        impact="接受主张能减少现实中的损失。",
    )
    assert session._validate_turn(opening, persona, "opening") is None

    wrong_stage_type = opening.model_copy(update={"attack_type": "flawed_reasoning"})
    assert "attack_type" in session._validate_turn(
        wrong_stage_type, persona, "opening"
    )

    missing_type = TurnOut(
        stage="debate",
        stance="pro",
        claim="回应你",
        argument="你的推理有问题。",
        evidence="你把个例当成了普遍规律。",
        warrant="个例不能直接推出普遍结论，所以你的论证不成立。",
        impact="如果不纠正，对方会高估这个例子的适用范围。",
        rebuttal_to="c3",
    )
    assert "attack_type" in session._validate_turn(missing_type, persona, "debate")

    good = missing_type.model_copy(update={"attack_type": "flawed_reasoning"})
    assert session._validate_turn(good, persona, "debate") is None


def test_verdict_requires_real_claim_refs_and_clash_rulings(monkeypatch):
    monkeypatch.setattr(config, "MOCK", False)
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        sides=["pro", "pro", "con"],
        host_id="jiangwen",
    )
    session = DebateSession(
        session_id="t5",
        topic="测试话题",
        rounds=1,
        personas=personas,
        host=host,
        persist=False,
    )
    session.claims = [
        {"id": "c1", "speaker": "socrates", "side": "pro", "text": "A"},
        {"id": "c2", "speaker": "zhuangzi", "side": "pro", "text": "B"},
        {"id": "c3", "speaker": "luxun", "side": "con", "text": "C"},
    ]
    session.attacks = [
        {
            "id": "a1",
            "source_claim": "c1",
            "target_claim": "c3",
            "target_speaker": "luxun",
            "answered": False,
            "attack_type": "flawed_reasoning",
        }
    ]
    good = VerdictOut.model_validate(
        {
            "scores": [
                {
                    "debater_id": "socrates",
                    "reason": "论据具体，推理能落到 c1。",
                    "claim_refs": ["c1"],
                },
                {
                    "debater_id": "zhuangzi",
                    "reason": "回应积极，但 c2 的论据偏概括。",
                    "claim_refs": ["c2"],
                },
                {
                    "debater_id": "luxun",
                    "reason": "c3 的反驳有力。",
                    "claim_refs": ["c3"],
                },
            ],
            "best_debater": "socrates",
            "clash_rulings": [
                {
                    "attack_id": "a1",
                    "question": "A 的论据是否成立",
                    "winner_side": "pro",
                    "reason": "攻击方指出了 c3 的推理漏洞。",
                }
            ],
        }
    )
    assert session._validate_verdict(good) == []

    bad = VerdictOut.model_validate(
        {
            "scores": [
                {
                    "debater_id": "socrates",
                    "reason": "",
                    "claim_refs": ["c3"],
                }
            ],
            "clash_rulings": [
                {
                    "attack_id": "a9",
                    "question": "不存在的交锋",
                    "winner_side": "draw",
                    "reason": "测试",
                }
            ],
        }
    )
    problems = session._validate_verdict(bad)
    assert any("reason" in p for p in problems)
    assert any("不属于该辩手" in p for p in problems)
    assert any("不存在" in p and "a9" in p for p in problems)
    assert any("缺少这些辩手" in p for p in problems)

    session._sanitize_verdict(bad)
    assert bad.scores[0].claim_refs == []
    assert bad.clash_rulings == []


def test_old_snapshot_without_depth_fields_still_loads_and_exports():
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        host_id="jiangwen",
    )
    snapshot = {
        "session_id": "old_session",
        "topic": "旧话题",
        "rounds": 1,
        "personas": personas,
        "host": host,
        "stage": "done",
        "done": True,
        "claims": [
            {
                "id": "c1",
                "speaker": "socrates",
                "speaker_name": "苏格拉底",
                "side": "pro",
                "text": "旧论点",
                "argument": "旧论述",
            }
        ],
        "attacks": [],
        "transcript": [
            {
                "turn_no": 1,
                "claim_id": "c1",
                "speaker": "socrates",
                "speaker_name": "苏格拉底",
                "side": "pro",
                "stage": "opening",
                "claim": "旧论点",
                "argument": "旧发言",
                "rebuttal_to": None,
                "one_liner": "",
                "confidence": 0.8,
            }
        ],
        "verdict": {
            "scores": [{"debater_id": "socrates", "total": 80}],
            "best_debater": "socrates",
            "golden_lines": [],
            "verdict": "旧裁决",
            "summary": "旧总结",
        },
    }
    session = DebateSession.from_snapshot(snapshot, [])
    assert "evidence" not in session.transcript[0]
    assert "旧发言" in session._transcript_text()
    assert "旧论点" in session._ledger_text()
    md = session.export_markdown()
    assert "旧论点" in md
    assert "旧发言" in md
    assert "**评分依据**" not in md
    assert "**焦点裁决**" not in md
