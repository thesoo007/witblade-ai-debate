"""论证结构数据模型与提示词测试。"""
import pytest
from pydantic import ValidationError

from app.models import ATTACK_TYPE_CN, TurnOut, VerdictOut
from app.prompts import build_judge_messages, build_turn_messages


def _persona():
    return {
        "id": "p1",
        "name": "苏格拉底",
        "side": "pro",
        "style": "反诘型",
        "traits": "爱追问",
        "title": "古希腊哲学家",
        "catchphrase": "等等",
    }


def test_turn_out_defaults_for_old_payloads():
    turn = TurnOut(stage="opening", stance="pro", claim="A", argument="B")
    assert turn.evidence == ""
    assert turn.warrant == ""
    assert turn.impact == ""
    assert turn.attack_type is None


def test_turn_out_accepts_argument_structure():
    turn = TurnOut(
        stage="debate",
        stance="pro",
        claim="A",
        argument="B",
        evidence="一个具体的例子",
        warrant="这个例子能支持 A",
        impact="不接受 A 会有损失",
        attack_type="flawed_reasoning",
    )
    assert turn.evidence == "一个具体的例子"
    assert turn.attack_type == "flawed_reasoning"


def test_turn_out_normalizes_chinese_attack_type():
    turn = TurnOut(
        stage="debate",
        stance="pro",
        claim="A",
        argument="B",
        attack_type="指出推理漏洞",
    )
    assert turn.attack_type == "flawed_reasoning"


def test_turn_out_rejects_unknown_attack_type():
    with pytest.raises(ValidationError):
        TurnOut(
            stage="debate",
            stance="pro",
            claim="A",
            argument="B",
            attack_type="made_up_attack",
        )


def test_verdict_normalizes_refs_and_winner():
    verdict = VerdictOut.model_validate(
        {
            "scores": [
                {
                    "debater_id": "p1",
                    "reason": "论据与推理能对应 c1。",
                    "claim_refs": "c1，c2、c1",
                }
            ],
            "clash_rulings": [
                {
                    "attack_id": " a1 ",
                    "question": "A 是否成立",
                    "winner_side": "正方",
                    "reason": "论据更充分。",
                }
            ],
        }
    )
    assert verdict.scores[0].claim_refs == ["c1", "c2"]
    assert verdict.clash_rulings[0].attack_id == "a1"
    assert verdict.clash_rulings[0].winner_side == "pro"


def test_turn_prompts_require_structure_and_stage_rules():
    persona = _persona()
    base = dict(
        persona=persona,
        topic="测试话题",
        ledger_text="c1 | ...",
        recent_text="",
        votes={"pro": 0, "con": 0, "laugh": 0},
        heckles=[],
    )
    debate = build_turn_messages(stage="debate", **base)
    system, user = debate[0]["content"], debate[1]["content"]
    for word in ("evidence", "warrant", "impact", "attack_type"):
        assert word in system
        assert word in user
    assert "论据 → 推理 → 影响" in system
    assert "flawed_reasoning" in user
    assert '"attack_type": "flawed_reasoning"' in user
    assert '"evidence": "具体论据"' in user

    opening = build_turn_messages(stage="opening", **base)
    assert '"attack_type": null' in opening[1]["content"]
    assert "开篇立论：rebuttal_to 与 attack_type 都填 null" in opening[1]["content"]

    closing = build_turn_messages(stage="closing", **base)
    assert '"attack_type": null' in closing[1]["content"]
    assert "attack_type 填 null" in closing[1]["content"]
    assert ATTACK_TYPE_CN["flawed_reasoning"] in user


def test_judge_prompt_requires_grounded_rulings_and_reasons():
    persona = _persona()
    messages = build_judge_messages(
        topic="测试话题",
        personas=[persona],
        transcript_text="[开篇立论] 苏格拉底（正方）",
        ledger_text="c1 | 苏格拉底 | 正方 | A",
        votes={"pro": 0, "con": 0, "laugh": 0},
        heckles=[],
        host_name="毒舌主持人",
        clashes_text="a1 | 苏格拉底 → 庄子 | ...",
        prev_error="缺少 clash_rulings",
    )
    system, user = messages[0]["content"], messages[1]["content"]
    assert "clash_rulings" in system
    assert "claim_refs" in system
    assert "attack_id" in system
    assert "winner_side" in system
    assert "评分依据" in system
    assert "a1 | 苏格拉底" in user
    assert "缺少 clash_rulings" in user
