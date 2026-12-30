"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Play, Sliders, AlertCircle, Loader2 } from "lucide-react";
import {
  fetchRun,
  fetchRunExport,
  fetchRuns,
  fetchVersions,
  runDiffSuite,
  triggerTextDownload,
} from "@/lib/api";
import type { DiffRun, GateThresholds, GraphVersion } from "@/lib/types";
import { VerdictBanner } from "@/components/VerdictBanner";
import { CaseMatrix } from "@/components/CaseMatrix";
import { DualDagDiff } from "@/components/DualDagDiff";
import { AlignmentStrip } from "@/components/AlignmentStrip";
import { StateDeltaPanel } from "@/components/StateDeltaPanel";

const DEFAULT_THRESHOLDS: GateThresholds = {
  max_accuracy_drop_pct: -5,
  max_cost_increase_pct: 20,
  max_p95_latency_increase_pct: 25,
  min_trajectory_similarity_pct: 80,
};

export function DiffConsoleClient() {
  const searchParams = useSearchParams();
  const [versions, setVersions] = useState<GraphVersion[]>([]);
  const [baseId, setBaseId] = useState("v1-baseline-guarded");
  const [candId, setCandId] = useState("v2-risky-auto-approve");
  const [thresholds, setThresholds] = useState<GateThresholds>(DEFAULT_THRESHOLDS);
  const [showThresholds, setShowThresholds] = useState(false);

  const [run, setRun] = useState<DiffRun | null>(null);
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [loadingInit, setLoadingInit] = useState(true);
  const [running, setRunning] = useState(false);
  const [exportBusy, setExportBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const executeRun = useCallback(
    async (bId: string, cId: string, activeThresholds: GateThresholds) => {
      setRunning(true);
      setError(null);
      try {
        const result = await runDiffSuite({
          base_version_id: bId,
          cand_version_id: cId,
          thresholds: activeThresholds,
        });
        setRun(result);
        const preferred =
          result.case_diffs.find((c) => c.case_id === "case-07-damaged-refund") ??
          result.case_diffs.find((c) => c.severity === "CRITICAL") ??
          result.case_diffs.find((c) => c.alignment.first_divergence_index !== null) ??
          result.case_diffs[0];
        setSelectedCaseId(preferred?.case_id ?? "");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to run trajectory diff suite.");
      } finally {
        setRunning(false);
      }
    },
    [],
  );

  useEffect(() => {
    let active = true;
    async function init() {
      setLoadingInit(true);
      setError(null);
      try {
        const vers = await fetchVersions();
        if (!active) return;
        setVersions(vers);

        const qRun = searchParams.get("run");
        const qBase = searchParams.get("base");
        const qCand = searchParams.get("cand");

        if (qRun) {
          const existing = await fetchRun(qRun);
          if (!active) return;
          setBaseId(existing.base_version_id);
          setCandId(existing.cand_version_id);
          setRun(existing);
          const preferred =
            existing.case_diffs.find((c) => c.case_id === "case-07-damaged-refund") ??
            existing.case_diffs.find((c) => c.severity === "CRITICAL") ??
            existing.case_diffs[0];
          setSelectedCaseId(preferred?.case_id ?? "");
          return;
        }

        const initialBase =
          qBase && vers.some((v) => v.version_id === qBase)
            ? qBase
            : (vers[0]?.version_id ?? "v1-baseline-guarded");
        const initialCand =
          qCand && vers.some((v) => v.version_id === qCand)
            ? qCand
            : (vers.find((v) => v.version_id === "v2-risky-auto-approve")?.version_id ??
              vers[1]?.version_id ??
              initialBase);

        setBaseId(initialBase);
        setCandId(initialCand);

        if (!qBase && !qCand) {
          const history = await fetchRuns({ limit: 1 });
          if (!active) return;
          if (history.length > 0) {
            const latest = await fetchRun(history[0].run_id);
            if (!active) return;
            setBaseId(latest.base_version_id);
            setCandId(latest.cand_version_id);
            setRun(latest);
            const preferred =
              latest.case_diffs.find((c) => c.case_id === "case-07-damaged-refund") ??
              latest.case_diffs.find((c) => c.severity === "CRITICAL") ??
              latest.case_diffs[0];
            setSelectedCaseId(preferred?.case_id ?? "");
            return;
          }
        }

        await executeRun(initialBase, initialCand, DEFAULT_THRESHOLDS);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load evalgraph backend.");
        }
      } finally {
        if (active) setLoadingInit(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [searchParams, executeRun]);

  const handleExport = async (format: "junit" | "pr-markdown" | "csv") => {
    if (!run) return;
    setExportBusy(format);
    setError(null);
    try {
      const text = await fetchRunExport(run.run_id, format);
      const ext = format === "junit" ? "xml" : format === "pr-markdown" ? "md" : "csv";
      const mime =
        format === "junit"
          ? "application/xml;charset=utf-8"
          : format === "pr-markdown"
            ? "text/markdown;charset=utf-8"
            : "text/csv;charset=utf-8";
      triggerTextDownload(`${run.run_id}.${ext}`, text, mime);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExportBusy(null);
    }
  };

  const selectedCase =
    run?.case_diffs.find((c) => c.case_id === selectedCaseId) ?? run?.case_diffs[0] ?? null;

  return (
    <div className="space-y-5">
      <section className="console-panel rounded-xl p-4 sm:p-5">
        <div className="flex flex-col xl:flex-row xl:items-end justify-between gap-4">
          <div className="min-w-0">
            <h1 className="font-display fluid-h1 font-semibold text-[#f1f5f9]">
              Trajectory Diff & Release Gate
            </h1>
            <p className="text-sm text-[#8b9bb0] mt-1 max-w-2xl">
              Compare two compiled LangGraph configurations node-by-node over the golden dataset,
              flag skipped guard nodes, and gate CI releases deterministically.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row sm:flex-wrap xl:flex-nowrap sm:items-end gap-2.5 w-full xl:w-auto">
            <div className="flex-1 min-w-0 sm:min-w-[210px] xl:min-w-[244px]">
              <label
                htmlFor="base-version"
                className="block text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium mb-1"
              >
                Baseline (v1)
              </label>
              <select
                id="base-version"
                value={baseId}
                onChange={(e) => setBaseId(e.target.value)}
                disabled={versions.length === 0 || running}
                className="w-full h-11 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 text-xs font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4] truncate"
              >
                {versions.map((v) => (
                  <option key={v.version_id} value={v.version_id}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex-1 min-w-0 sm:min-w-[210px] xl:min-w-[244px]">
              <label
                htmlFor="cand-version"
                className="block text-[11px] uppercase tracking-wider text-[#8b9bb0] font-medium mb-1"
              >
                Candidate (v2)
              </label>
              <select
                id="cand-version"
                value={candId}
                onChange={(e) => setCandId(e.target.value)}
                disabled={versions.length === 0 || running}
                className="w-full h-11 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 text-xs font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4] truncate"
              >
                {versions.map((v) => (
                  <option key={v.version_id} value={v.version_id}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setShowThresholds((p) => !p)}
                aria-expanded={showThresholds}
                className="control-pill inline-flex items-center justify-center gap-1.5 h-11 rounded-lg border border-[#64748b] bg-[#1a212d] px-3 text-xs font-medium text-[#f1f5f9] hover:border-[#06b6d4] active:scale-[0.98] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#06b6d4]"
              >
                <Sliders className="w-4 h-4" />
                <span>
                  Gates<span className="sr-only"> release thresholds</span>
                </span>
              </button>

              <button
                type="button"
                disabled={running || !baseId || !candId}
                onClick={() => void executeRun(baseId, candId, thresholds)}
                className="control-pill flex-1 sm:flex-none inline-flex items-center justify-center gap-2 h-11 rounded-lg bg-[#10b981] hover:bg-[#059669] disabled:opacity-60 px-4 text-xs font-semibold text-[#052e16] active:scale-[0.98] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#34d399]"
              >
                {running ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Play className="w-4 h-4 fill-current" />
                )}
                <span>{running ? "Running..." : "Run Regression Suite"}</span>
              </button>
            </div>
          </div>
        </div>

        {showThresholds && (
          <div className="mt-4 pt-4 border-t border-[#263040] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Max Accuracy Drop (%)</span>
              <input
                type="number"
                step="0.5"
                min={-100}
                max={0}
                value={thresholds.max_accuracy_drop_pct}
                onChange={(e) =>
                  setThresholds((t) => ({
                    ...t,
                    max_accuracy_drop_pct: Number(e.target.value),
                  }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Max Cost Increase (%)</span>
              <input
                type="number"
                step="1"
                min={0}
                max={500}
                value={thresholds.max_cost_increase_pct}
                onChange={(e) =>
                  setThresholds((t) => ({
                    ...t,
                    max_cost_increase_pct: Number(e.target.value),
                  }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Max p95 Latency Increase (%)</span>
              <input
                type="number"
                step="1"
                min={0}
                max={500}
                value={thresholds.max_p95_latency_increase_pct}
                onChange={(e) =>
                  setThresholds((t) => ({
                    ...t,
                    max_p95_latency_increase_pct: Number(e.target.value),
                  }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Min Similarity (%)</span>
              <input
                type="number"
                step="1"
                min={0}
                max={100}
                value={thresholds.min_trajectory_similarity_pct}
                onChange={(e) =>
                  setThresholds((t) => ({
                    ...t,
                    min_trajectory_similarity_pct: Number(e.target.value),
                  }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>
          </div>
        )}
      </section>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[#f43f5e]/40 bg-[#f43f5e]/10 p-4 flex items-center gap-3 text-sm text-[#fecdd3]"
        >
          <AlertCircle className="w-5 h-5 text-[#fb7185] shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loadingInit && !run && (
        <div className="console-panel rounded-xl p-12 text-center">
          <Loader2 className="w-6 h-6 animate-spin text-[#06b6d4] mx-auto mb-3" />
          <p className="text-sm text-[#8b9bb0]">
            Compiling baseline and candidate LangGraph graphs over golden suite...
          </p>
        </div>
      )}

      {run && (
        <>
          <VerdictBanner run={run} exportBusy={exportBusy} onExport={handleExport} />

          <div className="grid grid-cols-1 xl:grid-cols-[340px_1fr] gap-5 items-start">
            <CaseMatrix
              cases={run.case_diffs}
              selectedCaseId={selectedCase?.case_id ?? ""}
              onSelectCase={setSelectedCaseId}
            />

            {selectedCase ? (
              <div className="space-y-5 min-w-0">
                <DualDagDiff
                  caseDiff={selectedCase}
                  baseLabel={run.base_label || run.base_version_id}
                  candLabel={run.cand_label || run.cand_version_id}
                />
                <AlignmentStrip alignment={selectedCase.alignment} />
                <StateDeltaPanel caseDiff={selectedCase} />
              </div>
            ) : (
              <div className="console-panel rounded-xl p-10 text-center text-sm text-[#8b9bb0]">
                No golden cases available in this workspace yet. Add cases in Golden Suite & CI.
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
