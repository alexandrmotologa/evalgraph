"use client";

import type { CaseDiff } from "@/lib/types";

interface StateDeltaPanelProps {
  caseDiff: CaseDiff;
}

function formatVal(value: unknown): string {
  if (value === null || value === undefined) return "null";
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

export function StateDeltaPanel({ caseDiff }: StateDeltaPanelProps) {
  const { state_deltas, base_invariants, cand_invariants } = caseDiff;

  return (
    <div className="console-panel rounded-xl p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h3 className="font-display text-base font-semibold text-[#f1f5f9]">
          State Delta & Invariant Check
        </h3>
        <span className="font-mono-data text-xs text-[#8b9bb0]">
          {state_deltas.length} changed key(s)
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-lg border border-[#263040] bg-[#0a0d12] p-3">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium mb-2">
            Invariant Audit
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#cbd5e1]">Baseline (v1)</span>
              <span
                className={`control-pill font-mono-data px-2 py-0.5 rounded border ${
                  base_invariants.passed
                    ? "bg-[#10b981]/15 text-[#34d399] border-[#10b981]/30"
                    : "bg-[#f43f5e]/15 text-[#fb7185] border-[#f43f5e]/30"
                }`}
              >
                {base_invariants.passed ? "PASS" : "FAIL"}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#cbd5e1]">Candidate (v2)</span>
              <span
                className={`control-pill font-mono-data px-2 py-0.5 rounded border ${
                  cand_invariants.passed
                    ? "bg-[#10b981]/15 text-[#34d399] border-[#10b981]/30"
                    : "bg-[#f43f5e]/15 text-[#fb7185] border-[#f43f5e]/30"
                }`}
              >
                {cand_invariants.passed ? "PASS" : "FAIL"}
              </span>
            </div>
            {cand_invariants.reasons.length > 0 ? (
              <ul className="pt-2 border-t border-[#263040] space-y-1 text-[#fda4af] font-mono-data">
                {cand_invariants.reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            ) : (
              <p className="pt-2 border-t border-[#263040] text-[#34d399] font-mono-data">
                All required nodes, forbidden node guards, outcomes, and step limits satisfied.
              </p>
            )}
          </div>
        </div>

        <div className="rounded-lg border border-[#263040] bg-[#0a0d12] p-3 overflow-x-auto">
          <div className="text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium mb-2">
            Terminal State JSON Diff
          </div>
          {state_deltas.length === 0 ? (
            <p className="font-mono-data text-xs text-[#8b9bb0]">
              Identical terminal state snapshot between v1 and v2.
            </p>
          ) : (
            <table className="w-full min-w-[320px] text-left font-mono-data text-xs">
              <thead>
                <tr className="text-[11px] text-[#8b9bb0] border-b border-[#263040]">
                  <th className="py-1.5 pr-3">Key</th>
                  <th className="py-1.5 pr-3">v1</th>
                  <th className="py-1.5">v2</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1e2736]">
                {state_deltas.map((d) => (
                  <tr key={d.key}>
                    <td className="py-1.5 pr-3 text-[#cbd5e1]">{d.key}</td>
                    <td className="py-1.5 pr-3 text-[#fb7185]">{formatVal(d.base_value)}</td>
                    <td className="py-1.5 text-[#22d3ee]">{formatVal(d.cand_value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
