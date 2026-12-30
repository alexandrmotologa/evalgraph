"use client";

import type { CaseDiff } from "@/lib/types";

interface DualDagDiffProps {
  caseDiff: CaseDiff;
  baseLabel: string;
  candLabel: string;
}

interface DagNodePos {
  id: string;
  label: string;
  x: number;
  y: number;
}

const DAG_NODES: DagNodePos[] = [
  { id: "triage", label: "triage", x: 185, y: 34 },
  { id: "verify_identity", label: "verify_identity", x: 86, y: 102 },
  { id: "policy_rag", label: "policy_rag", x: 185, y: 170 },
  { id: "rewrite_query", label: "rewrite_query", x: 312, y: 170 },
  { id: "policy_double_check", label: "double_check", x: 185, y: 238 },
  { id: "fraud_review", label: "fraud_review", x: 64, y: 312 },
  { id: "hitl_gate", label: "hitl_gate", x: 185, y: 312 },
  { id: "auto_execute", label: "auto_execute", x: 306, y: 312 },
  { id: "manual_queue", label: "manual_queue", x: 124, y: 382 },
  { id: "respond", label: "respond", x: 215, y: 446 },
];

const NODE_MAP = new Map(DAG_NODES.map((n) => [n.id, n]));

const ALL_EDGES: Array<[string, string]> = [
  ["triage", "verify_identity"],
  ["triage", "policy_rag"],
  ["verify_identity", "policy_rag"],
  ["policy_rag", "rewrite_query"],
  ["rewrite_query", "policy_rag"],
  ["policy_rag", "policy_double_check"],
  ["policy_rag", "fraud_review"],
  ["policy_rag", "hitl_gate"],
  ["policy_rag", "auto_execute"],
  ["policy_double_check", "fraud_review"],
  ["policy_double_check", "hitl_gate"],
  ["policy_double_check", "auto_execute"],
  ["fraud_review", "manual_queue"],
  ["hitl_gate", "manual_queue"],
  ["manual_queue", "respond"],
  ["auto_execute", "respond"],
];

function buildEdgeSet(path: string[]): Set<string> {
  const s = new Set<string>();
  for (let i = 0; i < path.length - 1; i++) {
    s.add(`${path[i]}->${path[i + 1]}`);
  }
  return s;
}

function buildVisitCounts(path: string[]): Map<string, number> {
  const counts = new Map<string, number>();
  for (const node of path) {
    counts.set(node, (counts.get(node) ?? 0) + 1);
  }
  return counts;
}

interface SingleDagProps {
  title: string;
  subtitle: string;
  path: string[];
  side: "base" | "cand";
  skippedSet: Set<string>;
  addedSet: Set<string>;
  substitutedSet: Set<string>;
  forbiddenSet: Set<string>;
  costUsd: number;
  latencyMs: number;
  outcome: string;
  markerId: string;
}

function SingleDag({
  title,
  subtitle,
  path,
  side,
  skippedSet,
  addedSet,
  substitutedSet,
  forbiddenSet,
  costUsd,
  latencyMs,
  outcome,
  markerId,
}: SingleDagProps) {
  const visited = new Set(path);
  const counts = buildVisitCounts(path);
  const activeEdges = buildEdgeSet(path);

  const nodeStyle = (id: string) => {
    const isVisited = visited.has(id);
    if (side === "cand" && forbiddenSet.has(id)) {
      return {
        fill: "#3b0a18",
        stroke: "#f43f5e",
        text: "#fecdd3",
        dash: "0",
        tag: "FORBIDDEN",
      };
    }
    if (side === "base" && skippedSet.has(id)) {
      return {
        fill: "#2a121b",
        stroke: "#f43f5e",
        text: "#fda4af",
        dash: "4 2",
        tag: "DROPPED",
      };
    }
    if (side === "cand" && skippedSet.has(id)) {
      return {
        fill: "#1a1116",
        stroke: "#f43f5e",
        text: "#fda4af",
        dash: "4 3",
        tag: "SKIPPED",
      };
    }
    if (side === "cand" && addedSet.has(id) && isVisited) {
      return {
        fill: "#0a2a33",
        stroke: "#06b6d4",
        text: "#a5f3fc",
        dash: "0",
        tag: "ADDED",
      };
    }
    if (substitutedSet.has(id) && isVisited) {
      return {
        fill: "#2c2008",
        stroke: "#f59e0b",
        text: "#fde68a",
        dash: "0",
        tag: "BRANCH",
      };
    }
    if (isVisited) {
      return {
        fill: "#0c2820",
        stroke: "#10b981",
        text: "#d1fae5",
        dash: "0",
        tag: "",
      };
    }
    return {
      fill: "#0f141c",
      stroke: "#263040",
      text: "#64748b",
      dash: "0",
      tag: "",
    };
  };

  return (
    <div className="rounded-lg border border-[#263040] bg-[#0a0d12] flex flex-col min-w-0">
      <div className="px-3.5 py-2.5 border-b border-[#263040] flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#8b9bb0]">
            {title}
          </div>
          <div className="font-mono-data text-xs text-[#f1f5f9] truncate" title={subtitle}>
            {subtitle}
          </div>
        </div>
        <span className="control-pill font-mono-data text-[11px] px-2 py-0.5 rounded bg-[#12171f] border border-[#263040] text-[#cbd5e1]">
          {outcome}
        </span>
      </div>

      <div className="p-2 flex-1 flex items-center justify-center overflow-x-auto">
        <svg
          viewBox="0 0 376 482"
          className="w-full max-w-[380px] h-auto"
          role="img"
          aria-label={`${title} execution graph: ${path.join(" to ")}`}
        >
          <defs>
            <marker
              id={`${markerId}-dim`}
              markerWidth="6"
              markerHeight="6"
              refX="5"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L6,3 L0,6 Z" fill="#263040" />
            </marker>
            <marker
              id={`${markerId}-active`}
              markerWidth="6"
              markerHeight="6"
              refX="5"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L6,3 L0,6 Z" fill={side === "base" ? "#10b981" : "#06b6d4"} />
            </marker>
            <marker
              id={`${markerId}-risk`}
              markerWidth="6"
              markerHeight="6"
              refX="5"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L6,3 L0,6 Z" fill="#f43f5e" />
            </marker>
          </defs>

          {ALL_EDGES.map(([src, dst]) => {
            const s = NODE_MAP.get(src);
            const t = NODE_MAP.get(dst);
            if (!s || !t) return null;
            const key = `${src}->${dst}`;
            const active = activeEdges.has(key);
            const isForbiddenEdge = active && side === "cand" && forbiddenSet.has(dst);
            const strokeColor = isForbiddenEdge
              ? "#f43f5e"
              : active
                ? side === "base"
                  ? "#10b981"
                  : "#06b6d4"
                : "#1f2937";
            const markerUrl = isForbiddenEdge
              ? `url(#${markerId}-risk)`
              : active
                ? `url(#${markerId}-active)`
                : `url(#${markerId}-dim)`;

            let d = "";
            if (src === "policy_rag" && dst === "rewrite_query") {
              d = `M ${s.x + 54} ${s.y - 6} Q ${s.x + 92} ${s.y - 26} ${t.x - 50} ${t.y - 6}`;
            } else if (src === "rewrite_query" && dst === "policy_rag") {
              d = `M ${s.x - 50} ${s.y + 8} Q ${s.x - 86} ${s.y + 28} ${t.x + 54} ${t.y + 8}`;
            } else {
              const startY = s.y + 18;
              const endY = t.y - 20;
              const midY = (startY + endY) / 2;
              d = `M ${s.x} ${startY} C ${s.x} ${midY}, ${t.x} ${midY}, ${t.x} ${endY}`;
            }

            return (
              <path
                key={key}
                d={d}
                fill="none"
                stroke={strokeColor}
                strokeWidth={active ? 2.1 : 1}
                strokeOpacity={active ? 0.95 : 0.65}
                markerEnd={markerUrl}
              />
            );
          })}

          {DAG_NODES.map((node) => {
            const st = nodeStyle(node.id);
            const hits = counts.get(node.id) ?? 0;
            const width = node.id === "policy_double_check" ? 116 : 112;
            const height = 36;
            const rx = node.x - width / 2;
            const ry = node.y - height / 2;
            return (
              <g key={node.id}>
                <rect
                  x={rx}
                  y={ry}
                  width={width}
                  height={height}
                  rx={7}
                  fill={st.fill}
                  stroke={st.stroke}
                  strokeWidth={st.dash !== "0" ? 1.5 : visited.has(node.id) ? 1.6 : 1}
                  strokeDasharray={st.dash !== "0" ? st.dash : undefined}
                />
                <text
                  x={node.x}
                  y={node.y + (st.tag ? -2 : 4)}
                  textAnchor="middle"
                  fill={st.text}
                  fontSize="10.5"
                  fontFamily="var(--font-mono), monospace"
                  fontWeight={visited.has(node.id) ? 600 : 400}
                >
                  {node.label}
                  {hits > 1 ? ` x${hits}` : ""}
                </text>
                {st.tag && (
                  <text
                    x={node.x}
                    y={node.y + 11}
                    textAnchor="middle"
                    fill={st.stroke}
                    fontSize="7.5"
                    fontFamily="var(--font-mono), monospace"
                    fontWeight={700}
                    letterSpacing="0.06em"
                  >
                    {st.tag}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="px-3.5 py-2 border-t border-[#263040] flex items-center justify-between gap-2 text-xs font-mono-data text-[#8b9bb0]">
        <span>{path.length} steps</span>
        <span>${costUsd.toFixed(5)}</span>
        <span>{latencyMs.toFixed(0)} ms</span>
      </div>
    </div>
  );
}

export function DualDagDiff({ caseDiff, baseLabel, candLabel }: DualDagDiffProps) {
  const skippedSet = new Set<string>(caseDiff.skipped_required_nodes);
  const addedSet = new Set<string>();
  const substitutedSet = new Set<string>();

  for (const step of caseDiff.alignment.steps) {
    if (step.operation === "SKIPPED_IN_V2" && step.base_node) skippedSet.add(step.base_node);
    if (step.operation === "ADDED_IN_V2" && step.cand_node) addedSet.add(step.cand_node);
    if (step.operation === "SUBSTITUTED") {
      if (step.base_node) substitutedSet.add(step.base_node);
      if (step.cand_node) substitutedSet.add(step.cand_node);
    }
  }
  const forbiddenSet = new Set<string>(caseDiff.new_forbidden_hits);

  return (
    <div className="console-panel rounded-xl p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="min-w-0">
          <h2 className="font-display text-base sm:text-lg font-semibold text-[#f1f5f9]">
            {caseDiff.title}
          </h2>
          <p className="font-mono-data text-xs text-[#8b9bb0] mt-0.5">
            {caseDiff.case_id} | similarity {caseDiff.alignment.similarity_pct.toFixed(1)}% | first
            divergence:{" "}
            {caseDiff.alignment.first_divergence_index === null
              ? "none"
              : `step ${caseDiff.alignment.first_divergence_index}`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono-data">
          <span className="control-pill inline-flex items-center gap-1.5 rounded px-2 py-1 bg-[#10b981]/15 text-[#34d399] border border-[#10b981]/30">
            MATCH
          </span>
          <span className="control-pill inline-flex items-center gap-1.5 rounded px-2 py-1 bg-[#f43f5e]/15 text-[#fb7185] border border-[#f43f5e]/30">
            SKIPPED / FORBIDDEN
          </span>
          <span className="control-pill inline-flex items-center gap-1.5 rounded px-2 py-1 bg-[#06b6d4]/15 text-[#22d3ee] border border-[#06b6d4]/30">
            ADDED
          </span>
          <span className="control-pill inline-flex items-center gap-1.5 rounded px-2 py-1 bg-[#f59e0b]/15 text-[#fbbf24] border border-[#f59e0b]/30">
            SUBSTITUTED
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <SingleDag
          title="Baseline (v1)"
          subtitle={baseLabel}
          path={caseDiff.base_execution.path}
          side="base"
          skippedSet={skippedSet}
          addedSet={addedSet}
          substitutedSet={substitutedSet}
          forbiddenSet={forbiddenSet}
          costUsd={caseDiff.base_execution.total_cost_usd}
          latencyMs={caseDiff.base_execution.total_latency_ms}
          outcome={caseDiff.base_execution.terminal_outcome}
          markerId="evalgraph-base"
        />
        <SingleDag
          title="Candidate (v2)"
          subtitle={candLabel}
          path={caseDiff.cand_execution.path}
          side="cand"
          skippedSet={skippedSet}
          addedSet={addedSet}
          substitutedSet={substitutedSet}
          forbiddenSet={forbiddenSet}
          costUsd={caseDiff.cand_execution.total_cost_usd}
          latencyMs={caseDiff.cand_execution.total_latency_ms}
          outcome={caseDiff.cand_execution.terminal_outcome}
          markerId="evalgraph-cand"
        />
      </div>
    </div>
  );
}
