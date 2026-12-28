"""角色库与阵容解析测试。"""
import pytest

from app.characters import (
    DEFAULT_DEBATER_IDS,
    DEFAULT_HOST_ID,
    auto_assign_sides,
    build_cast,
    list_characters,
)


def test_builtin_characters():
    chars = list_characters()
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
