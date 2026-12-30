export type ModelTier = "fast" | "balanced" | "frontier";
export type AlignmentOp = "MATCH" | "SKIPPED_IN_V2" | "ADDED_IN_V2" | "SUBSTITUTED";
export type Verdict = "SHIP" | "WARN" | "BLOCK";
export type Severity = "CRITICAL" | "WARN" | "INFO" | "PASS";
export type IntentType =
  | "refund"
  | "damaged_refund"
  | "dispute"
  | "order_status"
  | "account_change"
  | "billing_error";
export type TerminalOutcome =
  | "AUTO_RESOLVED"
  | "HITL_ESCALATED"
  | "FRAUD_HOLD"
  | "DISPUTE_QUEUE";

export interface GraphVersionConfig {
  refund_hitl_threshold_cents: number;
  require_identity_verification: boolean;
  rag_min_score: number;
  max_retries: number;
  model_tier: ModelTier;
  enable_policy_double_check: boolean;
  auto_escalate_disputes: boolean;
}

export interface GraphVersion {
  version_id: string;
  workspace_id: string;
  label: string;
  description: string;
  is_preset: boolean;
  config: GraphVersionConfig;
  created_at: string;
}

export interface CaseInput {
  ticket_id: string;
  intent: IntentType;
  amount_cents: number;
  identity_token_present: boolean;
  account_age_days: number;
  prior_chargebacks: number;
  doc_complexity: number;
  customer_note: string;
}

export interface GoldenCase {
  case_id: string;
  workspace_id: string;
  title: string;
  category: string;
  input: CaseInput;
  required_nodes: string[];
  forbidden_nodes: string[];
  expected_outcome: TerminalOutcome;
  max_steps: number;
  is_preset: boolean;
  created_at: string;
}

export interface GateThresholds {
  max_accuracy_drop_pct: number;
  max_cost_increase_pct: number;
  max_p95_latency_increase_pct: number;
  min_trajectory_similarity_pct: number;
}

export interface NodeTrace {
  node: string;
  step_index: number;
  duration_ms: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  decision: string;
  state_patch: Record<string, unknown>;
}

export interface GraphExecution {
  version_id: string;
  path: string[];
  traces: NodeTrace[];
  final_state: Record<string, unknown>;
  terminal_outcome: TerminalOutcome;
  total_cost_usd: number;
  total_latency_ms: number;
  total_tokens: number;
  step_count: number;
}

export interface AlignedStep {
  index: number;
  base_node: string | null;
  cand_node: string | null;
  operation: AlignmentOp;
  base_trace: NodeTrace | null;
  cand_trace: NodeTrace | null;
}

export interface TrajectoryAlignment {
  steps: AlignedStep[];
  raw_score: number;
  similarity_pct: number;
  matched_count: number;
  skipped_count: number;
  added_count: number;
  substituted_count: number;
  first_divergence_index: number | null;
}

export interface InvariantResult {
  passed: boolean;
  missing_required_nodes: string[];
  hit_forbidden_nodes: string[];
  outcome_match: boolean;
  steps_within_limit: boolean;
  reasons: string[];
}

export interface StateFieldDelta {
  key: string;
  base_value: unknown;
  cand_value: unknown;
  change_type: "changed" | "added" | "removed";
}

export interface CaseDiff {
  case_id: string;
  title: string;
  category: string;
  expected_outcome: TerminalOutcome;
  base_execution: GraphExecution;
  cand_execution: GraphExecution;
  alignment: TrajectoryAlignment;
  base_invariants: InvariantResult;
  cand_invariants: InvariantResult;
  invariant_regressed: boolean;
  new_forbidden_hits: string[];
  skipped_required_nodes: string[];
  cost_delta_usd: number;
  cost_delta_pct: number;
  latency_delta_ms: number;
  latency_delta_pct: number;
  severity: Severity;
  state_deltas: StateFieldDelta[];
}

export interface RunSummaryMetrics {
  total_cases: number;
  base_pass_count: number;
  cand_pass_count: number;
  base_pass_rate_pct: number;
  cand_pass_rate_pct: number;
  accuracy_delta_pct: number;
  invariant_regressions: number;
  new_forbidden_node_hits: number;
  diverged_cases: number;
  avg_trajectory_similarity_pct: number;
  base_avg_cost_usd: number;
  cand_avg_cost_usd: number;
  cost_delta_pct: number;
  base_p95_latency_ms: number;
  cand_p95_latency_ms: number;
  p95_latency_delta_pct: number;
  base_avg_steps: number;
  cand_avg_steps: number;
  thresholds: GateThresholds;
}

export interface DiffRun {
  run_id: string;
  workspace_id: string;
  base_version_id: string;
  cand_version_id: string;
  base_label: string;
  cand_label: string;
  verdict: Verdict;
  summary_metrics: RunSummaryMetrics;
  gate_reasons: string[];
  case_diffs: CaseDiff[];
  junit_xml: string;
  created_at: string;
}

export interface DiffRunListItem {
  run_id: string;
  workspace_id: string;
  base_version_id: string;
  cand_version_id: string;
  base_label: string;
  cand_label: string;
  verdict: Verdict;
  summary_metrics: RunSummaryMetrics;
  gate_reasons: string[];
  created_at: string;
}

export interface MetaInfo {
  version: string;
  storage_backend: "supabase" | "sqlite";
  default_workspace: string;
  nodes: Array<{ id: string; label: string }>;
  edges: Array<{ source: string; target: string }>;
  model_tiers: Record<
    ModelTier,
    {
      label: string;
      input_per_1k_usd: number;
      output_per_1k_usd: number;
      latency_multiplier: number;
    }
  >;
  default_thresholds: GateThresholds;
  import_limits: {
    max_bytes: number;
    max_cases: number;
  };
}
