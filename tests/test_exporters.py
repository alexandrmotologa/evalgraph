"""Tests for JUnit XML, GitHub PR Markdown, and CSV exporters."""

import xml.etree.ElementTree as ET

from evalgraph.exporters import export_csv_matrix, export_junit_xml, export_pr_markdown
from evalgraph.gate import evaluate_suite
from evalgraph.models import DiffRun
from evalgraph.seed import get_seed_cases, get_seed_versions


def _build_risky_run(custom_title: str | None = None) -> DiffRun:
    versions = {v.version_id: v for v in get_seed_versions("demo")}
    cases = get_seed_cases("demo")
    if custom_title:
        cases[6] = cases[6].model_copy(update={"title": custom_title})
    verdict, summary, reasons, diffs = evaluate_suite(
        versions["v1-baseline-guarded"], versions["v2-risky-auto-approve"], cases
    )
    return DiffRun(
        run_id="run-test-export",
        workspace_id="demo",
        base_version_id="v1-baseline-guarded",
        cand_version_id="v2-risky-auto-approve",
        base_label="v1.0 Baseline Guarded",
        cand_label="v2.0 Lowered Risk Gate",
        verdict=verdict,
        summary_metrics=summary,
        gate_reasons=reasons,
        case_diffs=diffs,
        created_at="2026-12-30T12:00:00+00:00",
    )


def test_junit_xml_escapes_special_characters() -> None:
    run = _build_risky_run('Refund <script> & "quotes" | \'single\' ]]>')
    xml_out = export_junit_xml(run)

    # Must parse cleanly as valid XML with zero injection
    root = ET.fromstring(xml_out)
    assert root.tag == "testsuites"
    assert int(root.attrib["failures"]) > 0
    assert "<script>" not in xml_out
    assert "&lt;script&gt;" in xml_out


def test_pr_markdown_neutralizes_pipes() -> None:
    run = _build_risky_run("Case | with\nnewline")
    md = export_pr_markdown(run)
    assert "### evalgraph Release Gate: `BLOCK`" in md
    assert "Case \\| with newline" in md


def test_csv_matrix_neutralizes_formula_injection() -> None:
    run = _build_risky_run("=CMD|' /C calc'!A0")
    csv_text = export_csv_matrix(run)
    assert "'=CMD" in csv_text
    assert "case_id,title,category" in csv_text
