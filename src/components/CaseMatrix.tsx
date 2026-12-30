"use client";

import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { CaseDiff, Severity } from "@/lib/types";

interface CaseMatrixProps {
  cases: CaseDiff[];
  selectedCaseId: string;
  onSelectCase: (caseId: string) => void;
}

type FilterMode = "ALL" | "CRITICAL" | "DIVERGED" | "PASS";

const SEVERITY_BADGE: Record<Severity, string> = {
  CRITICAL: "bg-[#f43f5e]/20 text-[#fb7185] border-[#f43f5e]/40",
  WARN: "bg-[#f59e0b]/20 text-[#fbbf24] border-[#f59e0b]/40",
  INFO: "bg-[#06b6d4]/20 text-[#22d3ee] border-[#06b6d4]/40",
  PASS: "bg-[#10b981]/15 text-[#34d399] border-[#10b981]/30",
};

export function CaseMatrix({ cases, selectedCaseId, onSelectCase }: CaseMatrixProps) {
  const [filter, setFilter] = useState<FilterMode>("ALL");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return cases.filter((c) => {
      if (filter === "CRITICAL" && c.severity !== "CRITICAL") return false;
      if (filter === "DIVERGED" && c.alignment.first_divergence_index === null) return false;
      if (filter === "PASS" && c.severity !== "PASS") return false;
      if (q) {
        const hay = `${c.case_id} ${c.title} ${c.category}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [cases, filter, query]);

  const filterButtons: Array<{ key: FilterMode; label: string }> = [
    { key: "ALL", label: `All (${cases.length})` },
    {
      key: "CRITICAL",
      label: `Violations (${cases.filter((c) => c.severity === "CRITICAL").length})`,
    },
    {
      key: "DIVERGED",
      label: `Diverged (${cases.filter((c) => c.alignment.first_divergence_index !== null).length})`,
    },
    { key: "PASS", label: `Matched (${cases.filter((c) => c.severity === "PASS").length})` },
  ];

  return (
    <aside className="console-panel rounded-xl p-4 flex flex-col gap-3 min-w-0">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
          Golden Case Matrix
        </h2>
        <span className="font-mono-data text-xs text-[#8b9bb0]">{filtered.length} shown</span>
      </div>

      <div className="relative">
        <Search className="w-4 h-4 text-[#8b9bb0] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter by title, id, or intent"
          aria-label="Filter golden cases"
          className="w-full rounded-lg bg-[#0a0d12] border border-[#64748b] pl-9 pr-3 py-2 text-xs text-[#f1f5f9] placeholder:text-[#8b9bb0] focus:outline-none focus:border-[#06b6d4]"
        />
      </div>

      <div className="flex flex-wrap gap-1.5">
        {filterButtons.map((btn) => {
          const active = filter === btn.key;
          return (
            <button
              key={btn.key}
              type="button"
              onClick={() => setFilter(btn.key)}
              className={`control-pill rounded-md px-2.5 py-1.5 text-[11px] font-medium font-mono-data border transition-all cursor-pointer active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4] ${
                active
                  ? "bg-[#1a212d] text-[#f1f5f9] border-[#06b6d4]/70"
                  : "bg-[#0a0d12] text-[#8b9bb0] border-[#263040] hover:text-[#f1f5f9]"
              }`}
            >
              {btn.label}
            </button>
          );
        })}
      </div>

      <div className="space-y-1.5 max-h-[580px] overflow-y-auto pr-1">
        {filtered.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#263040] p-6 text-center text-xs text-[#8b9bb0]">
            No cases match the active filter.
          </div>
        ) : (
          filtered.map((c) => {
            const selected = c.case_id === selectedCaseId;
            return (
              <button
                key={c.case_id}
                type="button"
                onClick={() => onSelectCase(c.case_id)}
                className={`w-full text-left rounded-lg border p-3 transition-all cursor-pointer active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4] ${
                  selected
                    ? "bg-[#1a212d] border-[#06b6d4] shadow-[inset_0_1px_0_0_rgba(255,255,255,0.08)]"
                    : "bg-[#0a0d12]/80 border-[#263040] hover:border-[#334155] hover:bg-[#141a24]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-xs font-medium text-[#f1f5f9] leading-snug">
                    {c.title}
                  </span>
                  <span
                    className={`control-pill rounded border px-1.5 py-0.5 text-[10px] font-mono-data font-semibold ${SEVERITY_BADGE[c.severity]}`}
                  >
                    {c.severity}
                  </span>
                </div>
                <div className="mt-2 flex items-center justify-between gap-2 font-mono-data text-[11px] text-[#8b9bb0]">
                  <span className="truncate">{c.category}</span>
                  <span>sim {c.alignment.similarity_pct.toFixed(0)}%</span>
                </div>
                {(c.skipped_required_nodes.length > 0 || c.new_forbidden_hits.length > 0) && (
                  <div className="mt-1.5 font-mono-data text-[11px] text-[#fb7185] truncate">
                    {c.skipped_required_nodes.length > 0
                      ? `skipped: ${c.skipped_required_nodes.join(", ")}`
                      : `forbidden: ${c.new_forbidden_hits.join(", ")}`}
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
