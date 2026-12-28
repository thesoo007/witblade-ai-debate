"""开放角色：人设生成提示词与离线 mock 测试。"""
import asyncio

from app import config
from app.character_gen import build_generation_messages, generate_character_draft


def test_generation_prompt_isolates_user_data():
    msgs = build_generation_messages("李白", "突出浪漫")
    assert "<character_name>李白</character_name>" in msgs[1]["content"]
    assert "<user_notes>突出浪漫</user_notes>" in msgs[1]["content"]
    assert "已故历史人物" in msgs[0]["content"]


def test_generation_prompt_with_reference():
    msgs = build_generation_messages("李白", "", "李白，唐代诗人，号青莲居士。")
    assert "<reference_text>李白，唐代诗人，号青莲居士。</reference_text>" in msgs[1]["content"]
    assert "参考资料" in msgs[0]["content"]


def test_mock_generation(monkeypatch):
    monkeypatch.setattr(config, "MOCK", True)
    draft = asyncio.run(generate_character_draft("李白", "浪漫"))
    assert draft["supported"] is True
    assert draft["character"]["name"] == "李白"
    assert draft["character"]["avatar"]["hair"] in {"curly", "bun", "short", "wild"}
