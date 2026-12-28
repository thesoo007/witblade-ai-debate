"""语义质检的提示词与 mock 测试。"""
import asyncio

from app import config
from app.quality import build_quality_messages, check_turn_quality


def test_quality_prompt_contains_checks_and_turn():
    persona = {
        "name": "苏格拉底",
        "title": "古希腊哲学家",
        "style": "反诘型",
        "traits": "爱追问",
        "catchphrase": "等等",
    }
    turn = {
        "stance": "pro",
        "stage": "debate",
        "claim": "甜豆腐脑更好",
        "argument": "因为它保留了豆香。",
        "evidence": "甜豆腐脑保留了豆香，咸口会盖住豆香。",
        "warrant": "如果豆香是豆腐脑的主要价值，甜口就更值得选。",
        "impact": "选甜能更好地保留食材本味。",
        "attack_type": "weaken_evidence",
        "rebuttal_to": "c1",
        "one_liner": "甜才是原味",
    }
    msgs = build_quality_messages(
        persona, "豆腐脑甜咸", turn, recent_text="最近", ledger_text="c1 | 咸"
    )
    system = msgs[0]["content"]
    user = msgs[1]["content"]
    assert "off_topic" in system
    assert "out_of_character" in system
    assert "irrelevant_rebuttal" in system
    assert "甜豆腐脑更好" in user
    assert "苏格拉底" in user
    assert "甜豆腐脑保留了豆香" in user
    assert "weaken_evidence" in user


def test_quality_check_mock(monkeypatch):
    monkeypatch.setattr(config, "MOCK", True)
    persona = {"name": "庄子", "title": "战国寓言家", "style": "脑洞", "traits": "", "catchphrase": ""}
    turn = {"claim": "蝴蝶", "argument": "梦", "rebuttal_to": None, "stance": "con", "stage": "opening"}
    result = asyncio.run(check_turn_quality(persona, "话题", turn))
    assert result["passed"] is True
    assert result["issues"] == []
