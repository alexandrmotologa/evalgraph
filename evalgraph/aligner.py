"""Needleman-Wunsch dynamic-programming trajectory aligner."""

from __future__ import annotations

from evalgraph.config import NW_GAP_PENALTY, NW_MATCH_SCORE, NW_MISMATCH_SCORE
from evalgraph.models import AlignedStep, AlignmentOp, NodeTrace, TrajectoryAlignment


def align_trajectories(
    base_path: list[str],
    cand_path: list[str],
    base_traces: list[NodeTrace] | None = None,
    cand_traces: list[NodeTrace] | None = None,
    match_score: int = NW_MATCH_SCORE,
    mismatch_score: int = NW_MISMATCH_SCORE,
    gap_penalty: int = NW_GAP_PENALTY,
) -> TrajectoryAlignment:
    """Align baseline (v1) and candidate (v2) node sequences using Needleman-Wunsch."""
    m = len(base_path)
    n = len(cand_path)

    if m == 0 and n == 0:
        return TrajectoryAlignment(
            steps=[],
            raw_score=0,
            similarity_pct=100.0,
            matched_count=0,
            skipped_count=0,
            added_count=0,
            substituted_count=0,
            first_divergence_index=None,
        )

    dp: list[list[int]] = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        dp[i][0] = i * gap_penalty
    for j in range(1, n + 1):
        dp[0][j] = j * gap_penalty

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            diag = dp[i - 1][j - 1] + (
                match_score if base_path[i - 1] == cand_path[j - 1] else mismatch_score
            )
            up = dp[i - 1][j] + gap_penalty
            left = dp[i][j - 1] + gap_penalty
            dp[i][j] = max(diag, up, left)

    # Deterministic traceback: prefer gaps on exact ties so identical prefixes stay matched
    # first and repeated retry loops appear as trailing ADDED_IN_V2 / SKIPPED_IN_V2 steps.
    reversed_steps: list[tuple[str | None, str | None, AlignmentOp, int | None, int | None]] = []
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and dp[i][j] == dp[i - 1][j] + gap_penalty:
            reversed_steps.append((base_path[i - 1], None, "SKIPPED_IN_V2", i - 1, None))
            i -= 1
            continue
        if j > 0 and dp[i][j] == dp[i][j - 1] + gap_penalty:
            reversed_steps.append((None, cand_path[j - 1], "ADDED_IN_V2", None, j - 1))
            j -= 1
            continue
        is_match = base_path[i - 1] == cand_path[j - 1]
        op: AlignmentOp = "MATCH" if is_match else "SUBSTITUTED"
        reversed_steps.append((base_path[i - 1], cand_path[j - 1], op, i - 1, j - 1))
        i -= 1
        j -= 1

    reversed_steps.reverse()

    steps: list[AlignedStep] = []
    matched_count = 0
    skipped_count = 0
    added_count = 0
    substituted_count = 0
    first_divergence_index: int | None = None

    for idx, (b_node, c_node, op, b_idx, c_idx) in enumerate(reversed_steps):
        if op == "MATCH":
            matched_count += 1
        else:
            if first_divergence_index is None:
                first_divergence_index = idx
            if op == "SKIPPED_IN_V2":
                skipped_count += 1
            elif op == "ADDED_IN_V2":
                added_count += 1
            else:
                substituted_count += 1

        b_trace = (
            base_traces[b_idx]
            if base_traces is not None and b_idx is not None and b_idx < len(base_traces)
            else None
        )
        c_trace = (
            cand_traces[c_idx]
            if cand_traces is not None and c_idx is not None and c_idx < len(cand_traces)
            else None
        )
        steps.append(
            AlignedStep(
                index=idx,
                base_node=b_node,
                cand_node=c_node,
                operation=op,
                base_trace=b_trace,
                cand_trace=c_trace,
            )
        )

    similarity_pct = round(100.0 * matched_count / len(steps), 1)
    return TrajectoryAlignment(
        steps=steps,
        raw_score=dp[m][n],
        similarity_pct=similarity_pct,
        matched_count=matched_count,
        skipped_count=skipped_count,
        added_count=added_count,
        substituted_count=substituted_count,
        first_divergence_index=first_divergence_index,
    )
