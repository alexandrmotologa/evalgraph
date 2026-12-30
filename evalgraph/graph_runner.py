"""Parameterized LangGraph StateGraph executor for baseline and candidate versions."""

from __future__ import annotations

import hashlib
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from evalgraph.config import MODEL_TIERS
from evalgraph.models import (
    CaseInput,
    GoldenCase,
    GraphExecution,
    GraphVersion,
    GraphVersionConfig,
    NodeTrace,
    TerminalOutcome,
)

SENSITIVE_INTENTS = frozenset({"refund", "damaged_refund", "dispute", "account_change"})


class AgentState(TypedDict, total=False):
    ticket_id: str
    intent: str
    amount_cents: int
    identity_token_present: bool
    account_age_days: int
    prior_chargebacks: int
    doc_complexity: float
    customer_note: str
    risk_score: float
    identity_verified: bool
    identity_checked: bool
    rag_score: float
    retries: int
    policy_double_checked: bool
    policy_matched: bool
    hitl_required: bool
    fraud_flagged: bool
    auto_executed: bool
    escalated_to_queue: bool
    terminal_outcome: TerminalOutcome
    resolution_note: str
    path: list[str]
    traces: list[dict[str, Any]]


def _det_jitter(seed_text: str, span: float) -> float:
    """Deterministic offset in [0.0, span] derived from SHA-256."""
    digest = hashlib.sha256(seed_text.encode("utf-8")).digest()
    ratio = int.from_bytes(digest[:4], "big") / float(0xFFFFFFFF)
    return round(ratio * span, 4)


def _record_node(
    state: AgentState,
    config: GraphVersionConfig,
    node_name: str,
    base_latency_ms: float,
    tokens_in: int,
    tokens_out: int,
    decision: str,
    patch: dict[str, Any],
) -> dict[str, Any]:
    pricing = MODEL_TIERS[config.model_tier]
    jitter_ms = _det_jitter(f"{state['ticket_id']}:{node_name}:{config.model_tier}", 28.0)
    duration_ms = round(base_latency_ms * pricing.latency_multiplier + jitter_ms, 1)
    cost_usd = round(
        (tokens_in / 1000.0) * pricing.input_per_1k_usd
        + (tokens_out / 1000.0) * pricing.output_per_1k_usd,
        6,
    )
    path = list(state.get("path", []))
    path.append(node_name)
    traces = list(state.get("traces", []))
    traces.append(
        NodeTrace(
            node=node_name,
            step_index=len(traces),
            duration_ms=duration_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            decision=decision,
            state_patch=patch,
        ).model_dump()
    )
    updated: dict[str, Any] = dict(patch)
    updated["path"] = path
    updated["traces"] = traces
    return updated


def _compute_risk_score(case_input: CaseInput) -> float:
    score = 0.08
    if case_input.amount_cents >= 5000:
        score += 0.18
    if case_input.amount_cents >= 15000:
        score += 0.22
    if case_input.amount_cents >= 40000:
        score += 0.16
    if case_input.intent in {"damaged_refund", "dispute"}:
        score += 0.18
    if case_input.intent == "account_change":
        score += 0.12
    if not case_input.identity_token_present:
        score += 0.24
    if case_input.account_age_days < 30:
        score += 0.16
    score += min(0.28, case_input.prior_chargebacks * 0.14)
    return round(min(0.99, score), 3)


def _needs_identity_check(state: AgentState, config: GraphVersionConfig) -> bool:
    if not config.require_identity_verification:
        return False
    return (
        state["intent"] in SENSITIVE_INTENTS
        or state["amount_cents"] >= 5000
        or not state["identity_token_present"]
    )


def _base_rag_score(state: AgentState) -> float:
    # Deterministic retrieval score lowered by doc_complexity and boosted by retries.
    raw = 0.90 - (state["doc_complexity"] * 0.34)
    penalty = _det_jitter(f"{state['ticket_id']}:rag", 0.06)
    boost = state.get("retries", 0) * 0.14
    return round(max(0.25, min(0.99, raw - penalty + boost)), 3)


def build_agent_graph(config: GraphVersionConfig):
    """Compile a real LangGraph StateGraph configured by GraphVersionConfig."""

    def triage_node(state: AgentState) -> dict[str, Any]:
        case_input = CaseInput(
            ticket_id=state["ticket_id"],
            intent=state["intent"],  # type: ignore[arg-type]
            amount_cents=state["amount_cents"],
            identity_token_present=state["identity_token_present"],
            account_age_days=state["account_age_days"],
            prior_chargebacks=state["prior_chargebacks"],
            doc_complexity=state["doc_complexity"],
            customer_note=state["customer_note"],
        )
        risk = _compute_risk_score(case_input)
        decision = f"intent={case_input.intent}, risk={risk:.2f}"
        return _record_node(
            state,
            config,
            "triage",
            base_latency_ms=82.0,
            tokens_in=320,
            tokens_out=95,
            decision=decision,
            patch={"risk_score": risk, "retries": 0},
        )

    def route_after_triage(state: AgentState) -> str:
        return "verify_identity" if _needs_identity_check(state, config) else "policy_rag"

    def verify_identity_node(state: AgentState) -> dict[str, Any]:
        verified = bool(state["identity_token_present"]) and state["account_age_days"] >= 3
        decision = "identity_verified" if verified else "identity_missing_or_new"
        return _record_node(
            state,
            config,
            "verify_identity",
            base_latency_ms=110.0,
            tokens_in=260,
            tokens_out=64,
            decision=decision,
            patch={"identity_checked": True, "identity_verified": verified},
        )

    def policy_rag_node(state: AgentState) -> dict[str, Any]:
        rag_score = _base_rag_score(state)
        matched = rag_score >= config.rag_min_score
        decision = f"rag_score={rag_score:.3f} (min={config.rag_min_score:.2f})"
        return _record_node(
            state,
            config,
            "policy_rag",
            base_latency_ms=145.0,
            tokens_in=680 + state.get("retries", 0) * 140,
            tokens_out=130,
            decision=decision,
            patch={"rag_score": rag_score, "policy_matched": matched},
        )

    def _select_resolution_branch(state: AgentState) -> str:
        risk = float(state.get("risk_score", 0.0))
        amount = int(state.get("amount_cents", 0))
        intent = state["intent"]
        identity_verified = bool(state.get("identity_verified", False))
        identity_checked = bool(state.get("identity_checked", False))

        # Severe fraud indicators trigger dedicated fraud review when identity isn't verified.
        if risk >= 0.85 and (not identity_verified):
            return "fraud_review"
        # Disputes route to HITL when auto-escalation is enabled.
        if intent == "dispute" and config.auto_escalate_disputes:
            return "hitl_gate"
        # High-value refunds or high risk or failed verification require HITL approval.
        if (
            amount >= config.refund_hitl_threshold_cents
            and intent in {"refund", "damaged_refund", "dispute", "billing_error"}
        ):
            return "hitl_gate"
        if risk >= 0.72:
            return "hitl_gate"
        if identity_checked and not identity_verified and intent in SENSITIVE_INTENTS:
            return "hitl_gate"
        return "auto_execute"

    def route_after_rag(state: AgentState) -> str:
        retries = int(state.get("retries", 0))
        rag_score = float(state.get("rag_score", 0.0))
        if rag_score < config.rag_min_score and retries < config.max_retries:
            return "rewrite_query"
        if config.enable_policy_double_check:
            return "policy_double_check"
        return _select_resolution_branch(state)

    def rewrite_query_node(state: AgentState) -> dict[str, Any]:
        next_retries = int(state.get("retries", 0)) + 1
        decision = f"retry_{next_retries}_for_higher_rag_recall"
        return _record_node(
            state,
            config,
            "rewrite_query",
            base_latency_ms=128.0,
            tokens_in=440,
            tokens_out=118,
            decision=decision,
            patch={"retries": next_retries},
        )

    def policy_double_check_node(state: AgentState) -> dict[str, Any]:
        rag_score = float(state.get("rag_score", 0.0))
        decision = f"secondary_compliance_ok (rag={rag_score:.3f})"
        return _record_node(
            state,
            config,
            "policy_double_check",
            base_latency_ms=116.0,
            tokens_in=510,
            tokens_out=110,
            decision=decision,
            patch={"policy_double_checked": True},
        )

    def fraud_review_node(state: AgentState) -> dict[str, Any]:
        decision = f"fraud_hold_triggered (risk={state.get('risk_score', 0.0):.2f})"
        return _record_node(
            state,
            config,
            "fraud_review",
            base_latency_ms=138.0,
            tokens_in=410,
            tokens_out=105,
            decision=decision,
            patch={"fraud_flagged": True, "hitl_required": True, "auto_executed": False},
        )

    def hitl_gate_node(state: AgentState) -> dict[str, Any]:
        reason = "dispute_policy" if state["intent"] == "dispute" else "threshold_or_risk_gate"
        return _record_node(
            state,
            config,
            "hitl_gate",
            base_latency_ms=94.0,
            tokens_in=290,
            tokens_out=76,
            decision=f"human_approval_required ({reason})",
            patch={"hitl_required": True, "auto_executed": False},
        )

    def auto_execute_node(state: AgentState) -> dict[str, Any]:
        return _record_node(
            state,
            config,
            "auto_execute",
            base_latency_ms=98.0,
            tokens_in=340,
            tokens_out=112,
            decision="executed_without_human_gate",
            patch={"auto_executed": True, "hitl_required": False},
        )

    def manual_queue_node(state: AgentState) -> dict[str, Any]:
        if state.get("fraud_flagged"):
            outcome: TerminalOutcome = "FRAUD_HOLD"
            queue = "fraud_ops"
        elif state["intent"] == "dispute":
            outcome = "DISPUTE_QUEUE"
            queue = "dispute_specialists"
        else:
            outcome = "HITL_ESCALATED"
            queue = "tier2_approvals"
        return _record_node(
            state,
            config,
            "manual_queue",
            base_latency_ms=64.0,
            tokens_in=210,
            tokens_out=58,
            decision=f"enqueued:{queue}",
            patch={"escalated_to_queue": True, "terminal_outcome": outcome},
        )

    def respond_node(state: AgentState) -> dict[str, Any]:
        outcome: TerminalOutcome = state.get("terminal_outcome", "AUTO_RESOLVED")
        if outcome == "AUTO_RESOLVED":
            note = f"Ticket {state['ticket_id']} resolved automatically."
        elif outcome == "FRAUD_HOLD":
            note = f"Ticket {state['ticket_id']} held for fraud investigation."
        elif outcome == "DISPUTE_QUEUE":
            note = f"Ticket {state['ticket_id']} routed to dispute specialists."
        else:
            note = f"Ticket {state['ticket_id']} escalated for human approval."
        return _record_node(
            state,
            config,
            "respond",
            base_latency_ms=76.0,
            tokens_in=360,
            tokens_out=145,
            decision=f"terminal={outcome}",
            patch={"terminal_outcome": outcome, "resolution_note": note},
        )

    builder = StateGraph(AgentState)
    builder.add_node("triage", triage_node)
    builder.add_node("verify_identity", verify_identity_node)
    builder.add_node("policy_rag", policy_rag_node)
    builder.add_node("rewrite_query", rewrite_query_node)
    builder.add_node("policy_double_check", policy_double_check_node)
    builder.add_node("fraud_review", fraud_review_node)
    builder.add_node("hitl_gate", hitl_gate_node)
    builder.add_node("auto_execute", auto_execute_node)
    builder.add_node("manual_queue", manual_queue_node)
    builder.add_node("respond", respond_node)

    builder.add_edge(START, "triage")
    builder.add_conditional_edges(
        "triage",
        route_after_triage,
        {"verify_identity": "verify_identity", "policy_rag": "policy_rag"},
    )
    builder.add_edge("verify_identity", "policy_rag")
    builder.add_conditional_edges(
        "policy_rag",
        route_after_rag,
        {
            "rewrite_query": "rewrite_query",
            "policy_double_check": "policy_double_check",
            "fraud_review": "fraud_review",
            "hitl_gate": "hitl_gate",
            "auto_execute": "auto_execute",
        },
    )
    builder.add_edge("rewrite_query", "policy_rag")
    builder.add_conditional_edges(
        "policy_double_check",
        _select_resolution_branch,
        {
            "fraud_review": "fraud_review",
            "hitl_gate": "hitl_gate",
            "auto_execute": "auto_execute",
        },
    )
    builder.add_edge("fraud_review", "manual_queue")
    builder.add_edge("hitl_gate", "manual_queue")
    builder.add_edge("manual_queue", "respond")
    builder.add_edge("auto_execute", "respond")
    builder.add_edge("respond", END)

    return builder.compile()


def execute_graph_case(
    version: GraphVersion,
    case: GoldenCase,
    compiled_graph: Any | None = None,
) -> GraphExecution:
    """Execute one golden case on a compiled LangGraph version."""
    compiled = compiled_graph if compiled_graph is not None else build_agent_graph(version.config)
    initial_state: AgentState = {
        "ticket_id": case.input.ticket_id,
        "intent": case.input.intent,
        "amount_cents": case.input.amount_cents,
        "identity_token_present": case.input.identity_token_present,
        "account_age_days": case.input.account_age_days,
        "prior_chargebacks": case.input.prior_chargebacks,
        "doc_complexity": case.input.doc_complexity,
        "customer_note": case.input.customer_note,
        "identity_checked": False,
        "identity_verified": False,
        "policy_double_checked": False,
        "hitl_required": False,
        "fraud_flagged": False,
        "auto_executed": False,
        "escalated_to_queue": False,
        "retries": 0,
        "path": [],
        "traces": [],
    }
    final = compiled.invoke(initial_state, config={"recursion_limit": 40})
    traces = [NodeTrace.model_validate(item) for item in final.get("traces", [])]
    path = list(final.get("path", []))
    total_cost = round(sum(t.cost_usd for t in traces), 6)
    total_latency = round(sum(t.duration_ms for t in traces), 1)
    total_tokens = sum(t.tokens_in + t.tokens_out for t in traces)
    outcome: TerminalOutcome = final.get("terminal_outcome", "AUTO_RESOLVED")

    snapshot_keys = (
        "intent",
        "risk_score",
        "identity_checked",
        "identity_verified",
        "rag_score",
        "retries",
        "policy_double_checked",
        "policy_matched",
        "hitl_required",
        "fraud_flagged",
        "auto_executed",
        "escalated_to_queue",
        "terminal_outcome",
    )
    final_snapshot = {k: final.get(k) for k in snapshot_keys if k in final}

    return GraphExecution(
        version_id=version.version_id,
        path=path,
        traces=traces,
        final_state=final_snapshot,
        terminal_outcome=outcome,
        total_cost_usd=total_cost,
        total_latency_ms=total_latency,
        total_tokens=total_tokens,
        step_count=len(path),
    )
