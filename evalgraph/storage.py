"""Dual persistence layer: Supabase Postgres (anon + RLS) with SQLite WAL fallback."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx

from evalgraph.config import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT, get_env_settings
from evalgraph.models import (
    CaseDiff,
    CaseInput,
    DiffRun,
    DiffRunListItem,
    GoldenCase,
    GraphVersion,
    GraphVersionConfig,
    RunSummaryMetrics,
)
from evalgraph.seed import get_seed_cases, get_seed_versions

logger = logging.getLogger("evalgraph.storage")


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


class StorageError(RuntimeError):
    """Raised when a persistence operation fails."""


class ConflictError(StorageError):
    """Raised when a unique identifier already exists."""


class StorageBackend:
    """Unified interface for Supabase Postgres and SQLite WAL."""

    backend_name: Literal["supabase", "sqlite"]

    def ensure_seeded(self, workspace_id: str) -> None:
        raise NotImplementedError

    def list_versions(self, workspace_id: str) -> list[GraphVersion]:
        raise NotImplementedError

    def get_version(self, workspace_id: str, version_id: str) -> GraphVersion | None:
        raise NotImplementedError

    def create_version(self, version: GraphVersion) -> GraphVersion:
        raise NotImplementedError

    def update_version(self, version: GraphVersion) -> GraphVersion | None:
        raise NotImplementedError

    def delete_version(self, workspace_id: str, version_id: str) -> bool:
        raise NotImplementedError

    def list_cases(self, workspace_id: str) -> list[GoldenCase]:
        raise NotImplementedError

    def get_case(self, workspace_id: str, case_id: str) -> GoldenCase | None:
        raise NotImplementedError

    def create_case(self, case: GoldenCase) -> GoldenCase:
        raise NotImplementedError

    def create_cases_batch(self, cases: list[GoldenCase]) -> list[GoldenCase]:
        raise NotImplementedError

    def delete_case(self, workspace_id: str, case_id: str) -> bool:
        raise NotImplementedError

    def save_run(self, run: DiffRun) -> DiffRun:
        raise NotImplementedError

    def get_run(self, workspace_id: str, run_id: str) -> DiffRun | None:
        raise NotImplementedError

    def list_runs(
        self,
        workspace_id: str,
        limit: int = DEFAULT_PAGE_LIMIT,
        offset: int = 0,
        verdict: str | None = None,
    ) -> list[DiffRunListItem]:
        raise NotImplementedError

    def delete_run(self, workspace_id: str, run_id: str) -> bool:
        raise NotImplementedError

    def consume_rate_limit(
        self, bucket_key: str, max_hits: int, window_seconds: int
    ) -> tuple[bool, int, int]:
        raise NotImplementedError

    def ping(self) -> bool:
        raise NotImplementedError


class SQLiteStorage(StorageBackend):
    """Local-first SQLite WAL persistence backend."""

    backend_name: Literal["supabase", "sqlite"] = "sqlite"

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA busy_timeout=5000;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS evalgraph_versions (
                    version_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    is_preset INTEGER NOT NULL DEFAULT 0,
                    config_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS evalgraph_versions_ws_idx
                ON evalgraph_versions (workspace_id, created_at DESC)
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS evalgraph_cases (
                    case_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    input_json TEXT NOT NULL,
                    required_nodes TEXT NOT NULL DEFAULT '[]',
                    forbidden_nodes TEXT NOT NULL DEFAULT '[]',
                    expected_outcome TEXT NOT NULL,
                    max_steps INTEGER NOT NULL DEFAULT 10,
                    is_preset INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS evalgraph_cases_ws_idx
                ON evalgraph_cases (workspace_id, created_at ASC)
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS evalgraph_runs (
                    run_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL,
                    base_version_id TEXT NOT NULL,
                    cand_version_id TEXT NOT NULL,
                    base_label TEXT NOT NULL DEFAULT '',
                    cand_label TEXT NOT NULL DEFAULT '',
                    verdict TEXT NOT NULL,
                    summary_metrics TEXT NOT NULL,
                    gate_reasons TEXT NOT NULL DEFAULT '[]',
                    case_diffs TEXT NOT NULL DEFAULT '[]',
                    junit_xml TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS evalgraph_runs_ws_idx
                ON evalgraph_runs (workspace_id, created_at DESC)
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS evalgraph_rate_limits (
                    bucket_key TEXT PRIMARY KEY,
                    window_start REAL NOT NULL,
                    hit_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.commit()

    def ensure_seeded(self, workspace_id: str) -> None:
        with self._lock:
            cur = self._conn.cursor()
            v_count = cur.execute(
                "SELECT COUNT(*) FROM evalgraph_versions WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()[0]
            if v_count == 0:
                for version in get_seed_versions(workspace_id):
                    cur.execute(
                        """
                        INSERT OR IGNORE INTO evalgraph_versions
                        (version_id, workspace_id, label, description, is_preset,
                         config_json, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            version.version_id,
                            version.workspace_id,
                            version.label,
                            version.description,
                            1 if version.is_preset else 0,
                            version.config.model_dump_json(),
                            version.created_at,
                        ),
                    )
            c_count = cur.execute(
                "SELECT COUNT(*) FROM evalgraph_cases WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()[0]
            if c_count == 0:
                for case in get_seed_cases(workspace_id):
                    cur.execute(
                        """
                        INSERT OR IGNORE INTO evalgraph_cases
                        (case_id, workspace_id, title, category, input_json, required_nodes,
                         forbidden_nodes, expected_outcome, max_steps, is_preset, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            case.case_id,
                            case.workspace_id,
                            case.title,
                            case.category,
                            case.input.model_dump_json(),
                            json.dumps(case.required_nodes),
                            json.dumps(case.forbidden_nodes),
                            case.expected_outcome,
                            case.max_steps,
                            1 if case.is_preset else 0,
                            case.created_at,
                        ),
                    )
            self._conn.commit()

    @staticmethod
    def _row_to_version(row: sqlite3.Row) -> GraphVersion:
        return GraphVersion(
            version_id=row["version_id"],
            workspace_id=row["workspace_id"],
            label=row["label"],
            description=row["description"],
            is_preset=bool(row["is_preset"]),
            config=GraphVersionConfig.model_validate_json(row["config_json"]),
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_case(row: sqlite3.Row) -> GoldenCase:
        return GoldenCase(
            case_id=row["case_id"],
            workspace_id=row["workspace_id"],
            title=row["title"],
            category=row["category"],
            input=CaseInput.model_validate_json(row["input_json"]),
            required_nodes=json.loads(row["required_nodes"]),
            forbidden_nodes=json.loads(row["forbidden_nodes"]),
            expected_outcome=row["expected_outcome"],
            max_steps=row["max_steps"],
            is_preset=bool(row["is_preset"]),
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> DiffRun:
        return DiffRun(
            run_id=row["run_id"],
            workspace_id=row["workspace_id"],
            base_version_id=row["base_version_id"],
            cand_version_id=row["cand_version_id"],
            base_label=row["base_label"],
            cand_label=row["cand_label"],
            verdict=row["verdict"],
            summary_metrics=RunSummaryMetrics.model_validate_json(row["summary_metrics"]),
            gate_reasons=json.loads(row["gate_reasons"]),
            case_diffs=[CaseDiff.model_validate(item) for item in json.loads(row["case_diffs"])],
            junit_xml=row["junit_xml"],
            created_at=row["created_at"],
        )

    def list_versions(self, workspace_id: str) -> list[GraphVersion]:
        self.ensure_seeded(workspace_id)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM evalgraph_versions
                WHERE workspace_id = ?
                ORDER BY is_preset DESC, created_at ASC, version_id ASC
                LIMIT ?
                """,
                (workspace_id, MAX_PAGE_LIMIT),
            ).fetchall()
        return [self._row_to_version(r) for r in rows]

    def get_version(self, workspace_id: str, version_id: str) -> GraphVersion | None:
        self.ensure_seeded(workspace_id)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM evalgraph_versions WHERE workspace_id = ? AND version_id = ?",
                (workspace_id, version_id),
            ).fetchone()
        return self._row_to_version(row) if row else None

    def create_version(self, version: GraphVersion) -> GraphVersion:
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT INTO evalgraph_versions
                    (version_id, workspace_id, label, description, is_preset,
                     config_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        version.version_id,
                        version.workspace_id,
                        version.label,
                        version.description,
                        1 if version.is_preset else 0,
                        version.config.model_dump_json(),
                        version.created_at,
                    ),
                )
                self._conn.commit()
            except sqlite3.IntegrityError as exc:
                self._conn.rollback()
                raise ConflictError(f"Version '{version.version_id}' already exists.") from exc
        return version

    def update_version(self, version: GraphVersion) -> GraphVersion | None:
        with self._lock:
            cur = self._conn.execute(
                """
                UPDATE evalgraph_versions
                SET label = ?, description = ?, config_json = ?
                WHERE workspace_id = ? AND version_id = ? AND is_preset = 0
                """,
                (
                    version.label,
                    version.description,
                    version.config.model_dump_json(),
                    version.workspace_id,
                    version.version_id,
                ),
            )
            self._conn.commit()
            return version if cur.rowcount > 0 else None

    def delete_version(self, workspace_id: str, version_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                """
                DELETE FROM evalgraph_versions
                WHERE workspace_id = ? AND version_id = ? AND is_preset = 0
                """,
                (workspace_id, version_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def list_cases(self, workspace_id: str) -> list[GoldenCase]:
        self.ensure_seeded(workspace_id)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM evalgraph_cases
                WHERE workspace_id = ?
                ORDER BY is_preset DESC, created_at ASC, case_id ASC
                LIMIT ?
                """,
                (workspace_id, MAX_PAGE_LIMIT * 2),
            ).fetchall()
        return [self._row_to_case(r) for r in rows]

    def get_case(self, workspace_id: str, case_id: str) -> GoldenCase | None:
        self.ensure_seeded(workspace_id)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM evalgraph_cases WHERE workspace_id = ? AND case_id = ?",
                (workspace_id, case_id),
            ).fetchone()
        return self._row_to_case(row) if row else None

    def create_case(self, case: GoldenCase) -> GoldenCase:
        return self.create_cases_batch([case])[0]

    def create_cases_batch(self, cases: list[GoldenCase]) -> list[GoldenCase]:
        if not cases:
            return []
        with self._lock:
            try:
                self._conn.executemany(
                    """
                    INSERT INTO evalgraph_cases
                    (case_id, workspace_id, title, category, input_json, required_nodes,
                     forbidden_nodes, expected_outcome, max_steps, is_preset, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            case.case_id,
                            case.workspace_id,
                            case.title,
                            case.category,
                            case.input.model_dump_json(),
                            json.dumps(case.required_nodes),
                            json.dumps(case.forbidden_nodes),
                            case.expected_outcome,
                            case.max_steps,
                            1 if case.is_preset else 0,
                            case.created_at,
                        )
                        for case in cases
                    ],
                )
                self._conn.commit()
            except sqlite3.IntegrityError as exc:
                self._conn.rollback()
                raise ConflictError("One or more case identifiers already exist.") from exc
        return cases

    def delete_case(self, workspace_id: str, case_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                """
                DELETE FROM evalgraph_cases
                WHERE workspace_id = ? AND case_id = ? AND is_preset = 0
                """,
                (workspace_id, case_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def save_run(self, run: DiffRun) -> DiffRun:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO evalgraph_runs
                (run_id, workspace_id, base_version_id, cand_version_id, base_label, cand_label,
                 verdict, summary_metrics, gate_reasons, case_diffs, junit_xml, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.workspace_id,
                    run.base_version_id,
                    run.cand_version_id,
                    run.base_label,
                    run.cand_label,
                    run.verdict,
                    run.summary_metrics.model_dump_json(),
                    json.dumps(run.gate_reasons),
                    json.dumps([c.model_dump() for c in run.case_diffs]),
                    run.junit_xml,
                    run.created_at,
                ),
            )
            self._conn.commit()
        return run

    def get_run(self, workspace_id: str, run_id: str) -> DiffRun | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM evalgraph_runs WHERE workspace_id = ? AND run_id = ?",
                (workspace_id, run_id),
            ).fetchone()
        return self._row_to_run(row) if row else None

    def list_runs(
        self,
        workspace_id: str,
        limit: int = DEFAULT_PAGE_LIMIT,
        offset: int = 0,
        verdict: str | None = None,
    ) -> list[DiffRunListItem]:
        bounded_limit = max(1, min(limit, MAX_PAGE_LIMIT))
        bounded_offset = max(0, offset)
        with self._lock:
            if verdict in {"SHIP", "WARN", "BLOCK"}:
                rows = self._conn.execute(
                    """
                    SELECT run_id, workspace_id, base_version_id, cand_version_id,
                           base_label, cand_label, verdict, summary_metrics,
                           gate_reasons, created_at
                    FROM evalgraph_runs
                    WHERE workspace_id = ? AND verdict = ?
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (workspace_id, verdict, bounded_limit, bounded_offset),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    """
                    SELECT run_id, workspace_id, base_version_id, cand_version_id,
                           base_label, cand_label, verdict, summary_metrics,
                           gate_reasons, created_at
                    FROM evalgraph_runs
                    WHERE workspace_id = ?
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (workspace_id, bounded_limit, bounded_offset),
                ).fetchall()
        return [
            DiffRunListItem(
                run_id=r["run_id"],
                workspace_id=r["workspace_id"],
                base_version_id=r["base_version_id"],
                cand_version_id=r["cand_version_id"],
                base_label=r["base_label"],
                cand_label=r["cand_label"],
                verdict=r["verdict"],
                summary_metrics=RunSummaryMetrics.model_validate_json(r["summary_metrics"]),
                gate_reasons=json.loads(r["gate_reasons"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def delete_run(self, workspace_id: str, run_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM evalgraph_runs WHERE workspace_id = ? AND run_id = ?",
                (workspace_id, run_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def consume_rate_limit(
        self, bucket_key: str, max_hits: int, window_seconds: int
    ) -> tuple[bool, int, int]:
        now = time.time()
        with self._lock:
            # Prune expired buckets to prevent unbounded growth in local SQLite.
            self._conn.execute(
                "DELETE FROM evalgraph_rate_limits WHERE (? - window_start) >= ?",
                (now, window_seconds * 2),
            )
            row = self._conn.execute(
                "SELECT window_start, hit_count FROM evalgraph_rate_limits WHERE bucket_key = ?",
                (bucket_key,),
            ).fetchone()
            if row is None or (now - float(row["window_start"])) >= window_seconds:
                window_start = now
                hit_count = 1
            else:
                window_start = float(row["window_start"])
                hit_count = int(row["hit_count"]) + 1
            self._conn.execute(
                """
                INSERT INTO evalgraph_rate_limits (bucket_key, window_start, hit_count)
                VALUES (?, ?, ?)
                ON CONFLICT(bucket_key) DO UPDATE SET
                    window_start = excluded.window_start,
                    hit_count = excluded.hit_count
                """,
                (bucket_key, window_start, hit_count),
            )
            self._conn.commit()
        allowed = hit_count <= max_hits
        remaining = max(0, max_hits - hit_count)
        reset_in = max(0, int((window_start + window_seconds) - now))
        return allowed, remaining, reset_in

    def ping(self) -> bool:
        try:
            with self._lock:
                self._conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False


class SupabaseStorage(StorageBackend):
    """Supabase PostgREST storage using SUPABASE_ANON_KEY and strict RLS."""

    backend_name: Literal["supabase", "sqlite"] = "supabase"

    def __init__(self, supabase_url: str, anon_key: str) -> None:
        self._rest_url = f"{supabase_url}/rest/v1"
        self._headers = {
            "apikey": anon_key,
            "Authorization": f"Bearer {anon_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        self._client = httpx.Client(timeout=10.0)
        self._seeded_workspaces: set[str] = set()
        self._lock = threading.RLock()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers = dict(self._headers)
        if extra_headers:
            headers.update(extra_headers)
        try:
            resp = self._client.request(
                method,
                f"{self._rest_url}/{path}",
                params=params,
                json=json_body,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            logger.error("supabase_http_error", extra={"method": method, "path": path})
            raise StorageError("Database request failed") from exc
        if resp.status_code == 409:
            raise ConflictError("Record with this identifier already exists.")
        if resp.status_code >= 400:
            logger.error(
                "supabase_status_error",
                extra={"method": method, "path": path, "status": resp.status_code},
            )
            raise StorageError(f"Database returned status {resp.status_code}")
        return resp

    def ensure_seeded(self, workspace_id: str) -> None:
        with self._lock:
            if workspace_id in self._seeded_workspaces:
                return
        v_resp = self._request(
            "GET",
            "evalgraph_versions",
            params={"workspace_id": f"eq.{workspace_id}", "select": "version_id", "limit": "1"},
        )
        if not v_resp.json():
            payload = [
                {
                    "version_id": v.version_id,
                    "workspace_id": v.workspace_id,
                    "label": v.label,
                    "description": v.description,
                    "is_preset": v.is_preset,
                    "config_json": v.config.model_dump(),
                    "created_at": v.created_at,
                }
                for v in get_seed_versions(workspace_id)
            ]
            self._request(
                "POST",
                "evalgraph_versions",
                json_body=payload,
                extra_headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
            )
        c_resp = self._request(
            "GET",
            "evalgraph_cases",
            params={"workspace_id": f"eq.{workspace_id}", "select": "case_id", "limit": "1"},
        )
        if not c_resp.json():
            payload = [
                {
                    "case_id": c.case_id,
                    "workspace_id": c.workspace_id,
                    "title": c.title,
                    "category": c.category,
                    "input_json": c.input.model_dump(),
                    "required_nodes": c.required_nodes,
                    "forbidden_nodes": c.forbidden_nodes,
                    "expected_outcome": c.expected_outcome,
                    "max_steps": c.max_steps,
                    "is_preset": c.is_preset,
                    "created_at": c.created_at,
                }
                for c in get_seed_cases(workspace_id)
            ]
            self._request(
                "POST",
                "evalgraph_cases",
                json_body=payload,
                extra_headers={"Prefer": "resolution=ignore-duplicates,return=minimal"},
            )
        with self._lock:
            self._seeded_workspaces.add(workspace_id)

    @staticmethod
    def _row_to_version(row: dict[str, Any]) -> GraphVersion:
        return GraphVersion(
            version_id=row["version_id"],
            workspace_id=row["workspace_id"],
            label=row["label"],
            description=row.get("description", ""),
            is_preset=bool(row.get("is_preset", False)),
            config=GraphVersionConfig.model_validate(row["config_json"]),
            created_at=str(row["created_at"]),
        )

    @staticmethod
    def _row_to_case(row: dict[str, Any]) -> GoldenCase:
        return GoldenCase(
            case_id=row["case_id"],
            workspace_id=row["workspace_id"],
            title=row["title"],
            category=row["category"],
            input=CaseInput.model_validate(row["input_json"]),
            required_nodes=list(row.get("required_nodes", [])),
            forbidden_nodes=list(row.get("forbidden_nodes", [])),
            expected_outcome=row["expected_outcome"],
            max_steps=int(row["max_steps"]),
            is_preset=bool(row.get("is_preset", False)),
            created_at=str(row["created_at"]),
        )

    @staticmethod
    def _row_to_run(row: dict[str, Any]) -> DiffRun:
        return DiffRun(
            run_id=row["run_id"],
            workspace_id=row["workspace_id"],
            base_version_id=row["base_version_id"],
            cand_version_id=row["cand_version_id"],
            base_label=str(row.get("base_label") or ""),
            cand_label=str(row.get("cand_label") or ""),
            verdict=row["verdict"],
            summary_metrics=RunSummaryMetrics.model_validate(row["summary_metrics"]),
            gate_reasons=list(row.get("gate_reasons", [])),
            case_diffs=[CaseDiff.model_validate(item) for item in row.get("case_diffs", [])],
            junit_xml=str(row.get("junit_xml", "")),
            created_at=str(row["created_at"]),
        )

    def list_versions(self, workspace_id: str) -> list[GraphVersion]:
        self.ensure_seeded(workspace_id)
        resp = self._request(
            "GET",
            "evalgraph_versions",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "order": "is_preset.desc,created_at.asc,version_id.asc",
                "limit": str(MAX_PAGE_LIMIT),
            },
        )
        return [self._row_to_version(r) for r in resp.json()]

    def get_version(self, workspace_id: str, version_id: str) -> GraphVersion | None:
        self.ensure_seeded(workspace_id)
        resp = self._request(
            "GET",
            "evalgraph_versions",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "version_id": f"eq.{version_id}",
                "limit": "1",
            },
        )
        rows = resp.json()
        return self._row_to_version(rows[0]) if rows else None

    def create_version(self, version: GraphVersion) -> GraphVersion:
        resp = self._request(
            "POST",
            "evalgraph_versions",
            json_body={
                "version_id": version.version_id,
                "workspace_id": version.workspace_id,
                "label": version.label,
                "description": version.description,
                "is_preset": version.is_preset,
                "config_json": version.config.model_dump(),
                "created_at": version.created_at,
            },
        )
        return self._row_to_version(resp.json()[0])

    def update_version(self, version: GraphVersion) -> GraphVersion | None:
        resp = self._request(
            "PATCH",
            "evalgraph_versions",
            params={
                "workspace_id": f"eq.{version.workspace_id}",
                "version_id": f"eq.{version.version_id}",
                "is_preset": "eq.false",
            },
            json_body={
                "label": version.label,
                "description": version.description,
                "config_json": version.config.model_dump(),
            },
        )
        rows = resp.json()
        return self._row_to_version(rows[0]) if rows else None

    def delete_version(self, workspace_id: str, version_id: str) -> bool:
        resp = self._request(
            "DELETE",
            "evalgraph_versions",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "version_id": f"eq.{version_id}",
                "is_preset": "eq.false",
            },
        )
        return bool(resp.json())

    def list_cases(self, workspace_id: str) -> list[GoldenCase]:
        self.ensure_seeded(workspace_id)
        resp = self._request(
            "GET",
            "evalgraph_cases",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "order": "is_preset.desc,created_at.asc,case_id.asc",
                "limit": str(MAX_PAGE_LIMIT * 2),
            },
        )
        return [self._row_to_case(r) for r in resp.json()]

    def get_case(self, workspace_id: str, case_id: str) -> GoldenCase | None:
        self.ensure_seeded(workspace_id)
        resp = self._request(
            "GET",
            "evalgraph_cases",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "case_id": f"eq.{case_id}",
                "limit": "1",
            },
        )
        rows = resp.json()
        return self._row_to_case(rows[0]) if rows else None

    def create_case(self, case: GoldenCase) -> GoldenCase:
        return self.create_cases_batch([case])[0]

    def create_cases_batch(self, cases: list[GoldenCase]) -> list[GoldenCase]:
        if not cases:
            return []
        resp = self._request(
            "POST",
            "evalgraph_cases",
            json_body=[
                {
                    "case_id": case.case_id,
                    "workspace_id": case.workspace_id,
                    "title": case.title,
                    "category": case.category,
                    "input_json": case.input.model_dump(),
                    "required_nodes": case.required_nodes,
                    "forbidden_nodes": case.forbidden_nodes,
                    "expected_outcome": case.expected_outcome,
                    "max_steps": case.max_steps,
                    "is_preset": case.is_preset,
                    "created_at": case.created_at,
                }
                for case in cases
            ],
        )
        return [self._row_to_case(r) for r in resp.json()]

    def delete_case(self, workspace_id: str, case_id: str) -> bool:
        resp = self._request(
            "DELETE",
            "evalgraph_cases",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "case_id": f"eq.{case_id}",
                "is_preset": "eq.false",
            },
        )
        return bool(resp.json())

    def save_run(self, run: DiffRun) -> DiffRun:
        self._request(
            "POST",
            "evalgraph_runs",
            json_body={
                "run_id": run.run_id,
                "workspace_id": run.workspace_id,
                "base_version_id": run.base_version_id,
                "cand_version_id": run.cand_version_id,
                "base_label": run.base_label,
                "cand_label": run.cand_label,
                "verdict": run.verdict,
                "summary_metrics": run.summary_metrics.model_dump(),
                "gate_reasons": run.gate_reasons,
                "case_diffs": [c.model_dump() for c in run.case_diffs],
                "junit_xml": run.junit_xml,
                "created_at": run.created_at,
            },
        )
        return run

    def get_run(self, workspace_id: str, run_id: str) -> DiffRun | None:
        resp = self._request(
            "GET",
            "evalgraph_runs",
            params={
                "workspace_id": f"eq.{workspace_id}",
                "run_id": f"eq.{run_id}",
                "limit": "1",
            },
        )
        rows = resp.json()
        if not rows:
            return None
        run = self._row_to_run(rows[0])
        if not run.base_label or not run.cand_label:
            versions_map = {v.version_id: v.label for v in self.list_versions(workspace_id)}
            run.base_label = run.base_label or versions_map.get(
                run.base_version_id, run.base_version_id
            )
            run.cand_label = run.cand_label or versions_map.get(
                run.cand_version_id, run.cand_version_id
            )
        return run

    def list_runs(
        self,
        workspace_id: str,
        limit: int = DEFAULT_PAGE_LIMIT,
        offset: int = 0,
        verdict: str | None = None,
    ) -> list[DiffRunListItem]:
        bounded_limit = max(1, min(limit, MAX_PAGE_LIMIT))
        bounded_offset = max(0, offset)
        params: dict[str, Any] = {
            "workspace_id": f"eq.{workspace_id}",
            "select": (
                "run_id,workspace_id,base_version_id,cand_version_id,base_label,cand_label,"
                "verdict,summary_metrics,gate_reasons,created_at"
            ),
            "order": "created_at.desc",
            "limit": str(bounded_limit),
            "offset": str(bounded_offset),
        }
        if verdict in {"SHIP", "WARN", "BLOCK"}:
            params["verdict"] = f"eq.{verdict}"
        resp = self._request("GET", "evalgraph_runs", params=params)
        rows = resp.json()
        needs_labels = any(not r.get("base_label") or not r.get("cand_label") for r in rows)
        versions_map = (
            {v.version_id: v.label for v in self.list_versions(workspace_id)}
            if needs_labels
            else {}
        )
        return [
            DiffRunListItem(
                run_id=r["run_id"],
                workspace_id=r["workspace_id"],
                base_version_id=r["base_version_id"],
                cand_version_id=r["cand_version_id"],
                base_label=str(
                    r.get("base_label")
                    or versions_map.get(r["base_version_id"], r["base_version_id"])
                ),
                cand_label=str(
                    r.get("cand_label")
                    or versions_map.get(r["cand_version_id"], r["cand_version_id"])
                ),
                verdict=r["verdict"],
                summary_metrics=RunSummaryMetrics.model_validate(r["summary_metrics"]),
                gate_reasons=list(r.get("gate_reasons", [])),
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]

    def delete_run(self, workspace_id: str, run_id: str) -> bool:
        resp = self._request(
            "DELETE",
            "evalgraph_runs",
            params={"workspace_id": f"eq.{workspace_id}", "run_id": f"eq.{run_id}"},
        )
        return bool(resp.json())

    def consume_rate_limit(
        self, bucket_key: str, max_hits: int, window_seconds: int
    ) -> tuple[bool, int, int]:
        resp = self._request(
            "POST",
            "rpc/evalgraph_consume_rate_limit",
            json_body={
                "p_bucket": bucket_key,
                "p_max_hits": max_hits,
                "p_window_seconds": window_seconds,
            },
        )
        rows = resp.json()
        if not rows:
            return True, max_hits - 1, window_seconds
        item = rows[0]
        return bool(item["allowed"]), int(item["remaining"]), int(item["reset_in_seconds"])

    def ping(self) -> bool:
        try:
            self._request(
                "GET",
                "evalgraph_versions",
                params={"select": "version_id", "limit": "1"},
            )
            return True
        except StorageError:
            return False


def create_storage_backend() -> StorageBackend:
    settings = get_env_settings()
    supabase_url = str(settings["supabase_url"])
    supabase_anon_key = str(settings["supabase_anon_key"])
    if supabase_url and supabase_anon_key:
        logger.info("storage_backend_selected", extra={"backend": "supabase"})
        return SupabaseStorage(supabase_url, supabase_anon_key)
    sqlite_path = str(settings["sqlite_path"])
    logger.info("storage_backend_selected", extra={"backend": "sqlite"})
    return SQLiteStorage(sqlite_path)
