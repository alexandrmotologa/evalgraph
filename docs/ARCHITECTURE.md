# Architecture

`evalgraph` compares two configurations (`v1` baseline and `v2` candidate) of a stateful LangGraph agent across the same golden dataset. It produces deterministic node-level trajectory diffs, invariant audit results, cost and latency deltas, and CI-ready release gates.

## High-Level Data Flow

1. The Next.js App Router console (`src/app/`) sends REST requests to `/api/*`.
2. The FastAPI engine (`evalgraph/server.py`, deployed via `api/index.py` on Vercel) validates input payloads with Pydantic v2 and enforces rate limits.
3. `evalgraph/graph_runner.py` compiles two real LangGraph `StateGraph` instances from the selected baseline and candidate configurations and executes each golden case sequentially against both graphs.
4. Every node transition records its ordered node name, deterministic latency estimate, token counts, model-tier cost, routing decision, and state patch.
5. `evalgraph/aligner.py` aligns the resulting node sequences using Needleman-Wunsch dynamic programming (`match = +2`, `mismatch = -1`, `gap = -2`) and identifies the first divergence index.
6. `evalgraph/gate.py` checks hard invariants (`required_nodes`, `forbidden_nodes`, `expected_terminal_outcome`, `max_steps`) and compares aggregate metrics against configurable thresholds to compute `SHIP`, `WARN`, or `BLOCK`.
7. `evalgraph/exporters.py` renders XML-escaped JUnit XML, GitHub PR Markdown comments, and CSV diff matrices.
8. `evalgraph/storage.py` persists versions, golden cases, and runs to Supabase PostgreSQL via `SUPABASE_ANON_KEY` (with RLS) when configured, or falls back transparently to a local SQLite WAL database.

## LangGraph Agent Topology

The executable graph models a customer-support and refund-triage workflow with conditional safety routing:

```text
triage
  ├── (require_identity_verification & sensitive ticket) ──> verify_identity ──> policy_rag
  └── (otherwise) ─────────────────────────────────────────> policy_rag
                                                                 │
                                        ┌────────────────────────┴────────────────────────┐
                                        v                                                 v
                          (rag_score < rag_min_score                        (enable_policy_double_check)
                           & retries < max_retries)                                       │
                                        │                                                 v
                                        v                                       policy_double_check
                                  rewrite_query                                           │
                                  (loops back to                                          │
                                   policy_rag)                                            │
                                                                                          v
                                        ┌────────────────────────┬────────────────────────┴────────────────┐
                                        v                        v                                         v
                                  fraud_review              hitl_gate                               auto_execute
                                  (severe risk,          (amount >= threshold,                     (policy passed,
                                   unverified)            high risk, dispute)                       below gate)
                                        │                        │                                         │
                                        v                        v                                         │
                                  manual_queue             manual_queue                                    │
                                        │                        │                                         │
                                        └────────────────────────┴─────────────────────> respond <─────────┘
```

Changing configuration fields (`refund_hitl_threshold_cents`, `require_identity_verification`, `rag_min_score`, `max_retries`, `model_tier`, `enable_policy_double_check`, `auto_escalate_disputes`) alters actual conditional edges inside the compiled LangGraph graph rather than returning canned trajectories.

## Persistence Parity

| Table | Purpose | Primary Key |
| --- | --- | --- |
| `evalgraph_versions` | Preset and custom graph configuration snapshots | `version_id` |
| `evalgraph_cases` | Golden regression test cases with node invariants | `case_id` |
| `evalgraph_runs` | Completed `v1` vs `v2` diff runs, metrics, and JUnit XML | `run_id` |
| `evalgraph_rate_limits` | Sliding-window request counters scoped by bucket key | `bucket_key` |

All tables isolate rows by `workspace_id` and enforce bounded queries (pagination limits on history endpoints, capped batch imports at 500 KB and 50 cases).
