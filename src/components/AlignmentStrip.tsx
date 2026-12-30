"use client";

import type { AlignmentOp, TrajectoryAlignment } from "@/lib/types";

interface AlignmentStripProps {
  alignment: TrajectoryAlignment;
}

const OP_STYLES: Record<AlignmentOp, { row: string; badge: string; label: string }> = {
  MATCH: {
    row: "bg-[#10b981]/[0.05] border-[#263040]",
    badge: "bg-[#10b981]/15 text-[#34d399] border-[#10b981]/30",
    label: "MATCH",
  },
  SKIPPED_IN_V2: {
    row: "bg-[#f43f5e]/[0.07] border-[#f43f5e]/35",
    badge: "bg-[#4c1423] text-[#fecdd3] border-[#f43f5e]/55",
    label: "SKIPPED_IN_V2",
  },
  ADDED_IN_V2: {
    row: "bg-[#06b6d4]/[0.09] border-[#06b6d4]/35",
    badge: "bg-[#06b6d4]/20 text-[#22d3ee] border-[#06b6d4]/40",
    label: "ADDED_IN_V2",
  },
  SUBSTITUTED: {
    row: "bg-[#f59e0b]/[0.09] border-[#f59e0b]/35",
    badge: "bg-[#f59e0b]/20 text-[#fbbf24] border-[#f59e0b]/40",
    label: "SUBSTITUTED",
  },
};

export function AlignmentStrip({ alignment }: AlignmentStripProps) {
  return (
    <div className="console-panel rounded-xl p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h3 className="font-display text-base font-semibold text-[#f1f5f9]">
          Needleman-Wunsch Step Alignment
        </h3>
        <div className="flex flex-wrap items-center gap-3 font-mono-data text-xs text-[#8b9bb0]">
          <span>score {alignment.raw_score}</span>
          <span className="text-[#34d399]">{alignment.matched_count} match</span>
          <span className="text-[#fb7185]">{alignment.skipped_count} skip</span>
          <span className="text-[#22d3ee]">{alignment.added_count} add</span>
          <span className="text-[#fbbf24]">{alignment.substituted_count} sub</span>
        </div>
      </div>

      <div className="overflow-x-auto -mx-1 px-1">
        <table className="w-full min-w-[640px] border-separate border-spacing-y-1.5 text-left">
          <thead>
            <tr className="text-[11px] uppercase tracking-wider text-[#8b9bb0]">
              <th className="py-1 px-2.5 w-14">Step</th>
              <th className="py-1 px-2.5">Baseline (v1)</th>
              <th className="py-1 px-2.5 w-36">Operation</th>
              <th className="py-1 px-2.5">Candidate (v2)</th>
              <th className="py-1 px-2.5 text-right w-28">Latency Delta</th>
            </tr>
          </thead>
          <tbody>
            {alignment.steps.map((step) => {
              const st = OP_STYLES[step.operation];
              const isFirst = alignment.first_divergence_index === step.index;
              const baseMs = step.base_trace?.duration_ms ?? 0;
              const candMs = step.cand_trace?.duration_ms ?? 0;
              const msDelta = candMs - baseMs;

              return (
                <tr key={step.index} className={`rounded-lg ${st.row}`}>
                  <td
                    className={`py-2 px-2.5 font-mono-data text-xs border-y border-l rounded-l-lg ${st.row} ${
                      isFirst ? "text-[#fb7185] font-semibold" : "text-[#8b9bb0]"
                    }`}
                  >
                    #{step.index}
                  </td>
                  <td className={`py-2 px-2.5 border-y ${st.row}`}>
                    {step.base_node ? (
                      <div>
                        <span className="font-mono-data text-xs font-medium text-[#f1f5f9]">
                          {step.base_node}
                        </span>
                        {step.base_trace && (
                          <div className="font-mono-data text-[11px] text-[#8b9bb0] truncate max-w-[260px]">
                            {step.base_trace.decision}
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="font-mono-data text-xs text-[#64748b]">(gap)</span>
                    )}
                  </td>
                  <td className={`py-2 px-2.5 border-y ${st.row}`}>
                    <span
                      className={`control-pill inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-mono-data font-medium ${st.badge}`}
                    >
                      {st.label}
                    </span>
                  </td>
                  <td className={`py-2 px-2.5 border-y ${st.row}`}>
                    {step.cand_node ? (
                      <div>
                        <span className="font-mono-data text-xs font-medium text-[#f1f5f9]">
                          {step.cand_node}
                        </span>
                        {step.cand_trace && (
                          <div className="font-mono-data text-[11px] text-[#8b9bb0] truncate max-w-[260px]">
                            {step.cand_trace.decision}
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="font-mono-data text-xs text-[#fb7185]">(omitted)</span>
                    )}
                  </td>
                  <td
                    className={`py-2 px-2.5 border-y border-r rounded-r-lg text-right font-mono-data text-xs ${st.row} ${
                      msDelta > 15
                        ? "text-[#fb7185]"
                        : msDelta < -15
                          ? "text-[#34d399]"
                          : "text-[#8b9bb0]"
                    }`}
                  >
                    {msDelta > 0 ? "+" : ""}
                    {msDelta.toFixed(0)} ms
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
