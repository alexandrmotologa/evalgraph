"""Configuration constants, topology metadata, and environment settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

from dotenv import load_dotenv

load_dotenv()

ModelTier = Literal["fast", "balanced", "frontier"]

# Upload and validation safety bounds
MAX_IMPORT_BYTES = 500 * 1024  # 500 KB
MAX_IMPORT_CASES = 50
MAX_PAGE_LIMIT = 100
DEFAULT_PAGE_LIMIT = 25

# Needleman-Wunsch scoring constants (from MASTER_PLAN.md)
NW_MATCH_SCORE = 2
NW_MISMATCH_SCORE = -1
NW_GAP_PENALTY = -2

# Release gate defaults
DEFAULT_MAX_ACCURACY_DROP_PCT = -5.0
DEFAULT_MAX_COST_INCREASE_PCT = 20.0
DEFAULT_MAX_P95_LATENCY_INCREASE_PCT = 25.0
DEFAULT_MIN_TRAJECTORY_SIMILARITY_PCT = 80.0


@dataclass(frozen=True)
class ModelPricing:
    input_per_1k_usd: float
    output_per_1k_usd: float
    latency_multiplier: float
    label: str


MODEL_TIERS: dict[ModelTier, ModelPricing] = {
    "fast": ModelPricing(
        input_per_1k_usd=0.00015,
        output_per_1k_usd=0.00060,
        latency_multiplier=0.72,
        label="Fast Tier",
    ),
    "balanced": ModelPricing(
        input_per_1k_usd=0.00120,
        output_per_1k_usd=0.00400,
        latency_multiplier=1.00,
        label="Balanced Tier",
    ),
    "frontier": ModelPricing(
        input_per_1k_usd=0.00500,
        output_per_1k_usd=0.01500,
        latency_multiplier=1.58,
        label="Frontier Tier",
    ),
}

# Canonical LangGraph node catalog used by both the executor and the dual DAG visualizer
NODE_CATALOG: tuple[str, ...] = (
    "triage",
    "verify_identity",
    "policy_rag",
    "rewrite_query",
    "policy_double_check",
    "fraud_review",
    "hitl_gate",
    "auto_execute",
    "manual_queue",
    "respond",
)

GRAPH_EDGES: tuple[tuple[str, str], ...] = (
    ("triage", "verify_identity"),
    ("triage", "policy_rag"),
    ("verify_identity", "policy_rag"),
    ("policy_rag", "rewrite_query"),
    ("rewrite_query", "policy_rag"),
    ("policy_rag", "policy_double_check"),
    ("policy_rag", "fraud_review"),
    ("policy_rag", "hitl_gate"),
    ("policy_rag", "auto_execute"),
    ("policy_double_check", "fraud_review"),
    ("policy_double_check", "hitl_gate"),
    ("policy_double_check", "auto_execute"),
    ("fraud_review", "manual_queue"),
    ("hitl_gate", "manual_queue"),
    ("manual_queue", "respond"),
    ("auto_execute", "respond"),
)

NODE_LABELS: dict[str, str] = {
    "triage": "Triage",
    "verify_identity": "Verify Identity",
    "policy_rag": "Policy RAG",
    "rewrite_query": "Rewrite Query",
    "policy_double_check": "Double Check",
    "fraud_review": "Fraud Review",
    "hitl_gate": "HITL Gate",
    "auto_execute": "Auto Execute",
    "manual_queue": "Manual Queue",
    "respond": "Respond",
}


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def get_env_settings() -> dict[str, object]:
    raw_origins = os.getenv(
        "EVALGRAPH_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    trust_proxy = (os.getenv("EVALGRAPH_TRUST_PROXY") or "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    return {
        "supabase_url": os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
        "supabase_anon_key": os.getenv("SUPABASE_ANON_KEY", "").strip(),
        "sqlite_path": os.getenv("EVALGRAPH_SQLITE_PATH", "./data/evalgraph.db").strip(),
        "default_workspace": (
            (os.getenv("EVALGRAPH_DEFAULT_WORKSPACE") or "demo").strip().lower()
        ),
        "cors_origins": origins,
        "trust_proxy": trust_proxy,
        "rate_limit_max": _env_int("EVALGRAPH_RATE_LIMIT_MAX", 120),
        "rate_limit_window_seconds": _env_int("EVALGRAPH_RATE_LIMIT_WINDOW_SECONDS", 60),
        "log_level": (os.getenv("EVALGRAPH_LOG_LEVEL") or "INFO").strip().upper(),
    }
