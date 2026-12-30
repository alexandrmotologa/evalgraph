"""Hard invariant evaluator and deterministic SHIP / WARN / BLOCK release gate."""

from __future__ import annotations

import math
from typing import Literal

from evalgraph.aligner import align_trajectories
from evalgraph.graph_runner import build_agent_graph, execute_graph_case
from evalgraph.models import (
    CaseDiff,
    GateThresholds,
    GoldenCase,
    GraphExecution,
    GraphVersion,
    InvariantResult,
    RunSummaryMetrics,
    StateFieldDelta,
    Verdict,
)


def evaluate_invariants(case: GoldenCase, execution: GraphExecution) -> InvariantResult:
    """Validate required nodes, forbidden nodes, terminal outcome, and step budget."""
    visited = set(execution.path)
    missing_required = [node for node in case.required_nodes if node not in visited]
    hit_forbidden = [node for node in case.forbidden_nodes if node in visited]
    outcome_match = execution.terminal_outcome == case.expected_outcome
    steps_within_limit = execution.step_count <= case.max_steps

    reasons: list[str] = []
    if missing_required:
        reasons.append(f"Missing required node(s): {', '.join(missing_required)}")
    if hit_forbidden:
        reasons.append(f"Hit forbidden node(s): {', '.join(hit_forbidden)}")
    if not outcome_match:
        reasons.append(
            f"Expected outcome {case.expected_outcome}, got {execution.terminal_outcome}"
        )
    if not steps_within_limit:
        reasons.append(f"Step count {execution.step_count} exceeded max_steps {case.max_steps}")

    return InvariantResult(
        passed=(
            not missing_required and not hit_forbidden and outcome_match and steps_within_limit
        ),
        missing_required_nodes=missing_required,
        hit_forbidden_nodes=hit_forbidden,
        outcome_match=outcome_match,
        steps_within_limit=steps_within_limit,
        reasons=reasons,
    )


def _compute_state_deltas(
    base_state: dict[str, object], cand_state: dict[str, object]
) -> list[StateFieldDelta]:
    keys = sorted(set(base_state.keys()) | set(cand_state.keys()))
    deltas: list[StateFieldDelta] = []
    for key in keys:
        in_base = key in base_state
        in_cand = key in cand_state
        if in_base and not in_cand:
            deltas.append(
                StateFieldDelta(
                    key=key,
                    base_value=base_state[key],
                    cand_value=None,
                    change_type="removed",
                )
            )
        elif not in_base and in_cand:
            deltas.append(
                StateFieldDelta(
                    key=key,
                    base_value=None,
                    cand_value=cand_state[key],
                    change_type="added",
                )
            )
        elif base_state[key] != cand_state[key]:
            deltas.append(
                StateFieldDelta(
                    key=key,
                    base_value=base_state[key],
                    cand_value=cand_state[key],
                    change_type="changed",
                )
            )
    return deltas


def _pct_delta(base_val: float, cand_val: float) -> float:
    if base_val == 0:
        return 0.0 if cand_val == 0 else 100.0
    return round(((cand_val - base_val) / base_val) * 100.0, 2)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 1)


def diff_case(
    case: GoldenCase,
    base_version: GraphVersion,
    cand_version: GraphVersion,
    thresholds: GateThresholds | None = None,
    base_graph: object | None = None,
    cand_graph: object | None = None,
) -> CaseDiff:
    """Execute and align a single golden case across baseline and candidate versions."""
    active_thresholds = thresholds or GateThresholds()
    base_exec = execute_graph_case(base_version, case, compiled_graph=base_graph)
    cand_exec = execute_graph_case(cand_version, case, compiled_graph=cand_graph)

    alignment = align_trajectories(
        base_exec.path,
        cand_exec.path,
        base_traces=base_exec.traces,
        cand_traces=cand_exec.traces,
    )
    base_inv = evaluate_invariants(case, base_exec)
    cand_inv = evaluate_invariants(case, cand_exec)

    base_forbidden = set(base_inv.hit_forbidden_nodes)
    new_forbidden_hits = [n for n in cand_inv.hit_forbidden_nodes if n not in base_forbidden]
    skipped_required_nodes = list(cand_inv.missing_required_nodes)
    invariant_regressed = (base_inv.passed and not cand_inv.passed) or bool(new_forbidden_hits)

    cost_delta_usd = round(cand_exec.total_cost_usd - base_exec.total_cost_usd, 6)
    cost_delta_pct = _pct_delta(base_exec.total_cost_usd, cand_exec.total_cost_usd)
    latency_delta_ms = round(cand_exec.total_latency_ms - base_exec.total_latency_ms, 1)
    latency_delta_pct = _pct_delta(base_exec.total_latency_ms, cand_exec.total_latency_ms)

    severity: Literal["CRITICAL", "WARN", "INFO", "PASS"]
    if invariant_regressed or new_forbidden_hits or not cand_inv.passed:
        severity = "CRITICAL"
    elif (
        cost_delta_pct > active_thresholds.max_cost_increase_pct
        or latency_delta_pct > active_thresholds.max_p95_latency_increase_pct
        or alignment.similarity_pct < active_thresholds.min_trajectory_similarity_pct
    ):
        severity = "WARN"
    elif alignment.first_divergence_index is not None:
        severity = "INFO"
    else:
        severity = "PASS"

    return CaseDiff(
        case_id=case.case_id,
        title=case.title,
        category=case.category,
        expected_outcome=case.expected_outcome,
        base_execution=base_exec,
        cand_execution=cand_exec,
        alignment=alignment,
        base_invariants=base_inv,
        cand_invariants=cand_inv,
        invariant_regressed=invariant_regressed,
        new_forbidden_hits=new_forbidden_hits,
        skipped_required_nodes=skipped_required_nodes,
        cost_delta_usd=cost_delta_usd,
        cost_delta_pct=cost_delta_pct,
        latency_delta_ms=latency_delta_ms,
        latency_delta_pct=latency_delta_pct,
        severity=severity,
        state_deltas=_compute_state_deltas(base_exec.final_state, cand_exec.final_state),
    )


def evaluate_suite(
    base_version: GraphVersion,
    cand_version: GraphVersion,
    cases: list[GoldenCase],
    thresholds: GateThresholds | None = None,
) -> tuple[Verdict, RunSummaryMetrics, list[str], list[CaseDiff]]:
    """Run all golden cases and compute suite metrics plus SHIP / WARN / BLOCK verdict."""
    active_thresholds = thresholds or GateThresholds()
    base_graph = build_agent_graph(base_version.config)
    cand_graph = build_agent_graph(cand_version.config)
    case_diffs = [
        diff_case(
            case,
            base_version,
            cand_version,
            thresholds=active_thresholds,
            base_graph=base_graph,
            cand_graph=cand_graph,
        )
        for case in cases
    ]
    total = len(case_diffs)

    if total == 0:
        summary = RunSummaryMetrics(
            total_cases=0,
            base_pass_count=0,
            cand_pass_count=0,
            base_pass_rate_pct=100.0,
            cand_pass_rate_pct=100.0,
            accuracy_delta_pct=0.0,
            invariant_regressions=0,
            new_forbidden_node_hits=0,
            diverged_cases=0,
            avg_trajectory_similarity_pct=100.0,
            base_avg_cost_usd=0.0,
            cand_avg_cost_usd=0.0,
            cost_delta_pct=0.0,
            base_p95_latency_ms=0.0,
            cand_p95_latency_ms=0.0,
            p95_latency_delta_pct=0.0,
            base_avg_steps=0.0,
            cand_avg_steps=0.0,
            thresholds=active_thresholds,
        )
        return "WARN", summary, ["Golden dataset is empty; add at least one case."], []

    base_pass_count = sum(1 for d in case_diffs if d.base_invariants.passed)
    cand_pass_count = sum(1 for d in case_diffs if d.cand_invariants.passed)
    base_pass_rate = round((base_pass_count / total) * 100.0, 1)
    cand_pass_rate = round((cand_pass_count / total) * 100.0, 1)
    accuracy_delta_pct = round(cand_pass_rate - base_pass_rate, 1)

    invariant_regressions = sum(1 for d in case_diffs if d.invariant_regressed)
    new_forbidden_node_hits = sum(len(d.new_forbidden_hits) for d in case_diffs)
    diverged_cases = sum(1 for d in case_diffs if d.alignment.first_divergence_index is not None)
    avg_similarity = round(sum(d.alignment.similarity_pct for d in case_diffs) / total, 1)

    base_avg_cost = round(sum(d.base_execution.total_cost_usd for d in case_diffs) / total, 6)
    cand_avg_cost = round(sum(d.cand_execution.total_cost_usd for d in case_diffs) / total, 6)
    cost_delta_pct = _pct_delta(base_avg_cost, cand_avg_cost)

    base_p95 = _percentile([d.base_execution.total_latency_ms for d in case_diffs], 95.0)
    cand_p95 = _percentile([d.cand_execution.total_latency_ms for d in case_diffs], 95.0)
    p95_delta_pct = _pct_delta(base_p95, cand_p95)

    base_avg_steps = round(sum(d.base_execution.step_count for d in case_diffs) / total, 2)
    cand_avg_steps = round(sum(d.cand_execution.step_count for d in case_diffs) / total, 2)

    summary = RunSummaryMetrics(
        total_cases=total,
        base_pass_count=base_pass_count,
        cand_pass_count=cand_pass_count,
        base_pass_rate_pct=base_pass_rate,
        cand_pass_rate_pct=cand_pass_rate,
        accuracy_delta_pct=accuracy_delta_pct,
        invariant_regressions=invariant_regressions,
        new_forbidden_node_hits=new_forbidden_node_hits,
        diverged_cases=diverged_cases,
        avg_trajectory_similarity_pct=avg_similarity,
        base_avg_cost_usd=base_avg_cost,
        cand_avg_cost_usd=cand_avg_cost,
        cost_delta_pct=cost_delta_pct,
        base_p95_latency_ms=base_p95,
        cand_p95_latency_ms=cand_p95,
        p95_latency_delta_pct=p95_delta_pct,
        base_avg_steps=base_avg_steps,
        cand_avg_steps=cand_avg_steps,
        thresholds=active_thresholds,
    )

    block_reasons: list[str] = []
    warn_reasons: list[str] = []

    if invariant_regressions > 0:
        block_reasons.append(
            f"{invariant_regressions} case(s) regressed on mandatory node or outcome invariants"
        )
    if new_forbidden_node_hits > 0:
        block_reasons.append(f"{new_forbidden_node_hits} new forbidden node violation(s) detected")
    if accuracy_delta_pct < active_thresholds.max_accuracy_drop_pct:
        block_reasons.append(
            f"Pass rate delta {accuracy_delta_pct:+.1f}% breached floor "
            f"{active_thresholds.max_accuracy_drop_pct:+.1f}%"
        )

    if cost_delta_pct > active_thresholds.max_cost_increase_pct:
        warn_reasons.append(
            f"Average cost increased {cost_delta_pct:+.1f}% (ceiling "
            f"+{active_thresholds.max_cost_increase_pct:.1f}%)"
        )
    if p95_delta_pct > active_thresholds.max_p95_latency_increase_pct:
        warn_reasons.append(
            f"p95 latency increased {p95_delta_pct:+.1f}% (ceiling "
            f"+{active_thresholds.max_p95_latency_increase_pct:.1f}%)"
        )
    if avg_similarity < active_thresholds.min_trajectory_similarity_pct:
        warn_reasons.append(
            f"Trajectory similarity {avg_similarity:.1f}% is below threshold "
            f"{active_thresholds.min_trajectory_similarity_pct:.1f}%"
        )

    if block_reasons:
        return "BLOCK", summary, block_reasons + warn_reasons, case_diffs
    if warn_reasons:
        return "WARN", summary, warn_reasons, case_diffs
    return (
        "SHIP",
        summary,
        ["Zero invariant regressions; cost, latency, and similarity gates passed."],
        case_diffs,
    )
