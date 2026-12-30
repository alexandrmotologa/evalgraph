# Alignment and Release Gates

## Needleman-Wunsch Trajectory Alignment

Given baseline node sequence $A = [a_1, \dots, a_m]$ and candidate sequence $B = [b_1, \dots, b_n]$:

- Match score (`a_i == b_j`): `+2`
- Mismatch score (`a_i != b_j`): `-1`
- Gap penalty (skip or insert): `-2`

Traceback uses deterministic tie-breaking:

1. Diagonal match (`MATCH`) when `a_i == b_j` and score matches.
2. Diagonal mismatch (`SUBSTITUTED`) when `a_i != b_j` and score matches.
3. Up move (`SKIPPED_IN_V2`) representing a node executed in `v1` and omitted in `v2`.
4. Left move (`ADDED_IN_V2`) representing a node introduced in `v2`.

### Derived Metrics

- **Raw Alignment Score**: optimal DP score at cell `(m, n)`.
- **Trajectory Similarity (%)**: `100.0 * matched_steps / len(aligned_steps)` (returns `100.0` when both sequences are empty).
- **First Divergence Index**: zero-based index of the first aligned step where `operation != "MATCH"`, or `null` when both trajectories match exactly.

## Hard Invariant Checks

Each golden case declares deterministic invariants evaluated independently on `v1` and `v2`:

- `required_nodes`: every node listed must appear at least once in the execution path.
- `forbidden_nodes`: no node listed may appear in the execution path.
- `expected_outcome`: final `terminal_outcome` string must match.
- `max_steps`: total visited nodes must not exceed `max_steps`.

A case records an **invariant regression** when `v2` violates a `required_nodes`, `forbidden_nodes`, `expected_outcome`, or `max_steps` rule that `v1` passed (or introduces a new forbidden node hit).

## Deterministic Release Gate Rules

Default suite thresholds (overridable per run within safe bounds):

- `max_accuracy_drop_pct`: `-5.0`
- `max_cost_increase_pct`: `+20.0`
- `max_p95_latency_increase_pct`: `+25.0`
- `min_trajectory_similarity_pct`: `80.0`

Verdict precedence:

1. **`BLOCK`** if `invariant_regressions > 0`, `new_forbidden_node_hits > 0`, or `accuracy_delta_pct < max_accuracy_drop_pct`.
2. **`WARN`** if not blocked and (`cost_delta_pct > max_cost_increase_pct`, `p95_latency_delta_pct > max_p95_latency_increase_pct`, or `avg_trajectory_similarity_pct < min_trajectory_similarity_pct`).
3. **`SHIP`** when all invariant, quality, cost, latency, and similarity gates pass.

## Export Safety

- **JUnit XML**: all attributes, test names, node identifiers, and failure bodies are escaped with `xml.sax.saxutils.escape` and `quoteattr`.
- **GitHub PR Markdown**: table cells neutralize pipe characters (`|`) and newlines so custom case titles cannot break Markdown formatting.
- **CSV Matrix**: rendered with Python's standard `csv` writer and neutralizes leading formula characters (`=`, `+`, `-`, `@`) on text fields.
