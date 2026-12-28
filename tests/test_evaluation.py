"""评测指标计算、聚合与前后对比测试。"""
import asyncio

from app import config, orchestrator, storage
from app.characters import build_cast
from app.evaluation import (
    aggregate_metrics,
    compare_summaries,
    compute_session_metrics,
    render_markdown_report,
)
from app.orchestrator import DebateSession


def _mock_session(monkeypatch, semantic_check=False):
    monkeypatch.setattr(config, "MOCK", True)
    personas, host = build_cast(
        debater_ids=["socrates", "zhuangzi", "luxun"],
        sides=["pro", "pro", "con"],
        host_id="jiangwen",
    )
    return DebateSession(
        session_id="eval_test",
        topic="测试话题",
        rounds=1,
        personas=personas,
        host=host,
        persist=False,
        semantic_check=semantic_check,
    )


def test_metrics_from_mock_session(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()

    session = _mock_session(monkeypatch)
    asyncio.run(session.run())
    m = compute_session_metrics(session)

    assert m["completed"] is True
    assert m["turns"] == 9
    assert m["stance_consistency"] == 1.0
    assert m["rebuttal_valid_rate"] == 1.0
    assert m["retry_count"] == 0
    assert m["error_count"] == 0
    assert 0.0 <= m["repetition"]["max_similarity"] <= 1.0
    assert m["attack_coverage"]["claims_attacked"] >= 1
    assert m["latency"]["avg_turn_seconds"] >= 0
    assert m["score"]["avg_total"] > 0
    assert m["semantic"]["checks"] == 0
    assert "answerable_attacks" in m["attack_coverage"]
    assert m["argument_structure"]["completeness"] == 1.0
    assert m["argument_structure"]["attack_type_label_rate"] == 1.0
    assert sum(m["argument_structure"]["attack_type_counts"].values()) == 3
    assert m["reasoning"]["score_reason_rate"] == 1.0
    assert m["reasoning"]["clash_rulings"] >= 1
    assert (
        m["reasoning"]["valid_clash_rulings"]
        == m["reasoning"]["clash_rulings"]
    )
    # persist=False：不写入历史库
    assert storage.load_session("eval_test") is None


def test_semantic_check_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()
    session = _mock_session(monkeypatch, semantic_check=True)
    asyncio.run(session.run())
    assert session.semantic_checks == 9
    assert session.semantic_rejections == 0
    m = compute_session_metrics(session)
    assert m["semantic"]["checks"] == 9
    assert m["semantic"]["rejections"] == 0


def test_semantic_failure_is_soft(tmp_path, monkeypatch):
    """语义质检连续不通过时，重试一次后应接受，而不是让整场失败。"""
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()

    async def always_fail(*args, **kwargs):
        return {"passed": False, "issues": ["repetition"], "reason": "测试用拒绝"}

    monkeypatch.setattr(orchestrator, "check_turn_quality", always_fail)
    session = _mock_session(monkeypatch, semantic_check=True)
    asyncio.run(session.run())
    assert session.stage == "done"
    assert len(session.transcript) == 9
    assert session.semantic_rejections > 0
    assert session.semantic_issues.get("repetition", 0) > 0
    assert session.verdict is not None


def test_aggregate_and_compare():
    row = {
        "completed": True,
        "turns": 9,
        "retry_count": 1,
        "retry_rate": 0.111,
        "error_count": 0,
        "stance_consistency": 1.0,
        "rebuttal_valid_rate": 1.0,
        "debate_rebuttal_rate": 1.0,
        "attack_coverage": {"claim_attack_coverage": 0.5, "attack_answered_rate": 0.4},
        "argument_structure": {
            "completeness": 1.0,
            "attack_type_label_rate": 1.0,
            "attack_type_counts": {"weaken_evidence": 2},
        },
        "reasoning": {
            "score_reason_rate": 1.0,
            "clash_rulings": 2,
            "clash_ruling_valid_rate": 1.0,
        },
        "repetition": {"max_similarity": 0.6, "near_duplicate_rate": 0.1},
        "latency": {"avg_turn_seconds": 2.0, "avg_first_token_seconds": 0.5, "total_seconds": 20.0},
        "score": {"avg_total": 80.0, "spread": 15.0},
        "content": {"avg_argument_chars": 100.0, "avg_claim_chars": 20.0},
    }
    agg = aggregate_metrics([row, row])
    assert agg["sessions"] == 2
    assert agg["completed_sessions"] == 2
    assert agg["completion_rate"] == 1.0
    assert agg["total_turns"] == 18
    assert agg["total_retries"] == 2
    assert agg["avg_claim_attack_coverage"] == 0.5
    assert agg["avg_argument_completeness"] == 1.0
    assert agg["attack_type_counts"] == {"weaken_evidence": 4}
    assert agg["avg_score_reason_rate"] == 1.0
    assert agg["avg_clash_rulings"] == 2.0
    assert agg["avg_clash_ruling_valid_rate"] == 1.0

    baseline = dict(agg)
    current = dict(agg)
    current["avg_turn_seconds"] = 1.5
    current["avg_score_total"] = 85.0
    rows = compare_summaries(baseline, current)
    by_key = {r["key"]: r for r in rows}
    assert by_key["avg_turn_seconds"]["delta"] == -0.5
    assert by_key["avg_score_total"]["delta"] == 5.0
    assert by_key["avg_argument_completeness"]["delta"] == 0.0
    assert by_key["avg_score_reason_rate"]["delta"] == 0.0


def test_report_contains_depth_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(storage, "_initialized", set())
    storage.init_db()
    session = _mock_session(monkeypatch)
    asyncio.run(session.run())
    m = compute_session_metrics(session)
    summary = aggregate_metrics([m])
    meta = {
        "generated_at": "2026-12-28 23:30:00",
        "model": "mock",
        "mock": True,
        "runs": 1,
        "rounds": 1,
        "cast": "2v1",
        "host": "jiangwen",
        "quality_checks": True,
        "semantic_check": False,
    }
    md = render_markdown_report([m], summary, meta)
    for text in (
        "深度论证指标",
        "论证要素完整率",
        "攻击类型标注率",
        "评分依据覆盖率",
        "焦点裁决有效率",
        "攻击类型分布",
        "evidence / warrant / impact",
    ):
        assert text in md
    assert "--runs 1 --rounds 1 --cast 2v1" in md
