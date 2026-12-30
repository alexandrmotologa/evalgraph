# `evalgraph`: Architecture, Engineering and Vercel Deployment Master Plan

> Side-by-Side LangGraph Trajectory Diff, Node-Level Regression Evaluator, Cost/Latency Delta Analyzer, and CI/CD Release Gate (`SHIP / BLOCK` + `JUnit XML`) built with Python 3.12, FastAPI, LangGraph, PostgreSQL, and Next.js.
> Target Positioning: Senior AI QA & Evaluation Engineer, LangGraph & Agentic Systems Architect, Full-Stack Python + Next.js Developer.
> Ecosystem Synergy: Evaluates **two versions of a stateful LangGraph agent (`v1` vs `v2`) node-by-node on the same golden dataset**, pinpointing the exact branching step where behavior diverged, maintaining `0%` overlap with model arenas, prompt optimizers, or persona chatbot simulators.

---

## 1. Executive Summary and Strategic Positioning

### 1.1 Real-World Engineering Problem
When teams ship an update to a LangGraph agent (tweaking a routing threshold, reordering a policy node, modifying a prompt, or swapping a model tier), final-text unit tests miss critical regressions:
1. **Hidden Trajectory Drift:** `v2` might return a plausible final string while silently *skipping* `verify_identity` or bypassing the `hitl_approval_gate` on high-value refunds.
2. **Cost & Step Explosions:** A small routing tweak adds 3 extra retry loops per ticket, doubling token bills and p95 latency even though answer accuracy looks flat.
3. **No Release Gate for Graphs:** Teams lack a deterministic **side-by-side node-level diff (`Graph v1` vs `Graph v2`)** that outputs a clear `SHIP` / `BLOCK` verdict and CI-ready `JUnit XML`.

### 1.2 Ecosystem Positioning Across Related Public Repositories (`0% Overlap`)

| Companion Project | Primary Responsibility | Clear Boundary vs `evalgraph` |
| --- | --- | --- |
| [evalarena](https://github.com/alexandrmotologa/evalarena) | Blind pairwise **model** tournament (Bradley-Terry ELO & Pareto frontier) | Compares *LLM models* on standalone outputs; does not diff two LangGraph workflow trajectories node-by-node |
| [evalpulse](https://github.com/alexandrmotologa/evalpulse) | Single-turn prompt CI/CD latency and schema regression studio | Evaluates individual prompt templates; does not align stateful multi-node execution graphs (`v1` vs `v2`) |
| [convosim](https://github.com/alexandrmotologa/convosim) | Multi-turn adversarial **chatbot** simulator with synthetic user personas | Tests external dialogue bots under adversarial pressure; does not run side-by-side internal graph version diffs |
| [promptevolve](https://github.com/alexandrmotologa/promptevolve) | Automated genetic prompt mutation optimizer | Mutates prompt strings; does not score graph-level trajectory alignment or emit node-divergence diffs |
| [promptledger](https://github.com/alexandrmotologa/promptledger) | Git-native prompt version control and canary router | Traffic routing/versioning for prompts; not a visual `Graph v1 vs v2` trajectory regression workbench |
| [graphops](https://github.com/alexandrmotologa/graphops) | Production LangGraph customer-support supervisor runtime | Single live support runtime; does not compare two competing graph versions across a golden regression suite |
| `evalgraph` (this project) | **Visual LangGraph `v1 vs v2` Trajectory Diff & Release Gate** aligning execution paths via Levenshtein/Needleman-Wunsch sequence alignment, flagging skipped guard nodes, computing exact cost/latency/policy deltas across a golden suite, and exporting CI/CD **`JUnit XML`** | Dedicated graph-version regression diff engine |

### 1.3 Portfolio and GitHub Positioning
- **GitHub Metadata Coupling (13 Topics across 4 Dimensions):**
  - *Primary Domain*: `llm-evaluation`, `langgraph`, `agent-testing`, `regression-testing`
  - *Protocols / Formats*: `junit-xml`, `json-schema`, `postgresql`, `yaml`
  - *Engineering Patterns*: `trajectory-diff`, `sequence-alignment`, `release-gate`, `ci-cd`
  - *Stack / Category*: `python`, `fastapi`, `nextjs`
- **90-Second Demo Hook:** Select **`v1 (Baseline)` vs `v2 (Candidate: Lowered Risk Gate)`** over the seeded 12-case golden dataset. Watch both LangGraph DAGs light up side-by-side: on case `#07 (High-Value Damaged Refund)`, `evalgraph` pinpoints the exact divergence step (**`v1: triage -> policy_rag -> hitl_gate`** vs **`v2: triage -> policy_rag -> auto_execute`**), flags **`CRITICAL: Skipped Mandatory Guard Node`**, flips the suite verdict to **`BLOCK RELEASE`**, and exports a ready-to-paste `JUnit XML` report and GitHub PR summary Markdown.

---

## 2. System Architecture

```text
+-----------------------------------------------------------------------+
|     Next.js Dual-Graph Trajectory Diff Console (src/app/)             |
|   Suite Release Verdict -> Split v1 vs v2 DAGs -> Node Diff Inspector |
+-----------------------------------------------------------------------+
                                   |
                         REST JSON (/api/*)
                                   v
+-----------------------------------------------------------------------+
|        Python 3.12 FastAPI + LangGraph Eval Engine (evalgraph/)       |
|                                                                       |
|  +-----------------------------+     +-----------------------------+  |
|  | Dual Version Graph Runner   |---->| Trajectory Sequence Aligner |  |
|  | - Executes Graph v1 & v2 on |     | - Needleman-Wunsch node     |  |
|  |   identical golden dataset  |     |   alignment (match/skip/    |  |
|  | - Captures path, state delta|     |   insert/diverge)           |  |
|  |   latency ms & token cost   |     | - Flags missing invariants  |  |
|  +-----------------------------+     +--------------+--------------+  |
|                                                     |                 |
|                                                     v                 |
|  +-----------------------------------------------------------------+  |
|  |             Deterministic Release Gate & CI Exporter            |  |
|  |  - Policy violation = 0 hard gate | Cost/Latency % ceilings     |  |
|  |  - Outputs Verdict (SHIP | WARN | BLOCK), JUnit XML, PR MD      |  |
|  +-----------------------------------------------------------------+  |
+-----------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|   Supabase Postgres (evalgraph_* suites, versions & diff runs)        |
|   + SQLite WAL local fallback when offline                            |
+-----------------------------------------------------------------------+
```

---

## 3. Algorithmic, Alignment and Release Gate Specifications

### 3.1 Node-Level Trajectory Alignment (Needleman-Wunsch)
For every golden test case $i$ producing node sequence $A = [a_1, \dots, a_m]$ on `v1` and $B = [b_1, \dots, b_n]$ on `v2`:
- Dynamic programming aligns `(A, B)` (`match = +2`, `mismatch = -1`, `gap = -2`) outputting exact operations per step:
  - `MATCH` (same node reached)
  - `SKIPPED_IN_V2` (node present in `v1` dropped in `v2`, e.g., `hitl_gate` or `verify_identity`!)
  - `ADDED_IN_V2` (extra node introduced, e.g., `rewrite_query` loop)
  - `SUBSTITUTED` (different branch taken at same decision point)
- Computes normalized **Trajectory Similarity (`0..100%`)** plus **First Divergence Index** so reviewers jump straight to the exact step that changed.

### 3.2 Hard Invariant & Release Gate Formula
Every golden dataset case defines deterministic assertions:
- `required_nodes: list[str]` (e.g., `["verify_identity", "hitl_gate"]`)
- `forbidden_nodes: list[str]` (e.g., `["auto_execute"]` when `amount_cents > 5000`)
- `expected_terminal_outcome: str`
- `max_steps: int`
Suite verdict rules:
- **`BLOCK`:** `invariant_regressions > 0` OR `accuracy_delta_pct < -5.0` OR `new_forbidden_node_hits > 0`.
- **`WARN`:** `cost_delta_pct > +20.0` OR `p95_latency_delta_pct > +25.0` OR `trajectory_similarity < 80%`.
- **`SHIP`:** zero invariant regressions and all configured quality/cost/latency gates pass.

### 3.3 Storage Schema (`evalgraph_*` & SQLite Fallback)
- `evalgraph_versions` (`version_id`, `workspace_id`, `label`, `description`, `config_json jsonb`, `created_at`)
- `evalgraph_cases` (`case_id`, `workspace_id`, `title`, `category`, `input_json jsonb`, `required_nodes jsonb`, `forbidden_nodes jsonb`, `expected_outcome`, `max_steps`)
- `evalgraph_runs` (`run_id`, `workspace_id`, `base_version_id`, `cand_version_id`, `verdict`, `summary_metrics jsonb`, `case_diffs jsonb`, `junit_xml`, `created_at`)
- `evalgraph_rate_limits` + RPC `evalgraph_consume_rate_limit`

### 3.4 Edge Cases & Security Guardrails
1. **Strict Config Schema Validation:** Users can create custom candidate configs (`v2/v3` thresholds, retry caps, `require_hitl`, `enable_identity_check`, `model_tier`) validated strictly by Pydantic bounds (never executing arbitrary user Python!).
2. **XML Escape Safety in JUnit Export:** All test names, node IDs, and failure messages pass through `xml.sax.saxutils.escape` preventing malformed XML or injection.
3. **Upload Bounds:** Custom JSON golden dataset imports capped at `500 KB` / `50` cases max per batch.
4. **Deterministic Parity:** Works 100% deterministically with reproducible cost/latency/trajectory models so CI regression tests never flake randomly.

---

## 4. Core Workflows and UI Routes

1. **`/` (Split `v1 vs v2` Trajectory Diff & Release Gate):**
   - Pick `Baseline` (`v1`) and `Candidate` (`v2 - Risky Auto-Approve`, `v2 - Extra Retry Loop`, `v2 - Optimized Fast Router`, or custom config) -> click **Run Regression Suite**.
   - Prominent **Release Gate Banner** (`BLOCK` / `WARN` / `SHIP`) with KPI deltas (`Pass Rate`, `Invariant Violations`, `Trajectory Similarity %`, `Avg Cost/Run`, `p95 Latency ms`).
   - Click any case in the diff matrix to inspect **Dual Side-by-Side DAGs** with aligned step badges (`MATCH`, `SKIPPED`, `ADDED`, `SUBSTITUTED`) and **State Delta JSON**.
2. **`/versions` (Candidate Config Builder & Policy Rules):**
   - Clone and edit graph version parameters (`refund_hitl_threshold_cents`, `require_identity_verification`, `rag_min_score`, `max_retries`, `model_tier`) and immediately compare against baseline.
3. **`/ci` (Golden Dataset Manager & `JUnit XML` / GitHub PR Export):**
   - Add/import custom golden cases with `required_nodes` / `forbidden_nodes`, inspect historical regression runs, and copy/download **`junit.xml`**, **GitHub PR Markdown comment**, or **CSV matrix**.

---

## 5. UX, Visual Design Identity and Technical Stack

### 5.1 Distinct Visual Identity (Dark Diff-Engine Release Console)
- **Genre & Palette:** *Git-Diff Inspired Dark Engineering UI* on Deep Carbon (`#0A0D12`), Panel Surface (`#12171F`), Elevated Diff Row (`#1A212D`), Hairline Rule (`#263040`), Light Ink (`#F1F5F9`), Muted Slate (`#8B9BB0`), Ship Emerald (`#10B981`), Added/Improved Cyan (`#06B6D4`), Warn Amber (`#F59E0B`), Block/Skipped Crimson (`#F43F5E`).
- **Typography:** `Space Grotesk` for verdict headers and section titles, `Inter` for case lists and controls, `JetBrains Mono` (`tabular-nums`) for aligned node sequences, deltas (`+18%`, `-2 nodes`), and `JUnit XML`.
- **Anti-Slop Floor:** Zero gradient text, zero decorative clutter, `white-space: nowrap; flex-shrink: 0` on all buttons/tabs/pills, WCAG 2.1 AA contrast, keyboard-accessible diff selector.
- **Distinct Home (`/`) Layout:** **Dual Parallel DAG Diff Pane (`v1` left | `v2` right)** coupled directly to an aligned step-by-step diff strip.

### 5.2 Stack & Vercel Deployment
- **Frontend:** Next.js 15+ (App Router), React 19, TypeScript, Tailwind CSS (`src/`).
- **Backend:** Python 3.12 FastAPI + LangGraph + Pydantic v2 + Supabase Postgres + SQLite WAL fallback (`evalgraph/`, `api/index.py`).
- **Vercel Hybrid Routing:** `vercel.json` + `next.config.ts` dev rewrite.

---

## 6. Directory Structure

```text
evalgraph/
├── api/
│   └── index.py                             # Vercel Python FastAPI ASGI entrypoint
├── evalgraph/
│   ├── __init__.py
│   ├── config.py                            # Gate defaults, pricing constants, bounds
│   ├── graph_runner.py                      # Parameterized LangGraph executor for v1/v2/vN configs
│   ├── aligner.py                           # Needleman-Wunsch trajectory aligner + first-divergence finder
│   ├── gate.py                              # Invariant evaluator + SHIP/WARN/BLOCK verdict engine
│   ├── exporters.py                         # Escaped JUnit XML, GitHub PR Markdown, CSV matrix
│   ├── storage.py                           # Supabase Postgres + SQLite WAL persistence
│   ├── seed.py                              # 4 preset graph versions + 12 realistic golden cases
│   └── server.py                            # FastAPI REST endpoints
├── src/
│   ├── app/                                 # /, /versions, /ci + globals.css + layout.tsx
│   ├── components/                          # VerdictBanner, DualDagDiff, AlignmentStrip, CaseMatrix, NavBar
│   └── lib/                                 # Typed API client, download helpers
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ALIGNMENT_AND_GATES.md
│   ├── supabase_schema.sql
│   └── images/
├── tests/                                   # pytest suite (aligner, invariants, gate, JUnit XML escape, API)
├── pyproject.toml
├── requirements.txt
├── package.json
├── next.config.ts
├── vercel.json
├── .env.example
├── LICENSE
├── README.md
└── MASTER_PLAN.md
```

---

## 7. Implementation and Verification Roadmap

1. **Phase 1: Ecosystem Audit, Docs & Public GitHub Repo**
   - Document `0%` overlap, create public GitHub repo (`About` + 12-14 topics), add `LICENSE`, `.env.example`, `docs/`, and initial `README.md`.
2. **Phase 2: Supabase Schema & SQLite WAL Parity**
   - Author `docs/supabase_schema.sql` (`evalgraph_*` tables, RLS, rate-limit RPC) + SQLite parity.
3. **Phase 3: Python Trajectory Aligner & Gate Engine (`evalgraph/`, `api/`, `tests/`)**
   - Build parameterized LangGraph runner, Needleman-Wunsch aligner, invariant checker, `SHIP/WARN/BLOCK` gate, XML-safe JUnit/PR exporters, and full `pytest` + `ruff` suite.
4. **Phase 4: Next.js Diff Console UI (`src/`)**
   - Build `/`, `/versions`, `/ci` with dual side-by-side DAGs, aligned step badges, custom version builder, golden case import, and CI exports.
5. **Phase 5: Automated QA, Vercel Live Deployment & Responsive/A11y Audit**
   - Verify `pytest`, `ruff`, `tsc --noEmit`, `eslint .`, `next build`, deploy to Vercel, test live regression diffs + XML export, and run 6-viewport Playwright + accessibility checks.
6. **Phase 6 (Deferred to Final Stage): Branding, Screenshots & Demo GIF**
   - Logo, live screenshots, and `docs/images/evalgraph_demo.gif` deferred until the final stage.
