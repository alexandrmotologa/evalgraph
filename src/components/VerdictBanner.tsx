"use client";

import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Download,
  FileText,
  Table2,
} from "lucide-react";
import type { DiffRun } from "@/lib/types";

interface VerdictBannerProps {
  run: DiffRun;
  exportBusy: string | null;
  onExport: (format: "junit" | "pr-markdown" | "csv") => void;
}

const VERDICT_META = {
  SHIP: {
    label: "SHIP RELEASE",
    icon: ShieldCheck,
    bg: "bg-[#10b981]/10",
    border: "border-[#10b981]/40",
    text: "text-[#34d399]",
    badgeBg: "bg-[#10b981]/20",
  },
  WARN: {
    label: "WARN RELEASE",
    icon: AlertTriangle,
    bg: "bg-[#f59e0b]/10",
    border: "border-[#f59e0b]/40",
    text: "text-[#fbbf24]",
    badgeBg: "bg-[#f59e0b]/20",
  },
  BLOCK: {
    label: "BLOCK RELEASE",
    icon: ShieldAlert,
    bg: "bg-[#f43f5e]/10",
    border: "border-[#f43f5e]/45",
    text: "text-[#fb7185]",
    badgeBg: "bg-[#f43f5e]/20",
  },
} as const;

function formatDelta(val: number, unit: string, invertGood = false): {
  text: string;
  cls: string;
} {
  const prefix = val > 0 ? "+" : "";
  const text = `${prefix}${val.toFixed(1)}${unit}`;
  if (val === 0) return { text, cls: "text-[#8b9bb0]" };
  const improved = invertGood ? val < 0 : val > 0;
  return {
    text,
    cls: improved ? "text-[#34d399]" : "text-[#fb7185]",
  };
}

export function VerdictBanner({ run, exportBusy, onExport }: VerdictBannerProps) {
  const meta = VERDICT_META[run.verdict];
  const Icon = meta.icon;
  const m = run.summary_metrics;

  const accDelta = formatDelta(m.accuracy_delta_pct, "%");
  const costDelta = formatDelta(m.cost_delta_pct, "%", true);
  const latDelta = formatDelta(m.p95_latency_delta_pct, "%", true);

  return (
    <section
      aria-label="Suite release verdict"
      className={`rounded-xl border p-4 sm:p-5 ${meta.bg} ${meta.border} shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06)]`}
    >
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2.5 mb-2">
            <span
              className={`control-pill inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold tracking-wide font-mono-data ${meta.badgeBg} ${meta.text}`}
            >
              <Icon className="w-3.5 h-3.5" />
              {meta.label}
            </span>
            <span className="font-mono-data text-xs text-[#cbd5e1] truncate">
              {run.base_label || run.base_version_id} vs {run.cand_label || run.cand_version_id}
            </span>
            <span className="font-mono-data text-xs text-[#8b9bb0]">{run.run_id}</span>
          </div>
          <ul className="space-y-1 text-sm text-[#e2e8f0]">
            {run.gate_reasons.map((reason) => (
              <li key={reason} className="leading-snug">
                {reason}
              </li>
            ))}
          </ul>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={exportBusy !== null}
            onClick={() => onExport("junit")}
            className="control-pill inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#334155] bg-[#12171f] px-3 py-2 text-xs font-medium text-[#f1f5f9] hover:border-[#06b6d4] active:scale-[0.98] disabled:opacity-60 min-h-[40px] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
          >
            <Download className="w-3.5 h-3.5 text-[#06b6d4]" />
            {exportBusy === "junit" ? "Exporting..." : "JUnit XML"}
          </button>
          <button
            type="button"
            disabled={exportBusy !== null}
            onClick={() => onExport("pr-markdown")}
            className="control-pill inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#334155] bg-[#12171f] px-3 py-2 text-xs font-medium text-[#f1f5f9] hover:border-[#06b6d4] active:scale-[0.98] disabled:opacity-60 min-h-[40px] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
          >
            <FileText className="w-3.5 h-3.5 text-[#06b6d4]" />
            {exportBusy === "pr-markdown" ? "Exporting..." : "PR Markdown"}
          </button>
          <button
            type="button"
            disabled={exportBusy !== null}
            onClick={() => onExport("csv")}
            className="control-pill inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#334155] bg-[#12171f] px-3 py-2 text-xs font-medium text-[#f1f5f9] hover:border-[#06b6d4] active:scale-[0.98] disabled:opacity-60 min-h-[40px] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
          >
            <Table2 className="w-3.5 h-3.5 text-[#06b6d4]" />
            {exportBusy === "csv" ? "Exporting..." : "CSV"}
          </button>
        </div>
      </div>

      <div className="mt-4 pt-4 border-t border-[#263040]/80 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <div className="rounded-lg bg-[#0a0d12]/70 border border-[#263040] px-3 py-2.5">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium">
            Pass Rate
          </div>
          <div className="mt-1 flex items-baseline justify-between gap-2 flex-wrap">
            <span className="font-mono-data text-base font-semibold text-[#f1f5f9]">
              {m.cand_pass_rate_pct.toFixed(1)}%
            </span>
            <span className={`font-mono-data text-xs font-medium ${accDelta.cls}`}>
              {accDelta.text}
            </span>
          </div>
          <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
            {m.cand_pass_count}/{m.total_cases} cases
          </div>
        </div>

        <div className="rounded-lg bg-[#0a0d12]/70 border border-[#263040] px-3 py-2.5">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium">
            Invariant Violations
          </div>
          <div className="mt-1 flex items-baseline justify-between gap-2 flex-wrap">
            <span
              className={`font-mono-data text-base font-semibold ${
                m.invariant_regressions > 0 ? "text-[#fb7185]" : "text-[#34d399]"
              }`}
            >
              {m.invariant_regressions}
            </span>
            <span className="font-mono-data text-xs text-[#8b9bb0]">
              {m.new_forbidden_node_hits} forbidden
            </span>
          </div>
          <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
            gate ceiling: 0
          </div>
        </div>

        <div className="rounded-lg bg-[#0a0d12]/70 border border-[#263040] px-3 py-2.5">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium">
            Similarity
          </div>
          <div className="mt-1 flex items-baseline justify-between gap-2 flex-wrap">
            <span className="font-mono-data text-base font-semibold text-[#f1f5f9]">
              {m.avg_trajectory_similarity_pct.toFixed(1)}%
            </span>
            <span className="font-mono-data text-xs text-[#8b9bb0]">
              {m.diverged_cases} diverged
            </span>
          </div>
          <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
            steps {m.base_avg_steps.toFixed(1)} to {m.cand_avg_steps.toFixed(1)}
          </div>
        </div>

        <div className="rounded-lg bg-[#0a0d12]/70 border border-[#263040] px-3 py-2.5">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium">
            Avg Cost / Run
          </div>
          <div className="mt-1 flex items-baseline justify-between gap-2 flex-wrap">
            <span className="font-mono-data text-base font-semibold text-[#f1f5f9]">
              ${m.cand_avg_cost_usd.toFixed(4)}
            </span>
            <span className={`font-mono-data text-xs font-medium ${costDelta.cls}`}>
              {costDelta.text}
            </span>
          </div>
          <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
            base ${m.base_avg_cost_usd.toFixed(4)}
          </div>
        </div>

        <div className="rounded-lg bg-[#0a0d12]/70 border border-[#263040] px-3 py-2.5 col-span-2 sm:col-span-1">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium">
            p95 Latency
          </div>
          <div className="mt-1 flex items-baseline justify-between gap-2 flex-wrap">
            <span className="font-mono-data text-base font-semibold text-[#f1f5f9]">
              {m.cand_p95_latency_ms.toFixed(0)} ms
            </span>
            <span className={`font-mono-data text-xs font-medium ${latDelta.cls}`}>
              {latDelta.text}
            </span>
          </div>
          <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
            base {m.base_p95_latency_ms.toFixed(0)} ms
          </div>
        </div>
      </div>
    </section>
  );
}
