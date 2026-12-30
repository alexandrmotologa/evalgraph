<p align="center">
  <img src="docs/images/logo.png?raw=true" alt="evalgraph Logo" width="130" style="border-radius: 24px;" />
</p>

<h1 align="center">evalgraph</h1>

<p align="center">
  <strong>Side-by-side LangGraph <code>v1 vs v2</code> trajectory diff console, invariant verifier, and deterministic CI/CD release gate</strong>
</p>

<p align="center">
  <a href="https://github.com/alexandrmotologa/evalgraph/actions/workflows/ci.yml"><img src="https://github.com/alexandrmotologa/evalgraph/actions/workflows/ci.yml/badge.svg" alt="CI Status" /></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Next.js-15%20App%20Router-0F172A?logo=nextdotjs&logoColor=white" alt="Next.js 15" />
  <img src="https://img.shields.io/badge/LangGraph-StateGraph-10B981" alt="LangGraph StateGraph" />
  <img src="https://img.shields.io/badge/License-MIT-slate" alt="MIT License" />
</p>

<p align="center">
  <a href="https://evalgraph-alpha.vercel.app"><img src="https://img.shields.io/badge/Live%20Diff%20Console-Open%20on%20Vercel-10B981?style=for-the-badge&logo=vercel&logoColor=white" alt="Open evalgraph on Vercel" /></a>
</p>

Final-string unit tests miss behavioral regressions in multi-step LangGraph workflows. A candidate update (`v2`) can return a plausible final message while silently skipping `verify_identity`, bypassing `hitl_gate` on a high-value refund, or adding retry loops that multiply token cost and p95 latency.

`evalgraph` executes both baseline (`v1`) and candidate (`v2`/`vN`) compiled LangGraph `StateGraph` instances over the same golden dataset, aligns node sequences via Needleman-Wunsch dynamic programming (`+2 / -1 / -2`), checks hard invariants (`required_nodes`, `forbidden_nodes`, `expected_outcome`, `max_steps`), produces a deterministic `SHIP`, `WARN`, or `BLOCK` release verdict, and exports XML-escaped `JUnit XML`, GitHub PR Markdown, and formula-safe CSV matrices.

## Live Demo Walkthrough

<p align="center">
  <img src="docs/images/evalgraph_demo.gif?raw=true" alt="evalgraph live trajectory diff and release gate walkthrough" width="960" />
</p>

## Interface Gallery

| BLOCK RELEASE (`v1.0` vs `v2.0 Lowered Risk Gate`) | Dual DAG Diff & Needleman-Wunsch Alignment Strip |
| :---: | :---: |
| ![evalgraph BLOCK RELEASE console](docs/images/evalgraph_diff_console.png?raw=true) | ![evalgraph dual DAG and alignment strip](docs/images/evalgraph_alignment_table.png?raw=true) |

| WARN RELEASE (`v2.1 Extra Retry Loop`) | SHIP RELEASE (`v2.2 Optimized Fast Router`) |
| :---: | :---: |
| ![evalgraph WARN RELEASE retry loop](docs/images/evalgraph_warn_verdict.png?raw=true) | ![evalgraph SHIP RELEASE optimized router](docs/images/evalgraph_ship_verdict.png?raw=true) |

| Candidate Config Builder (`/versions`) | Run History & Escaped JUnit XML Export (`/ci`) |
| :---: | :---: |
| ![evalgraph versions builder](docs/images/evalgraph_versions.png?raw=true) | ![evalgraph CI exports and JUnit XML](docs/images/evalgraph_ci_exports.png?raw=true) |

<p align="center">
  <img src="docs/images/evalgraph_mobile.png?raw=true" alt="evalgraph responsive mobile layout" width="320" />
</p>

## Core Capabilities

- **Real LangGraph execution:** compiles baseline and candidate `StateGraph` instances once per suite run and executes each golden case deterministically against both graphs.
- **Needleman-Wunsch node alignment:** scores `match = +2`, `mismatch = -1`, `gap = -2` with prefix-preserving tie-breaking to classify every step as `MATCH`, `SKIPPED_IN_V2`, `ADDED_IN_V2`, or `SUBSTITUTED`, and pinpoints the exact first divergence index.
- **Hard invariant checks:** validates `required_nodes`, `forbidden_nodes`, `expected_outcome`, and `max_steps` per case.
- **Deterministic release gate:** outputs `BLOCK`, `WARN`, or `SHIP` with explicit rule triggers across invariant regressions, accuracy drop, cost delta, p95 latency delta, and trajectory similarity. Configurable thresholds propagate consistently to both the suite banner and per-case severity badges.
- **Safe CI/CD exports:** generates XML-escaped `junit.xml`, pipe-safe GitHub PR Markdown comments, and formula-safe CSV matrices.
- **Dual persistence parity:** stores versions, golden cases, and run history in Supabase PostgreSQL (`evalgraph_*` tables with Row Level Security and a `SECURITY INVOKER` rate-limit RPC) or falls back transparently to local SQLite WAL.
- **Security and input bounds:** Pydantic v2 validation, atomic batch imports capped at `500 KB` / `50` cases, proxy-aware rate limiting (`EVALGRAPH_TRUST_PROXY`), `409 Conflict` handling, structured JSON logging, security headers, and React ErrorBoundary.

## Ecosystem Positioning

`evalgraph` focuses strictly on comparing two versions of a stateful LangGraph DAG across a golden dataset:

| Repository | Responsibility |
| --- | --- |
| [evalarena](https://github.com/alexandrmotologa/evalarena) | Blind pairwise model tournament (Bradley-Terry ELO and Pareto frontier) |
| [evalpulse](https://github.com/alexandrmotologa/evalpulse) | Single-turn prompt CI/CD latency and schema regression studio |
| [convosim](https://github.com/alexandrmotologa/convosim) | Multi-turn adversarial chatbot simulator with synthetic user personas |
| [promptevolve](https://github.com/alexandrmotologa/promptevolve) | Evolutionary prompt compiler and few-shot optimizer |
| [promptledger](https://github.com/alexandrmotologa/promptledger) | Git-native prompt version control and canary traffic router |
| [graphops](https://github.com/alexandrmotologa/graphops) | Production LangGraph customer-support supervisor runtime |
| [flowbench](https://github.com/alexandrmotologa/flowbench) | Multi-node GenAI workflow model-mix Pareto optimizer |
| [agentdiff](https://github.com/alexandrmotologa/agentdiff) | Comparative benchmarking for AI coding agents in Git worktrees |
| [tracereplay](https://github.com/alexandrmotologa/tracereplay) | Local-first flight recorder and time-travel debugger for single traces |

## Quick Start

### 1. Python backend (FastAPI + LangGraph)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn evalgraph.server:app --reload --port 8000
```

### 2. Next.js console

```bash
npm install
npm run dev
```

Open `http://localhost:3000`. Next.js proxies `/api/*` requests to `http://127.0.0.1:8000` during local development.

## Environment Variables and Rollback

Copy `.env.example` to `.env`. When `SUPABASE_URL` and `SUPABASE_ANON_KEY` are left empty, `evalgraph` runs offline against SQLite WAL (`./data/evalgraph.db`).

- To enable Supabase PostgreSQL persistence, apply [docs/supabase_schema.sql](docs/supabase_schema.sql) and set `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
- Set `EVALGRAPH_TRUST_PROXY=1` only when deployed behind a reverse proxy that appends `X-Forwarded-For` (such as Vercel).
- To roll back a local run or schema change cleanly: revert to the previous Git commit and delete the local `./data/evalgraph.db` file if you need to re-seed presets, or promote a previous production deployment on Vercel.

## Verification

```bash
ruff check evalgraph api tests
pytest -q
npx tsc --noEmit
npm run lint
npm run build
```

## Documentation

- [docs/INDEX.md](docs/INDEX.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/ALIGNMENT_AND_GATES.md](docs/ALIGNMENT_AND_GATES.md)
- [docs/supabase_schema.sql](docs/supabase_schema.sql)
- [CHANGELOG.md](CHANGELOG.md)

## License

MIT. See [LICENSE](LICENSE).
