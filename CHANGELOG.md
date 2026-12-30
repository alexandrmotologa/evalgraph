# Changelog

All notable changes to this project are documented in this file.
Format follows Keep a Changelog and Semantic Versioning.

## [0.1.0] - 2026-12-30

### Added
- Parameterized LangGraph state-machine executor (`evalgraph/graph_runner.py`) executing baseline and candidate graph configurations over identical golden cases.
- Needleman-Wunsch node-level trajectory aligner (`evalgraph/aligner.py`) with `MATCH`, `SKIPPED_IN_V2`, `ADDED_IN_V2`, and `SUBSTITUTED` operations, normalized similarity score, and first divergence index.
- Hard invariant evaluator and deterministic release gate (`evalgraph/gate.py`) producing `SHIP`, `WARN`, and `BLOCK` verdicts with cost, latency, accuracy, and similarity thresholds.
- XML-escaped JUnit XML, GitHub PR Markdown comment, and CSV matrix exporters (`evalgraph/exporters.py`).
- Supabase Postgres schema with `evalgraph_*` prefix, strict RLS policies, and `SECURITY INVOKER` rate-limit RPC, paired with local SQLite WAL fallback storage (`evalgraph/storage.py`).
- FastAPI REST API (`evalgraph/server.py`, `api/index.py`) with Pydantic v2 validation, bounded JSON batch imports, structured logging, security headers, rate limiting, and `/health` readiness endpoint.
- Next.js 15 dark diff-engine console UI with `/` dual side-by-side DAG diff view, `/versions` candidate config builder, and `/ci` golden dataset manager and CI export console.
- Automated `pytest`, `ruff`, TypeScript, ESLint, and Next.js build verification workflow.
- Hardened config parsing for empty numeric environment variables, proxy-safe rate-limit bucket resolution, atomic SQLite batch imports, `409 Conflict` mapping, and `base_label`/`cand_label` Supabase parity.
- Added SVG favicon (`src/app/icon.svg`), `robots.txt`, `sitemap.xml`, custom `404` page, OpenGraph/Twitter metadata, `Escape` dismissal for the mobile drawer, and PostCSS `8.5.35` override resolving all npm audit findings.
