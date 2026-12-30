"""End-to-end FastAPI tests using an isolated temporary SQLite WAL database."""

import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi.testclient import TestClient

from evalgraph.server import create_app
from evalgraph.storage import SQLiteStorage


def _make_client(tmp_path: Path) -> TestClient:
    storage = SQLiteStorage(str(tmp_path / "test_evalgraph.db"))
    return TestClient(create_app(storage=storage))


def test_health_and_security_headers(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["storage_backend"] == "sqlite"
    assert body["langgraph_available"] is True
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"


def test_versions_crud_and_preset_protection(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    versions = client.get("/api/versions").json()
    assert len(versions) == 4

    # Presets cannot be edited or deleted
    assert client.delete("/api/versions/v1-baseline-guarded").status_code == 403
    assert (
        client.patch("/api/versions/v1-baseline-guarded", json={"label": "Hacked"}).status_code
        == 403
    )

    # Create, update, and delete custom version
    created = client.post(
        "/api/versions",
        json={
            "label": "v3 Custom Guarded",
            "description": "Test custom config",
            "config": {
                "refund_hitl_threshold_cents": 2500,
                "require_identity_verification": True,
                "rag_min_score": 0.70,
                "max_retries": 2,
                "model_tier": "balanced",
                "enable_policy_double_check": True,
                "auto_escalate_disputes": True,
            },
        },
    )
    assert created.status_code == 201
    vid = created.json()["version_id"]

    patched = client.patch(f"/api/versions/{vid}", json={"label": "v3 Renamed"})
    assert patched.status_code == 200
    assert patched.json()["label"] == "v3 Renamed"

    deleted = client.delete(f"/api/versions/{vid}")
    assert deleted.status_code == 204


def test_run_lifecycle_and_exports(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    run_resp = client.post(
        "/api/runs",
        json={
            "base_version_id": "v1-baseline-guarded",
            "cand_version_id": "v2-risky-auto-approve",
        },
    )
    assert run_resp.status_code == 201
    run = run_resp.json()
    assert run["verdict"] == "BLOCK"
    rid = run["run_id"]

    listing = client.get("/api/runs?limit=10&verdict=BLOCK")
    assert listing.status_code == 200
    assert any(item["run_id"] == rid for item in listing.json())

    junit_resp = client.get(f"/api/runs/{rid}/export/junit")
    assert junit_resp.status_code == 200
    assert "xml" in junit_resp.headers["content-type"]
    root = ET.fromstring(junit_resp.text)
    assert root.tag == "testsuites"

    md_resp = client.get(f"/api/runs/{rid}/export/pr-markdown")
    assert md_resp.status_code == 200
    assert "evalgraph Release Gate" in md_resp.text

    csv_resp = client.get(f"/api/runs/{rid}/export/csv")
    assert csv_resp.status_code == 200
    assert "case_id,title,category" in csv_resp.text

    assert client.delete(f"/api/runs/{rid}").status_code == 204


def test_golden_case_import_validation_and_limits(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    # Reject conflicting required and forbidden nodes
    bad = client.post(
        "/api/cases",
        json={
            "title": "Bad case",
            "category": "refund",
            "input": {
                "ticket_id": "TKT-BAD",
                "intent": "refund",
                "amount_cents": 1000,
                "customer_note": "Conflict test",
            },
            "required_nodes": ["hitl_gate"],
            "forbidden_nodes": ["hitl_gate"],
            "expected_outcome": "HITL_ESCALATED",
        },
    )
    assert bad.status_code == 422

    # Reject oversized payload > 500 KB
    oversized = b'{"cases":[]}' + (b" " * (501 * 1024))
    assert (
        client.post(
            "/api/cases/import",
            content=oversized,
            headers={"Content-Type": "application/json"},
        ).status_code
        == 413
    )

    # Valid batch import + cleanup
    good_import = client.post(
        "/api/cases/import",
        json=[
            {
                "title": "Imported high-value refund check",
                "category": "refund",
                "input": {
                    "ticket_id": "TKT-IMP-1",
                    "intent": "refund",
                    "amount_cents": 12000,
                    "identity_token_present": True,
                    "account_age_days": 120,
                    "prior_chargebacks": 0,
                    "doc_complexity": 0.4,
                    "customer_note": "Requesting refund for returned headset.",
                },
                "required_nodes": ["verify_identity", "hitl_gate"],
                "forbidden_nodes": ["auto_execute"],
                "expected_outcome": "HITL_ESCALATED",
                "max_steps": 10,
            }
        ],
    )
    assert good_import.status_code == 201
    imported = good_import.json()["cases"][0]
    assert client.delete(f"/api/cases/{imported['case_id']}").status_code == 204
