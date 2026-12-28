"""角色库、自定义角色与阵容解析测试。"""
import pytest

from app import storage
from app.characters import (
    DEFAULT_DEBATER_IDS,
    DEFAULT_HOST_ID,
    auto_assign_sides,
    build_cast,
    delete_custom_character,
    get_character,
    list_builtin_characters,
    list_characters,
    sanitize_custom_character,
)


def _use_tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()


def test_builtin_characters():
    chars = list_builtin_characters()
    ids = {c["id"] for c in chars}
    assert {"socrates", "zhuangzi", "luxun", "einstein", "jiangwen"} <= ids
    for c in chars:
        assert c["name"]
        assert "avatar" in c
        assert "traits" in c
    assert DEFAULT_HOST_ID == "jiangwen"
    assert len(DEFAULT_DEBATER_IDS) == 4


def test_default_cast_is_balanced_2v2():
    personas, host = build_cast()
    assert len(personas) == 4
    assert [p["side"] for p in personas] == ["pro", "pro", "con", "con"]
    assert host["id"] == DEFAULT_HOST_ID


def test_1v1_and_2v1():
    p2, _ = build_cast(debater_ids=["socrates", "zhuangzi"])
    assert [p["side"] for p in p2] == ["pro", "con"]

    p3, _ = build_cast(debater_ids=["socrates", "zhuangzi", "luxun"])
    assert [p["side"] for p in p3] == ["pro", "pro", "con"]


def test_custom_sides_and_host():
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        sides=["con", "pro", "pro"],
        host_id="einstein",
    )
    assert [p["side"] for p in personas] == ["con", "pro", "pro"]
    assert host["id"] == "einstein"


def test_duplicate_ids_are_removed():
    personas, _ = build_cast(debater_ids=["socrates", "socrates", "zhuangzi", "luxun"])
    assert [p["id"] for p in personas] == ["socrates", "zhuangzi", "luxun"]


def test_invalid_cases():
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates"])
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "zhuangzi", "luxun", "einstein", "jiangwen"])
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "zhuangzi"], sides=["pro", "pro"])
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "zhuangzi"], sides=["pro"])
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "zhuangzi"], host_id="socrates")
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "nobody"])
    with pytest.raises(ValueError):
        build_cast(debater_ids=["socrates", "zhuangzi"], host_id="nobody")


def test_auto_assign_sides():
    assert auto_assign_sides(2) == ["pro", "con"]
    assert auto_assign_sides(3) == ["pro", "pro", "con"]
    assert auto_assign_sides(4) == ["pro", "pro", "con", "con"]


def test_custom_character_roundtrip(tmp_path, monkeypatch):
    _use_tmp_db(tmp_path, monkeypatch)
    payload = {
        "name": "李白",
        "nickname": "诗仙",
        "title": "唐代浪漫主义诗人",
        "era": "唐代（701—762）",
        "traits": "浪漫、爱酒、想象力惊人。",
        "catchphrase": "天生我材必有用！",
        "source_note": "维基百科 + 用户整理",
        "color": "#ff8a3d",
    }
    with pytest.raises(ValueError):
        sanitize_custom_character(payload, confirmed=False)

    char = sanitize_custom_character(payload, confirmed=True)
    assert char["id"].startswith("custom_")
    assert char["source"] == "custom"
    assert char["ai_improv"] is True
    assert char["source_note"] == "维基百科 + 用户整理"
    assert char["avatar"]["hair"] in {"curly", "bun", "short", "wild"}

    storage.save_character(char)
    assert get_character(char["id"])["name"] == "李白"
    assert char["id"] in [c["id"] for c in list_characters()]

    personas, host = build_cast(
        debater_ids=[char["id"], "socrates"],
        sides=["pro", "con"],
        host_id="jiangwen",
    )
    assert personas[0]["name"] == "李白"
    assert host["id"] == "jiangwen"

    assert delete_custom_character(char["id"]) is True
    with pytest.raises(ValueError):
        get_character(char["id"])


def test_builtin_cannot_be_deleted(tmp_path, monkeypatch):
    _use_tmp_db(tmp_path, monkeypatch)
    assert delete_custom_character("socrates") is False
