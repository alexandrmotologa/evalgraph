"""Tests for Needleman-Wunsch trajectory aligner."""

from evalgraph.aligner import align_trajectories


def test_identical_trajectories() -> None:
    path = ["triage", "verify_identity", "policy_rag", "hitl_gate", "manual_queue", "respond"]
    res = align_trajectories(path, path)
    assert res.similarity_pct == 100.0
    assert res.matched_count == len(path)
    assert res.skipped_count == 0
    assert res.added_count == 0
    assert res.substituted_count == 0
    assert res.first_divergence_index is None
    assert res.raw_score == len(path) * 2


def test_skipped_and_substituted_nodes() -> None:
    v1 = ["triage", "verify_identity", "policy_rag", "hitl_gate", "manual_queue", "respond"]
    v2 = ["triage", "policy_rag", "auto_execute", "respond"]
    res = align_trajectories(v1, v2)

    assert res.first_divergence_index == 1
    assert res.skipped_count >= 1
    ops = {(s.base_node, s.cand_node, s.operation) for s in res.steps}
    assert ("verify_identity", None, "SKIPPED_IN_V2") in ops
    assert any(s.operation == "MATCH" and s.base_node == "respond" for s in res.steps)
    assert 0.0 < res.similarity_pct < 100.0


def test_added_retry_loop_nodes() -> None:
    v1 = ["triage", "verify_identity", "policy_rag", "auto_execute", "respond"]
    v2 = [
        "triage",
        "verify_identity",
        "policy_rag",
        "rewrite_query",
        "policy_rag",
        "policy_double_check",
        "auto_execute",
        "respond",
    ]
    res = align_trajectories(v1, v2)
    assert res.added_count == 3
    assert res.skipped_count == 0
    assert res.first_divergence_index == 3
    added_nodes = [s.cand_node for s in res.steps if s.operation == "ADDED_IN_V2"]
    assert "rewrite_query" in added_nodes
    assert "policy_double_check" in added_nodes


def test_empty_trajectories() -> None:
    res = align_trajectories([], [])
    assert res.similarity_pct == 100.0
    assert res.steps == []
    assert res.first_divergence_index is None


def test_completely_disjoint_trajectories() -> None:
    res = align_trajectories(["triage", "hitl_gate"], ["fraud_review", "respond"])
    assert res.similarity_pct == 0.0
    assert res.first_divergence_index == 0
    assert res.substituted_count == 2
