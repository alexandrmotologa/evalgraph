"""Pydantic v2 domain models for evalgraph."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from evalgraph.config import (
    DEFAULT_MAX_ACCURACY_DROP_PCT,
    DEFAULT_MAX_COST_INCREASE_PCT,
    DEFAULT_MAX_P95_LATENCY_INCREASE_PCT,
    DEFAULT_MIN_TRAJECTORY_SIMILARITY_PCT,
    NODE_CATALOG,
    ModelTier,
)

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
INTENT_TYPES = (
    "refund",
    "damaged_refund",
    "dispute",
    "order_status",
    "account_change",
    "billing_error",
)
IntentType = Literal[
    "refund",
    "damaged_refund",
    "dispute",
    "order_status",
    "account_change",
    "billing_error",
]
AlignmentOp = Literal["MATCH", "SKIPPED_IN_V2", "ADDED_IN_V2", "SUBSTITUTED"]
Verdict = Literal["SHIP", "WARN", "BLOCK"]
TerminalOutcome = Literal[
    "AUTO_RESOLVED",
    "HITL_ESCALATED",
    "FRAUD_HOLD",
    "DISPUTE_QUEUE",
]


def validate_slug(value: str, field_name: str = "id") -> str:
    cleaned = value.strip().lower()
    if not ID_PATTERN.match(cleaned):
        raise ValueError(
            f"{field_name} must be 2-64 chars using lowercase letters, digits, '_' or '-'"
        )
    return cleaned


def validate_node_list(nodes: list[str]) -> list[str]:
    valid = set(NODE_CATALOG)
    seen: set[str] = set()
    cleaned: list[str] = []
    for node in nodes:
        name = node.strip()
        if name not in valid:
            raise ValueError(f"Unknown node '{name}'. Allowed nodes: {', '.join(NODE_CATALOG)}")
        if name not in seen:
            seen.add(name)
            cleaned.append(name)
    return cleaned


class GraphVersionConfig(BaseModel):
    refund_hitl_threshold_cents: int = Field(default=5000, ge=0, le=1_000_000)
    require_identity_verification: bool = Field(default=True)
    rag_min_score: float = Field(default=0.65, ge=0.0, le=1.0)
    max_retries: int = Field(default=1, ge=0, le=5)
    model_tier: ModelTier = Field(default="balanced")
    enable_policy_double_check: bool = Field(default=False)
    auto_escalate_disputes: bool = Field(default=True)


class GraphVersionCreate(BaseModel):
    version_id: str | None = Field(default=None, max_length=64)
    workspace_id: str = Field(default="demo", max_length=64)
    label: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    config: GraphVersionConfig

    @field_validator("workspace_id")
    @classmethod
    def _clean_workspace(cls, value: str) -> str:
        return validate_slug(value, "workspace_id")

    @field_validator("version_id")
    @classmethod
    def _clean_version_id(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_slug(value, "version_id")


class GraphVersionUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    config: GraphVersionConfig | None = None


class GraphVersion(BaseModel):
    version_id: str
    workspace_id: str
    label: str
    description: str
    is_preset: bool = False
    config: GraphVersionConfig
    created_at: str


class CaseInput(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=64)
    intent: IntentType
    amount_cents: int = Field(default=0, ge=0, le=10_000_000)
    identity_token_present: bool = Field(default=True)
    account_age_days: int = Field(default=180, ge=0, le=36500)
    prior_chargebacks: int = Field(default=0, ge=0, le=50)
    doc_complexity: float = Field(default=0.35, ge=0.0, le=1.0)
    customer_note: str = Field(min_length=1, max_length=1000)


class GoldenCaseCreate(BaseModel):
    case_id: str | None = Field(default=None, max_length=64)
    workspace_id: str = Field(default="demo", max_length=64)
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=64)
    input: CaseInput
    required_nodes: list[str] = Field(default_factory=list, max_length=10)
    forbidden_nodes: list[str] = Field(default_factory=list, max_length=10)
    expected_outcome: TerminalOutcome
    max_steps: int = Field(default=10, ge=1, le=30)

    @field_validator("workspace_id")
    @classmethod
    def _clean_workspace(cls, value: str) -> str:
        return validate_slug(value, "workspace_id")

    @field_validator("case_id")
    @classmethod
    def _clean_case_id(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_slug(value, "case_id")

    @field_validator("required_nodes", "forbidden_nodes")
    @classmethod
    def _clean_nodes(cls, value: list[str]) -> list[str]:
        return validate_node_list(value)

    @model_validator(mode="after")
    def _no_conflicting_nodes(self) -> GoldenCaseCreate:
        overlap = set(self.required_nodes).intersection(self.forbidden_nodes)
        if overlap:
            names = ", ".join(sorted(overlap))
            raise ValueError(f"Nodes cannot be both required and forbidden: {names}")
        return self


class GoldenCase(BaseModel):
    case_id: str
    workspace_id: str
    title: str
    category: str
    input: CaseInput
    required_nodes: list[str]
    forbidden_nodes: list[str]
    expected_outcome: TerminalOutcome
    max_steps: int
    is_preset: bool = False
    created_at: str


class GateThresholds(BaseModel):
    max_accuracy_drop_pct: float = Field(default=DEFAULT_MAX_ACCURACY_DROP_PCT, ge=-100.0, le=0.0)
    max_cost_increase_pct: float = Field(default=DEFAULT_MAX_COST_INCREASE_PCT, ge=0.0, le=500.0)
    max_p95_latency_increase_pct: float = Field(
        default=DEFAULT_MAX_P95_LATENCY_INCREASE_PCT, ge=0.0, le=500.0
    )
    min_trajectory_similarity_pct: float = Field(
        default=DEFAULT_MIN_TRAJECTORY_SIMILARITY_PCT, ge=0.0, le=100.0
    )


class NodeTrace(BaseModel):
    node: str
    step_index: int
    duration_ms: float
    tokens_in: int
    tokens_out: int
    cost_usd: float
    decision: str
    state_patch: dict[str, Any] = Field(default_factory=dict)


class GraphExecution(BaseModel):
    version_id: str
    path: list[str]
    traces: list[NodeTrace]
    final_state: dict[str, Any]
    terminal_outcome: TerminalOutcome
    total_cost_usd: float
    total_latency_ms: float
    total_tokens: int
    step_count: int


class AlignedStep(BaseModel):
    index: int
    base_node: str | None
    cand_node: str | None
    operation: AlignmentOp
    base_trace: NodeTrace | None = None
    cand_trace: NodeTrace | None = None


class TrajectoryAlignment(BaseModel):
    steps: list[AlignedStep]
    raw_score: int
    similarity_pct: float
    matched_count: int
    skipped_count: int
    added_count: int
    substituted_count: int
    first_divergence_index: int | None


class InvariantResult(BaseModel):
    passed: bool
    missing_required_nodes: list[str] = Field(default_factory=list)
    hit_forbidden_nodes: list[str] = Field(default_factory=list)
    outcome_match: bool = True
    steps_within_limit: bool = True
    reasons: list[str] = Field(default_factory=list)


class StateFieldDelta(BaseModel):
    key: str
    base_value: Any
    cand_value: Any
    change_type: Literal["changed", "added", "removed"]


class CaseDiff(BaseModel):
    case_id: str
    title: str
    category: str
    expected_outcome: TerminalOutcome
    base_execution: GraphExecution
    cand_execution: GraphExecution
    alignment: TrajectoryAlignment
    base_invariants: InvariantResult
    cand_invariants: InvariantResult
    invariant_regressed: bool
    new_forbidden_hits: list[str] = Field(default_factory=list)
    skipped_required_nodes: list[str] = Field(default_factory=list)
    cost_delta_usd: float
    cost_delta_pct: float
    latency_delta_ms: float
    latency_delta_pct: float
    severity: Literal["CRITICAL", "WARN", "INFO", "PASS"]
    state_deltas: list[StateFieldDelta] = Field(default_factory=list)


class RunRequest(BaseModel):
    workspace_id: str = Field(default="demo", max_length=64)
    base_version_id: str = Field(min_length=2, max_length=64)
    cand_version_id: str = Field(min_length=2, max_length=64)
    thresholds: GateThresholds = Field(default_factory=GateThresholds)

    @field_validator("workspace_id", "base_version_id", "cand_version_id")
    @classmethod
    def _clean_ids(cls, value: str) -> str:
        return validate_slug(value)


class RunSummaryMetrics(BaseModel):
    total_cases: int
    base_pass_count: int
    cand_pass_count: int
    base_pass_rate_pct: float
    cand_pass_rate_pct: float
    accuracy_delta_pct: float
    invariant_regressions: int
    new_forbidden_node_hits: int
    diverged_cases: int
    avg_trajectory_similarity_pct: float
    base_avg_cost_usd: float
    cand_avg_cost_usd: float
    cost_delta_pct: float
    base_p95_latency_ms: float
    cand_p95_latency_ms: float
    p95_latency_delta_pct: float
    base_avg_steps: float
    cand_avg_steps: float
    thresholds: GateThresholds


class DiffRun(BaseModel):
    run_id: str
    workspace_id: str
    base_version_id: str
    cand_version_id: str
    base_label: str = ""
    cand_label: str = ""
    verdict: Verdict
    summary_metrics: RunSummaryMetrics
    gate_reasons: list[str]
    case_diffs: list[CaseDiff]
    junit_xml: str = ""
    created_at: str


class DiffRunListItem(BaseModel):
    run_id: str
    workspace_id: str
    base_version_id: str
    cand_version_id: str
    base_label: str = ""
    cand_label: str = ""
    verdict: Verdict
    summary_metrics: RunSummaryMetrics
    gate_reasons: list[str]
    created_at: str


class BatchImportResponse(BaseModel):
    imported_count: int
    cases: list[GoldenCase]


class HealthStatus(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    storage_backend: Literal["supabase", "sqlite"]
    langgraph_available: bool
    timestamp: str
