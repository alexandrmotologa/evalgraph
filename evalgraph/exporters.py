"""Safe exporters for JUnit XML, GitHub PR Markdown, and CSV diff matrices."""

from __future__ import annotations

import csv
import io
from xml.sax.saxutils import escape, quoteattr

from evalgraph.models import DiffRun


def _safe_md_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _safe_csv_cell(value: str) -> str:
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def export_junit_xml(run: DiffRun) -> str:
    """Render XML-escaped JUnit XML report suitable for GitHub Actions and CI systems."""
    metrics = run.summary_metrics
    failures = sum(
        1 for c in run.case_diffs if c.invariant_regressed or not c.cand_invariants.passed
    )
    total_time_s = round(sum(c.cand_execution.total_latency_ms for c in run.case_diffs) / 1000.0, 3)

    suite_name = f"evalgraph:{run.base_version_id}_vs_{run.cand_version_id}"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f"<testsuites name={quoteattr('evalgraph')} "
            f"tests={quoteattr(str(metrics.total_cases))} "
            f"failures={quoteattr(str(failures))} "
            f'errors="0" time={quoteattr(f"{total_time_s:.3f}")}>'
        ),
        (
            f"  <testsuite name={quoteattr(suite_name)} "
            f"tests={quoteattr(str(metrics.total_cases))} "
            f"failures={quoteattr(str(failures))} errors=\"0\" "
            f"time={quoteattr(f'{total_time_s:.3f}')} "
            f"timestamp={quoteattr(run.created_at)}>"
        ),
        "    <properties>",
        f"      <property name=\"verdict\" value={quoteattr(run.verdict)} />",
        f"      <property name=\"baseline\" value={quoteattr(run.base_version_id)} />",
        f"      <property name=\"candidate\" value={quoteattr(run.cand_version_id)} />",
        (
            "      <property name=\"avg_similarity_pct\" "
            f"value={quoteattr(f'{metrics.avg_trajectory_similarity_pct:.1f}')} />"
        ),
        (
            "      <property name=\"cost_delta_pct\" "
            f"value={quoteattr(f'{metrics.cost_delta_pct:+.2f}')} />"
        ),
        (
            "      <property name=\"p95_latency_delta_pct\" "
            f"value={quoteattr(f'{metrics.p95_latency_delta_pct:+.2f}')} />"
        ),
        "    </properties>",
    ]

    for case in run.case_diffs:
        time_s = f"{case.cand_execution.total_latency_ms / 1000.0:.3f}"
        case_name = f"{case.case_id}: {case.title}"
        class_name = f"evalgraph.{case.category}"
        lines.append(
            f"    <testcase classname={quoteattr(class_name)} "
            f"name={quoteattr(case_name)} time={quoteattr(time_s)}>"
        )
        if case.invariant_regressed or not case.cand_invariants.passed:
            msg = "; ".join(case.cand_invariants.reasons) or "Invariant regression detected"
            body = "\n".join(
                [
                    f"Verdict severity: {case.severity}",
                    f"Baseline path: {' -> '.join(case.base_execution.path)}",
                    f"Candidate path: {' -> '.join(case.cand_execution.path)}",
                    f"Similarity: {case.alignment.similarity_pct:.1f}%",
                    f"First divergence step: {case.alignment.first_divergence_index}",
                    f"Details: {msg}",
                ]
            )
            lines.append(
                f"      <failure type={quoteattr('InvariantViolation')} "
                f"message={quoteattr(msg)}>{escape(body)}</failure>"
            )
        lines.append("    </testcase>")

    lines.append("  </testsuite>")
    lines.append("</testsuites>")
    return "\n".join(lines) + "\n"


def export_pr_markdown(run: DiffRun) -> str:
    """Render a concise GitHub Pull Request comment summary."""
    m = run.summary_metrics
    base_label = _safe_md_cell(run.base_label or run.base_version_id)
    cand_label = _safe_md_cell(run.cand_label or run.cand_version_id)

    lines = [
        f"### evalgraph Release Gate: `{run.verdict}`",
        "",
        f"Comparison: `{base_label}` vs `{cand_label}` (run `{run.run_id}`)",
        "",
        "| Metric | Baseline | Candidate | Delta |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| Pass Rate | {m.base_pass_rate_pct:.1f}% | {m.cand_pass_rate_pct:.1f}% | "
            f"{m.accuracy_delta_pct:+.1f}% |"
        ),
        (
            f"| Invariant Regressions | 0 | {m.invariant_regressions} | "
            f"+{m.invariant_regressions} |"
        ),
        (
            f"| Trajectory Similarity | 100.0% | {m.avg_trajectory_similarity_pct:.1f}% | "
            f"{m.avg_trajectory_similarity_pct - 100.0:+.1f}% |"
        ),
        (
            f"| Avg Cost / Case | ${m.base_avg_cost_usd:.5f} | ${m.cand_avg_cost_usd:.5f} | "
            f"{m.cost_delta_pct:+.1f}% |"
        ),
        (
            f"| p95 Latency | {m.base_p95_latency_ms:.0f} ms | {m.cand_p95_latency_ms:.0f} ms | "
            f"{m.p95_latency_delta_pct:+.1f}% |"
        ),
        (
            f"| Avg Steps | {m.base_avg_steps:.2f} | {m.cand_avg_steps:.2f} | "
            f"{m.cand_avg_steps - m.base_avg_steps:+.2f} |"
        ),
        "",
        "**Gate Decisions**",
    ]
    for reason in run.gate_reasons:
        lines.append(f"- {_safe_md_cell(reason)}")

    flagged = [c for c in run.case_diffs if c.severity in {"CRITICAL", "WARN"}]
    if flagged:
        lines.extend(
            [
                "",
                "**Flagged Cases**",
                "",
                "| Case | Severity | Similarity | Divergence | Notes |",
                "| --- | --- | ---: | --- | --- |",
            ]
        )
        for case in flagged:
            div_step = (
                f"step {case.alignment.first_divergence_index}"
                if case.alignment.first_divergence_index is not None
                else "none"
            )
            note = "; ".join(case.cand_invariants.reasons) or (
                f"cost {case.cost_delta_pct:+.1f}%, latency {case.latency_delta_pct:+.1f}%"
            )
            lines.append(
                f"| `{_safe_md_cell(case.case_id)}` {_safe_md_cell(case.title)} | "
                f"{case.severity} | {case.alignment.similarity_pct:.1f}% | "
                f"{div_step} | {_safe_md_cell(note)} |"
            )

    return "\n".join(lines) + "\n"


def export_csv_matrix(run: DiffRun) -> str:
    """Render a formula-safe CSV matrix of all case diffs in a run."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "case_id",
            "title",
            "category",
            "severity",
            "expected_outcome",
            "base_outcome",
            "cand_outcome",
            "similarity_pct",
            "first_divergence_index",
            "matched_steps",
            "skipped_in_v2",
            "added_in_v2",
            "substituted",
            "invariant_regressed",
            "missing_required_nodes",
            "new_forbidden_hits",
            "base_cost_usd",
            "cand_cost_usd",
            "cost_delta_pct",
            "base_latency_ms",
            "cand_latency_ms",
            "latency_delta_pct",
            "base_path",
            "cand_path",
        ]
    )
    for c in run.case_diffs:
        writer.writerow(
            [
                _safe_csv_cell(c.case_id),
                _safe_csv_cell(c.title),
                _safe_csv_cell(c.category),
                c.severity,
                c.expected_outcome,
                c.base_execution.terminal_outcome,
                c.cand_execution.terminal_outcome,
                f"{c.alignment.similarity_pct:.1f}",
                (
                    ""
                    if c.alignment.first_divergence_index is None
                    else c.alignment.first_divergence_index
                ),
                c.alignment.matched_count,
                c.alignment.skipped_count,
                c.alignment.added_count,
                c.alignment.substituted_count,
                str(c.invariant_regressed).lower(),
                ";".join(c.skipped_required_nodes),
                ";".join(c.new_forbidden_hits),
                f"{c.base_execution.total_cost_usd:.6f}",
                f"{c.cand_execution.total_cost_usd:.6f}",
                f"{c.cost_delta_pct:+.2f}",
                f"{c.base_execution.total_latency_ms:.1f}",
                f"{c.cand_execution.total_latency_ms:.1f}",
                f"{c.latency_delta_pct:+.2f}",
                " -> ".join(c.base_execution.path),
                " -> ".join(c.cand_execution.path),
            ]
        )
    return buffer.getvalue()
