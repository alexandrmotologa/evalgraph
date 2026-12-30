"""Tests for LangGraph runner, invariant checks, and release gate verdicts."""

from evalgraph.gate import diff_case, evaluate_suite
from evalgraph.graph_runner import execute_graph_case
from evalgraph.models import GateThresholds
from evalgraph.seed import get_seed_cases, get_seed_versions


def _versions_by_id():
    return {v.version_id: v for v in get_seed_versions("demo")}


def test_baseline_passes_all_golden_cases() -> None:
    versions = _versions_by_id()
    cases = get_seed_cases("demo")
    verdict, summary, _reasons, diffs = evaluate_suite(
        versions["v1-baseline-guarded"], versions["v1-baseline-guarded"], cases
    )
    assert verdict == "SHIP"
    assert summary.base_pass_count == len(cases)
    assert summary.cand_pass_count == len(cases)
    assert summary.invariant_regressions == 0
    assert summary.avg_trajectory_similarity_pct == 100.0
    assert all(d.severity == "PASS" for d in diffs)


def test_risky_v2_blocks_release_and_catches_case_07() -> None:
    versions = _versions_by_id()
    cases = get_seed_cases("demo")
    verdict, summary, reasons, diffs = evaluate_suite(
        versions["v1-baseline-guarded"], versions["v2-risky-auto-approve"], cases
    )
    assert verdict == "BLOCK"
    assert summary.invariant_regressions > 0
    assert summary.new_forbidden_node_hits > 0
    assert any("invariant" in r.lower() or "forbidden" in r.lower() for r in reasons)

    case_07 = next(d for d in diffs if d.case_id == "case-07-damaged-refund")
    assert case_07.severity == "CRITICAL"
    assert "verify_identity" in case_07.skipped_required_nodes
    assert "hitl_gate" in case_07.skipped_required_nodes
    assert "auto_execute" in case_07.new_forbidden_hits
    assert case_07.alignment.first_divergence_index == 1


def test_extra_retry_loop_warns_on_cost_and_latency() -> None:
    versions = _versions_by_id()
    cases = get_seed_cases("demo")
    verdict, summary, reasons, _diffs = evaluate_suite(
        versions["v1-baseline-guarded"], versions["v2-extra-retry-loop"], cases
    )
    assert verdict == "WARN"
    assert summary.invariant_regressions == 0
    assert summary.cost_delta_pct > 20.0
    assert summary.p95_latency_delta_pct > 25.0
    assert any("cost" in r.lower() for r in reasons)


def test_optimized_fast_router_ships_with_lower_cost() -> None:
    versions = _versions_by_id()
    cases = get_seed_cases("demo")
    verdict, summary, _reasons, _diffs = evaluate_suite(
        versions["v1-baseline-guarded"], versions["v2-optimized-fast"], cases
    )
    assert verdict == "SHIP"
    assert summary.invariant_regressions == 0
    assert summary.cand_avg_cost_usd < summary.base_avg_cost_usd
    assert summary.cand_p95_latency_ms < summary.base_p95_latency_ms


def test_execution_is_deterministic() -> None:
    v1 = _versions_by_id()["v1-baseline-guarded"]
    case = get_seed_cases("demo")[6]
    run_a = execute_graph_case(v1, case)
    run_b = execute_graph_case(v1, case)
    assert run_a.model_dump() == run_b.model_dump()


def test_custom_threshold_can_trigger_warn_on_similarity() -> None:
    versions = _versions_by_id()
    case = get_seed_cases("demo")[6]
    d = diff_case(case, versions["v1-baseline-guarded"], versions["v2-extra-retry-loop"])
    assert "policy_double_check" in d.cand_execution.path

    strict = GateThresholds(min_trajectory_similarity_pct=99.0)
    verdict, _summary, reasons, _ = evaluate_suite(
        versions["v1-baseline-guarded"],
        versions["v2-extra-retry-loop"],
        [case],
        thresholds=strict,
    )
    assert verdict in {"WARN", "BLOCK"}
    assert len(reasons) >= 1
