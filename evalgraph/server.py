"""FastAPI REST API for evalgraph trajectory diff and release gates."""

from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import ValidationError

from evalgraph import __version__
from evalgraph.config import (
    DEFAULT_MAX_ACCURACY_DROP_PCT,
    DEFAULT_MAX_COST_INCREASE_PCT,
    DEFAULT_MAX_P95_LATENCY_INCREASE_PCT,
    DEFAULT_MIN_TRAJECTORY_SIMILARITY_PCT,
    DEFAULT_PAGE_LIMIT,
    GRAPH_EDGES,
    MAX_IMPORT_BYTES,
    MAX_IMPORT_CASES,
    MAX_PAGE_LIMIT,
    MODEL_TIERS,
    NODE_CATALOG,
    NODE_LABELS,
    get_env_settings,
)
from evalgraph.exporters import export_csv_matrix, export_junit_xml, export_pr_markdown
from evalgraph.gate import evaluate_suite
from evalgraph.models import (
    BatchImportResponse,
    DiffRun,
    DiffRunListItem,
    GoldenCase,
    GoldenCaseCreate,
    GraphVersion,
    GraphVersionCreate,
    GraphVersionUpdate,
    HealthStatus,
    RunRequest,
    validate_slug,
)
from evalgraph.storage import (
    ConflictError,
    StorageBackend,
    StorageError,
    create_storage_backend,
    utc_now_iso,
)


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": utc_now_iso(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in ("method", "path", "status", "backend", "workspace_id", "run_id", "verdict"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload)


def _configure_logging(level_name: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root = logging.getLogger("evalgraph")
    root.handlers = [handler]
    root.setLevel(getattr(logging, level_name, logging.INFO))
    root.propagate = False


def _slugify(prefix: str, text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:32]
    suffix = uuid.uuid4().hex[:6]
    candidate = f"{prefix}-{clean}-{suffix}" if clean else f"{prefix}-{suffix}"
    return candidate[:64].strip("-")


def _client_bucket(request: Request, trust_proxy: bool = False) -> str:
    client_ip = ""
    if trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            # Trust the rightmost proxy-appended hop rather than caller-controlled prefix.
            client_ip = forwarded.split(",")[-1].strip()
    if not client_ip and request.client:
        client_ip = request.client.host
    safe_ip = re.sub(r"[^a-zA-Z0-9._-]", "_", client_ip or "local")[:60]
    return f"evalgraph:ip:{safe_ip}"


def create_app(storage: StorageBackend | None = None) -> FastAPI:
    settings = get_env_settings()
    _configure_logging(str(settings["log_level"]))
    logger = logging.getLogger("evalgraph.server")
    store = storage or create_storage_backend()
    rate_limit_max = int(settings["rate_limit_max"])
    rate_limit_window = int(settings["rate_limit_window_seconds"])
    trust_proxy = bool(settings["trust_proxy"])
    default_workspace = str(settings["default_workspace"])

    app = FastAPI(
        title="evalgraph API",
        version=__version__,
        description="Side-by-side LangGraph v1 vs v2 trajectory diff and release gate engine",
    )

    app.state.storage = store

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings["cors_origins"]),  # type: ignore[arg-type]
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def security_and_logging_middleware(request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        return response

    def _enforce_rate_limit(request: Request) -> None:
        bucket = _client_bucket(request, trust_proxy=trust_proxy)
        try:
            allowed, _, reset_in = store.consume_rate_limit(
                bucket, rate_limit_max, rate_limit_window
            )
        except StorageError:
            # Fail open on transient rate-limit storage glitches to preserve availability
            return
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded. Retry in {reset_in} seconds.",
                headers={"Retry-After": str(reset_in)},
            )

    def _resolve_workspace(workspace_id: str | None) -> str:
        raw = workspace_id if workspace_id else default_workspace
        try:
            return validate_slug(raw, "workspace_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.exception_handler(ConflictError)
    async def conflict_error_handler(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(StorageError)
    async def storage_error_handler(_request: Request, _exc: StorageError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": "Persistence service is temporarily unavailable."},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_error",
            extra={"method": request.method, "path": request.url.path},
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected server error occurred."},
        )

    @app.get("/health", response_model=HealthStatus)
    @app.get("/api/health", response_model=HealthStatus)
    def health_check() -> HealthStatus:
        ok = store.ping()
        return HealthStatus(
            status="ok" if ok else "degraded",
            version=__version__,
            storage_backend=store.backend_name,
            langgraph_available=True,
            timestamp=utc_now_iso(),
        )

    @app.get("/api/meta")
    def get_meta() -> dict[str, Any]:
        return {
            "version": __version__,
            "storage_backend": store.backend_name,
            "default_workspace": default_workspace,
            "nodes": [
                {"id": node, "label": NODE_LABELS[node]}
                for node in NODE_CATALOG
            ],
            "edges": [{"source": src, "target": dst} for src, dst in GRAPH_EDGES],
            "model_tiers": {
                tier: {
                    "label": pricing.label,
                    "input_per_1k_usd": pricing.input_per_1k_usd,
                    "output_per_1k_usd": pricing.output_per_1k_usd,
                    "latency_multiplier": pricing.latency_multiplier,
                }
                for tier, pricing in MODEL_TIERS.items()
            },
            "default_thresholds": {
                "max_accuracy_drop_pct": DEFAULT_MAX_ACCURACY_DROP_PCT,
                "max_cost_increase_pct": DEFAULT_MAX_COST_INCREASE_PCT,
                "max_p95_latency_increase_pct": DEFAULT_MAX_P95_LATENCY_INCREASE_PCT,
                "min_trajectory_similarity_pct": DEFAULT_MIN_TRAJECTORY_SIMILARITY_PCT,
            },
            "import_limits": {
                "max_bytes": MAX_IMPORT_BYTES,
                "max_cases": MAX_IMPORT_CASES,
            },
        }

    # --- Versions ---

    @app.get("/api/versions", response_model=list[GraphVersion])
    def list_versions(workspace_id: str | None = Query(default=None)) -> list[GraphVersion]:
        ws = _resolve_workspace(workspace_id)
        return store.list_versions(ws)

    @app.post("/api/versions", response_model=GraphVersion, status_code=201)
    def create_version(payload: GraphVersionCreate, request: Request) -> GraphVersion:
        _enforce_rate_limit(request)
        ws = payload.workspace_id
        store.ensure_seeded(ws)
        version_id = payload.version_id or _slugify("ver", payload.label)
        if store.get_version(ws, version_id) is not None:
            raise HTTPException(status_code=409, detail=f"Version '{version_id}' already exists.")
        version = GraphVersion(
            version_id=version_id,
            workspace_id=ws,
            label=payload.label.strip(),
            description=payload.description.strip(),
            is_preset=False,
            config=payload.config,
            created_at=utc_now_iso(),
        )
        return store.create_version(version)

    @app.patch("/api/versions/{version_id}", response_model=GraphVersion)
    def update_version(
        version_id: str,
        payload: GraphVersionUpdate,
        request: Request,
        workspace_id: str | None = Query(default=None),
    ) -> GraphVersion:
        _enforce_rate_limit(request)
        ws = _resolve_workspace(workspace_id)
        try:
            vid = validate_slug(version_id, "version_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        existing = store.get_version(ws, vid)
        if existing is None:
            raise HTTPException(status_code=404, detail="Version not found.")
        if existing.is_preset:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Preset versions cannot be edited. "
                    "Clone the preset to create a custom version."
                ),
            )
        updated = existing.model_copy(
            update={
                "label": payload.label.strip() if payload.label is not None else existing.label,
                "description": (
                    payload.description.strip()
                    if payload.description is not None
                    else existing.description
                ),
                "config": payload.config if payload.config is not None else existing.config,
            }
        )
        saved = store.update_version(updated)
        if saved is None:
            raise HTTPException(status_code=404, detail="Version not found.")
        return saved

    @app.delete("/api/versions/{version_id}", status_code=204)
    def delete_version(
        version_id: str,
        request: Request,
        workspace_id: str | None = Query(default=None),
    ) -> Response:
        _enforce_rate_limit(request)
        ws = _resolve_workspace(workspace_id)
        try:
            vid = validate_slug(version_id, "version_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        existing = store.get_version(ws, vid)
        if existing is None:
            raise HTTPException(status_code=404, detail="Version not found.")
        if existing.is_preset:
            raise HTTPException(status_code=403, detail="Preset versions cannot be deleted.")
        store.delete_version(ws, vid)
        return Response(status_code=204)

    # --- Golden Cases ---

    @app.get("/api/cases", response_model=list[GoldenCase])
    def list_cases(workspace_id: str | None = Query(default=None)) -> list[GoldenCase]:
        ws = _resolve_workspace(workspace_id)
        return store.list_cases(ws)

    @app.post("/api/cases", response_model=GoldenCase, status_code=201)
    def create_case(payload: GoldenCaseCreate, request: Request) -> GoldenCase:
        _enforce_rate_limit(request)
        ws = payload.workspace_id
        store.ensure_seeded(ws)
        case_id = payload.case_id or _slugify("case", payload.title)
        if store.get_case(ws, case_id) is not None:
            raise HTTPException(status_code=409, detail=f"Case '{case_id}' already exists.")
        case = GoldenCase(
            case_id=case_id,
            workspace_id=ws,
            title=payload.title.strip(),
            category=payload.category.strip(),
            input=payload.input,
            required_nodes=payload.required_nodes,
            forbidden_nodes=payload.forbidden_nodes,
            expected_outcome=payload.expected_outcome,
            max_steps=payload.max_steps,
            is_preset=False,
            created_at=utc_now_iso(),
        )
        return store.create_case(case)

    @app.post("/api/cases/import", response_model=BatchImportResponse, status_code=201)
    async def import_cases(
        request: Request,
        workspace_id: str | None = Query(default=None),
    ) -> BatchImportResponse:
        _enforce_rate_limit(request)
        ws = _resolve_workspace(workspace_id)
        body = await request.body()
        if len(body) > MAX_IMPORT_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Import payload exceeds {MAX_IMPORT_BYTES // 1024} KB limit.",
            )
        try:
            raw_data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=400, detail="Invalid UTF-8 JSON payload.") from exc

        items = raw_data.get("cases") if isinstance(raw_data, dict) else raw_data
        if not isinstance(items, list) or len(items) == 0:
            raise HTTPException(
                status_code=400,
                detail="Payload must be a non-empty JSON array of cases or {\"cases\": [...]}.",
            )
        if len(items) > MAX_IMPORT_CASES:
            raise HTTPException(
                status_code=400,
                detail=f"Batch import is capped at {MAX_IMPORT_CASES} cases per request.",
            )

        store.ensure_seeded(ws)
        validated: list[GoldenCaseCreate] = []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                raise HTTPException(
                    status_code=400, detail=f"Case at index {idx} must be an object."
                )
            patched = dict(item)
            patched["workspace_id"] = ws
            try:
                validated.append(GoldenCaseCreate.model_validate(patched))
            except ValidationError as exc:
                raise HTTPException(
                    status_code=422,
                    detail=f"Validation failed at case index {idx}: {exc.errors()[0]['msg']}",
                ) from exc

        to_create: list[GoldenCase] = []
        seen_ids: set[str] = set()
        now_iso = utc_now_iso()
        for item in validated:
            case_id = item.case_id or _slugify("case", item.title)
            if case_id in seen_ids or store.get_case(ws, case_id) is not None:
                case_id = _slugify("case", item.title)
            seen_ids.add(case_id)
            to_create.append(
                GoldenCase(
                    case_id=case_id,
                    workspace_id=ws,
                    title=item.title.strip(),
                    category=item.category.strip(),
                    input=item.input,
                    required_nodes=item.required_nodes,
                    forbidden_nodes=item.forbidden_nodes,
                    expected_outcome=item.expected_outcome,
                    max_steps=item.max_steps,
                    is_preset=False,
                    created_at=now_iso,
                )
            )
        created = store.create_cases_batch(to_create)
        return BatchImportResponse(imported_count=len(created), cases=created)

    @app.delete("/api/cases/{case_id}", status_code=204)
    def delete_case(
        case_id: str,
        request: Request,
        workspace_id: str | None = Query(default=None),
    ) -> Response:
        _enforce_rate_limit(request)
        ws = _resolve_workspace(workspace_id)
        try:
            cid = validate_slug(case_id, "case_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        existing = store.get_case(ws, cid)
        if existing is None:
            raise HTTPException(status_code=404, detail="Case not found.")
        if existing.is_preset:
            raise HTTPException(status_code=403, detail="Preset golden cases cannot be deleted.")
        store.delete_case(ws, cid)
        return Response(status_code=204)

    # --- Runs & Exports ---

    @app.get("/api/runs", response_model=list[DiffRunListItem])
    def list_runs(
        workspace_id: str | None = Query(default=None),
        limit: int = Query(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
        offset: int = Query(default=0, ge=0),
        verdict: str | None = Query(default=None),
    ) -> list[DiffRunListItem]:
        ws = _resolve_workspace(workspace_id)
        return store.list_runs(ws, limit=limit, offset=offset, verdict=verdict)

    @app.post("/api/runs", response_model=DiffRun, status_code=201)
    def create_run(payload: RunRequest, request: Request) -> DiffRun:
        _enforce_rate_limit(request)
        ws = payload.workspace_id
        base_version = store.get_version(ws, payload.base_version_id)
        if base_version is None:
            raise HTTPException(status_code=404, detail="Baseline version not found.")
        cand_version = store.get_version(ws, payload.cand_version_id)
        if cand_version is None:
            raise HTTPException(status_code=404, detail="Candidate version not found.")

        cases = store.list_cases(ws)
        verdict, summary, reasons, case_diffs = evaluate_suite(
            base_version, cand_version, cases, payload.thresholds
        )
        run_id = f"run-{uuid.uuid4().hex[:12]}"
        run = DiffRun(
            run_id=run_id,
            workspace_id=ws,
            base_version_id=base_version.version_id,
            cand_version_id=cand_version.version_id,
            base_label=base_version.label,
            cand_label=cand_version.label,
            verdict=verdict,
            summary_metrics=summary,
            gate_reasons=reasons,
            case_diffs=case_diffs,
            created_at=utc_now_iso(),
        )
        run.junit_xml = export_junit_xml(run)
        store.save_run(run)
        logger.info(
            "run_completed",
            extra={"workspace_id": ws, "run_id": run.run_id, "verdict": run.verdict},
        )
        return run

    @app.get("/api/runs/{run_id}", response_model=DiffRun)
    def get_run(
        run_id: str,
        workspace_id: str | None = Query(default=None),
    ) -> DiffRun:
        ws = _resolve_workspace(workspace_id)
        try:
            rid = validate_slug(run_id, "run_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        run = store.get_run(ws, rid)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found.")
        return run

    @app.delete("/api/runs/{run_id}", status_code=204)
    def delete_run(
        run_id: str,
        request: Request,
        workspace_id: str | None = Query(default=None),
    ) -> Response:
        _enforce_rate_limit(request)
        ws = _resolve_workspace(workspace_id)
        try:
            rid = validate_slug(run_id, "run_id")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        deleted = store.delete_run(ws, rid)
        if not deleted:
            raise HTTPException(status_code=404, detail="Run not found.")
        return Response(status_code=204)

    @app.get("/api/runs/{run_id}/export/junit")
    def get_run_junit(
        run_id: str,
        workspace_id: str | None = Query(default=None),
    ) -> Response:
        run = get_run(run_id, workspace_id)
        xml_payload = run.junit_xml or export_junit_xml(run)
        return Response(
            content=xml_payload,
            media_type="application/xml; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{run.run_id}-junit.xml"'},
        )

    @app.get("/api/runs/{run_id}/export/pr-markdown")
    def get_run_markdown(
        run_id: str,
        workspace_id: str | None = Query(default=None),
    ) -> PlainTextResponse:
        run = get_run(run_id, workspace_id)
        return PlainTextResponse(
            content=export_pr_markdown(run),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{run.run_id}-pr-summary.md"'},
        )

    @app.get("/api/runs/{run_id}/export/csv")
    def get_run_csv(
        run_id: str,
        workspace_id: str | None = Query(default=None),
    ) -> Response:
        run = get_run(run_id, workspace_id)
        return Response(
            content=export_csv_matrix(run),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{run.run_id}-diff.csv"'},
        )

    return app


app = create_app()
