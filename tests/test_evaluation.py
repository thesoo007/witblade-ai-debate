"""评测指标计算、聚合与前后对比测试。"""
import asyncio

from app import config, storage
from app.characters import build_cast
from app.evaluation import (
    aggregate_metrics,
    compare_summaries,
    compute_session_metrics,
)
from app.orchestrator import DebateSession


def _mock_session(monkeypatch):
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
    # persist=False：不写入历史库
    assert storage.load_session("eval_test") is None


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

    baseline = dict(agg)
    current = dict(agg)
    current["avg_turn_seconds"] = 1.5
    current["avg_score_total"] = 85.0
    rows = compare_summaries(baseline, current)
    by_key = {r["key"]: r for r in rows}
    assert by_key["avg_turn_seconds"]["delta"] == -0.5
    assert by_key["avg_score_total"]["delta"] == 5.0
