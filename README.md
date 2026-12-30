# evalgraph

Side-by-side LangGraph `v1` vs `v2` trajectory diff console, node-level invariant verifier, cost and latency delta analyzer, and deterministic CI/CD release gate (`SHIP` / `WARN` / `BLOCK`) with `JUnit XML`, GitHub PR Markdown, and CSV exports.

## Why evalgraph

Final-string unit tests miss behavioral regressions in multi-step LangGraph workflows:

1. **Hidden trajectory drift:** a candidate graph (`v2`) can return a plausible final response while skipping `verify_identity` or bypassing `hitl_gate` on a high-value refund.
2. **Cost and step loops:** a tighter RAG threshold or higher retry limit can double token bills and p95 latency while keeping pass rate flat.
3. **Deterministic release gating:** teams need a repeatable `v1` vs `v2` node-alignment diff that fails CI builds with escaped `JUnit XML` when mandatory safety nodes disappear.

## Core Features

- **Real LangGraph execution:** compiles parameterized `StateGraph` instances for baseline (`v1`) and candidate (`v2`/`vN`) configs and runs both over identical golden datasets.
- **Needleman-Wunsch node alignment:** scores `match = +2`, `mismatch = -1`, `gap = -2` to classify every step as `MATCH`, `SKIPPED_IN_V2`, `ADDED_IN_V2`, or `SUBSTITUTED`, computes trajectory similarity (`0..100%`), and pinpoints the first divergence index.
- **Hard invariant checks:** validates `required_nodes`, `forbidden_nodes`, `expected_outcome`, and `max_steps` per case.
- **Release gate engine:** outputs `BLOCK`, `WARN`, or `SHIP` with explicit rule triggers across invariant regressions, accuracy drop, cost delta, p95 latency delta, and trajectory similarity.
- **CI/CD exporters:** generates XML-escaped `junit.xml`, pipe-safe GitHub PR Markdown comments, and formula-safe CSV diff matrices.
- **Dual persistence parity:** stores versions, golden cases, and runs in Supabase PostgreSQL (`evalgraph_*` tables with RLS and `SECURITY INVOKER` rate limiting) or falls back locally to SQLite WAL.
- **Dark Diff-Engine Console UI:** Next.js 15 App Router console with split `v1` vs `v2` DAG visualization (`/`), candidate config builder (`/versions`), and golden dataset manager plus CI exporter (`/ci`).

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

## Environment Variables

Copy `.env.example` to `.env`. When `SUPABASE_URL` and `SUPABASE_ANON_KEY` are left empty, `evalgraph` runs offline against SQLite WAL (`./data/evalgraph.db`).

Apply [docs/supabase_schema.sql](docs/supabase_schema.sql) in PostgreSQL if you enable Supabase persistence.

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

## License

MIT. See [LICENSE](LICENSE).
