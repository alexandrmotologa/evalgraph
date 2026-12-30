"""Regression tests for audit fixes (P1 and P2)."""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import patch

import pytest
from starlette.requests import Request

from evalgraph import gate
from evalgraph.config import get_env_settings
from evalgraph.models import GateThresholds
from evalgraph.seed import get_seed_cases, get_seed_versions
from evalgraph.server import _client_bucket
from evalgraph.storage import ConflictError, SQLiteStorage


def _make_request(client_host: str, xff: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", xff.encode("latin-1"))] if xff is not None else []
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/runs",
        "headers": headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_empty_numeric_env_vars_do_not_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVALGRAPH_RATE_LIMIT_MAX", "")
    monkeypatch.setenv("EVALGRAPH_RATE_LIMIT_WINDOW_SECONDS", "   ")
    settings = get_env_settings()
    assert settings["rate_limit_max"] == 120
    assert settings["rate_limit_window_seconds"] == 60


def test_client_bucket_ignores_spoofed_xff_unless_trust_proxy() -> None:
    req = _make_request("198.51.100.10", xff="203.0.113.1, 10.0.0.2")
    assert _client_bucket(req, trust_proxy=False) == "evalgraph:ip:198.51.100.10"
    assert _client_bucket(req, trust_proxy=True) == "evalgraph:ip:10.0.0.2"


def test_custom_thresholds_drive_case_severity() -> None:
    versions = {v.version_id: v for v in get_seed_versions("demo")}
    case = get_seed_cases("demo")[6]
    # v2-extra-retry-loop passes invariants on case 07 (step_count=10? verify below)
    strict = GateThresholds(
        max_cost_increase_pct=5.0,
        max_p95_latency_increase_pct=5.0,
        min_trajectory_similarity_pct=99.0,
    )
    d = gate.diff_case(
        case,
        versions["v1-baseline-guarded"],
        versions["v2-extra-retry-loop"],
        thresholds=strict,
    )
    assert d.severity == "WARN"


def test_sqlite_rate_limit_prunes_expired_rows(tmp_path: Path) -> None:
    store = SQLiteStorage(str(tmp_path / "rl.db"))
    stale_ts = time.time() - 500
    store._conn.execute(
        "INSERT INTO evalgraph_rate_limits (bucket_key, window_start, hit_count) VALUES (?, ?, ?)",
        ("evalgraph:ip:stale", stale_ts, 9),
    )
    store._conn.commit()
    store.consume_rate_limit("evalgraph:ip:fresh", max_hits=10, window_seconds=60)
    rows = store._conn.execute("SELECT bucket_key FROM evalgraph_rate_limits").fetchall()
    keys = {r["bucket_key"] for r in rows}
    assert "evalgraph:ip:stale" not in keys
    assert "evalgraph:ip:fresh" in keys


def test_duplicate_version_and_batch_import_atomicity(tmp_path: Path) -> None:
    store = SQLiteStorage(str(tmp_path / "atomic.db"))
    store.ensure_seeded("demo")
    preset = get_seed_versions("demo")[0]
    with pytest.raises(ConflictError):
        store.create_version(preset)

    base_cases = get_seed_cases("demo")
    new_case = base_cases[0].model_copy(update={"case_id": "case-new-atomic", "is_preset": False})
    existing_case = base_cases[0]
    with pytest.raises(ConflictError):
        store.create_cases_batch([new_case, existing_case])
    # Atomic rollback means case-new-atomic must NOT exist.
    assert store.get_case("demo", "case-new-atomic") is None


def test_evaluate_suite_compiles_graphs_only_twice() -> None:
    versions = {v.version_id: v for v in get_seed_versions("demo")}
    cases = get_seed_cases("demo")
    real_builder = gate.build_agent_graph
    with patch("evalgraph.gate.build_agent_graph", wraps=real_builder) as spy:
        verdict, _summary, _reasons, _diffs = gate.evaluate_suite(
            versions["v1-baseline-guarded"],
            versions["v2-optimized-fast"],
            cases,
        )
    assert verdict == "SHIP"
    assert spy.call_count == 2
