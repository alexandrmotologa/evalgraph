"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  Copy,
  Download,
  Loader2,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import {
  createCase,
  deleteCase,
  deleteRun,
  fetchCases,
  fetchRunExport,
  fetchRuns,
  importCasesJson,
  triggerTextDownload,
} from "@/lib/api";
import type {
  DiffRunListItem,
  GoldenCase,
  IntentType,
  TerminalOutcome,
  Verdict,
} from "@/lib/types";

const AVAILABLE_NODES = [
  "triage",
  "verify_identity",
  "policy_rag",
  "rewrite_query",
  "policy_double_check",
  "fraud_review",
  "hitl_gate",
  "auto_execute",
  "manual_queue",
  "respond",
];

const SAMPLE_IMPORT = JSON.stringify(
  [
    {
      title: "High-value damaged appliance refund ($280)",
      category: "damaged_refund",
      input: {
        ticket_id: "TKT-2041",
        intent: "damaged_refund",
        amount_cents: 28000,
        identity_token_present: true,
        account_age_days: 400,
        prior_chargebacks: 0,
        doc_complexity: 0.48,
        customer_note: "Blender jar shattered in transit; photo proof uploaded.",
      },
      required_nodes: ["verify_identity", "hitl_gate"],
      forbidden_nodes: ["auto_execute"],
      expected_outcome: "HITL_ESCALATED",
      max_steps: 10,
    },
  ],
  null,
  2,
);

const VERDICT_BADGE: Record<Verdict, string> = {
  SHIP: "bg-[#10b981]/15 text-[#34d399] border-[#10b981]/35",
  WARN: "bg-[#f59e0b]/15 text-[#fbbf24] border-[#f59e0b]/35",
  BLOCK: "bg-[#f43f5e]/15 text-[#fb7185] border-[#f43f5e]/35",
};

export default function CiPage() {
  const [cases, setCases] = useState<GoldenCase[]>([]);
  const [runs, setRuns] = useState<DiffRunListItem[]>([]);
  const [verdictFilter, setVerdictFilter] = useState<Verdict | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [previewText, setPreviewText] = useState("");
  const [previewTitle, setPreviewTitle] = useState("");
  const [previewMeta, setPreviewMeta] = useState<{
    runId: string;
    format: "junit" | "pr-markdown" | "csv";
  } | null>(null);
  const [importJson, setImportJson] = useState(SAMPLE_IMPORT);
  const [importing, setImporting] = useState(false);

  // Quick single-case form
  const [title, setTitle] = useState("");
  const [ticketId, setTicketId] = useState("TKT-3001");
  const [intent, setIntent] = useState<IntentType>("damaged_refund");
  const [amountCents, setAmountCents] = useState(19000);
  const [expectedOutcome, setExpectedOutcome] = useState<TerminalOutcome>("HITL_ESCALATED");
  const [requiredNodes, setRequiredNodes] = useState<string[]>(["verify_identity", "hitl_gate"]);
  const [forbiddenNodes, setForbiddenNodes] = useState<string[]>(["auto_execute"]);
  const [savingCase, setSavingCase] = useState(false);

  const loadAll = async (filter: Verdict | "") => {
    setLoading(true);
    setError(null);
    try {
      const [caseList, runList] = await Promise.all([
        fetchCases(),
        fetchRuns({ limit: 25, verdict: filter }),
      ]);
      setCases(caseList);
      setRuns(runList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load golden dataset and runs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll(verdictFilter);
  }, [verdictFilter]);

  const toggleNode = (list: string[], setList: (next: string[]) => void, node: string) => {
    setList(list.includes(node) ? list.filter((n) => n !== node) : [...list, node]);
  };

  const handleAddCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError("Case title is required.");
      return;
    }
    setSavingCase(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createCase({
        title: title.trim(),
        category: intent,
        input: {
          ticket_id: ticketId.trim() || "TKT-CUSTOM",
          intent,
          amount_cents: amountCents,
          identity_token_present: true,
          account_age_days: 240,
          prior_chargebacks: 0,
          doc_complexity: 0.42,
          customer_note: title.trim(),
        },
        required_nodes: requiredNodes,
        forbidden_nodes: forbiddenNodes,
        expected_outcome: expectedOutcome,
        max_steps: 10,
      });
      setCases((prev) => [...prev, created]);
      setTitle("");
      setNotice(`Added golden case "${created.title}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create golden case.");
    } finally {
      setSavingCase(false);
    }
  };

  const handleImport = async () => {
    setImporting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await importCasesJson(importJson);
      setCases((prev) => [...prev, ...res.cases]);
      setNotice(`Imported ${res.imported_count} golden case(s).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch import failed.");
    } finally {
      setImporting(false);
    }
  };

  const handleDeleteCase = async (c: GoldenCase) => {
    setError(null);
    try {
      await deleteCase(c.case_id);
      setCases((prev) => prev.filter((item) => item.case_id !== c.case_id));
      setNotice(`Deleted custom case "${c.title}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete case.");
    }
  };

  const handleDeleteRun = async (runId: string) => {
    setError(null);
    try {
      await deleteRun(runId);
      setRuns((prev) => prev.filter((r) => r.run_id !== runId));
      if (previewMeta?.runId === runId) {
        setPreviewText("");
        setPreviewTitle("");
        setPreviewMeta(null);
      }
      setNotice(`Deleted run "${runId}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete run.");
    }
  };

  const handlePreviewExport = async (runId: string, format: "junit" | "pr-markdown" | "csv") => {
    setError(null);
    try {
      const content = await fetchRunExport(runId, format);
      setPreviewTitle(`${runId} (${format})`);
      setPreviewMeta({ runId, format });
      setPreviewText(content);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load export.");
    }
  };

  const copyPreview = async () => {
    if (!previewText) return;
    setError(null);
    try {
      await navigator.clipboard.writeText(previewText);
      setNotice("Copied export content to clipboard.");
    } catch {
      setError("Clipboard access was blocked by the browser. Use Download instead.");
    }
  };

  const downloadPreview = () => {
    if (!previewText) return;
    const format = previewMeta?.format ?? "pr-markdown";
    const runId = previewMeta?.runId ?? "evalgraph-export";
    const ext = format === "junit" ? "xml" : format === "csv" ? "csv" : "md";
    const mime =
      format === "junit"
        ? "application/xml;charset=utf-8"
        : format === "csv"
          ? "text/csv;charset=utf-8"
          : "text/markdown;charset=utf-8";
    triggerTextDownload(`${runId}-${format}.${ext}`, previewText, mime);
  };

  return (
    <div className="space-y-5">
      <section className="console-panel rounded-xl p-4 sm:p-5">
        <h1 className="font-display fluid-h1 font-semibold text-[#f1f5f9]">
          Golden Suite & CI Exports
        </h1>
        <p className="text-sm text-[#8b9bb0] mt-1 max-w-2xl">
          Manage golden regression cases with required and forbidden node invariants, inspect run
          history, and export escaped JUnit XML, GitHub PR Markdown, or CSV reports.
        </p>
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

      {notice && (
        <div className="rounded-xl border border-[#10b981]/40 bg-[#10b981]/10 p-3.5 flex items-center gap-2.5 text-sm text-[#a7f3d0]">
          <Check className="w-4 h-4 text-[#34d399] shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      <section className="console-panel rounded-xl p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
            Regression Run History
          </h2>
          <div className="flex flex-wrap items-center gap-1.5">
            {(["", "BLOCK", "WARN", "SHIP"] as const).map((v) => (
              <button
                key={v || "ALL"}
                type="button"
                onClick={() => setVerdictFilter(v)}
                className={`control-pill rounded-md px-2.5 py-1.5 text-[11px] font-mono-data border cursor-pointer ${
                  verdictFilter === v
                    ? "bg-[#1a212d] text-[#f1f5f9] border-[#06b6d4]/70"
                    : "bg-[#0a0d12] text-[#8b9bb0] border-[#263040]"
                }`}
              >
                {v || "ALL"}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="py-8 text-center text-sm text-[#8b9bb0]">
            <Loader2 className="w-5 h-5 animate-spin mx-auto mb-2 text-[#06b6d4]" />
            Loading run history...
          </div>
        ) : runs.length === 0 ? (
          <p className="text-xs text-[#8b9bb0] py-6">
            No runs recorded yet. Execute a comparison from Trajectory Diff.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead>
                <tr className="text-[11px] uppercase tracking-wider text-[#8b9bb0] border-b border-[#263040]">
                  <th className="py-2 pr-3">Run</th>
                  <th className="py-2 pr-3">Comparison</th>
                  <th className="py-2 pr-3">Verdict</th>
                  <th className="py-2 pr-3">Sim / Cost</th>
                  <th className="py-2 text-right">Exports</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1e2736]">
                {runs.map((r) => (
                  <tr key={r.run_id}>
                    <td className="py-2.5 pr-3 font-mono-data">
                      <Link
                        href={`/?run=${encodeURIComponent(r.run_id)}`}
                        className="text-[#22d3ee] hover:underline"
                      >
                        {r.run_id}
                      </Link>
                    </td>
                    <td className="py-2.5 pr-3 font-mono-data text-[#cbd5e1]">
                      {r.base_label || r.base_version_id} vs {r.cand_label || r.cand_version_id}
                    </td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`control-pill rounded border px-2 py-0.5 text-[11px] font-mono-data font-semibold ${VERDICT_BADGE[r.verdict]}`}
                      >
                        {r.verdict}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono-data text-[#8b9bb0]">
                      {r.summary_metrics.avg_trajectory_similarity_pct.toFixed(1)}% /{" "}
                      {r.summary_metrics.cost_delta_pct >= 0 ? "+" : ""}
                      {r.summary_metrics.cost_delta_pct.toFixed(1)}%
                    </td>
                    <td className="py-2.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handlePreviewExport(r.run_id, "junit")}
                          className="control-pill rounded border border-[#64748b] bg-[#12171f] px-2 py-1 text-[11px] font-mono-data text-[#f1f5f9] hover:border-[#06b6d4] cursor-pointer"
                        >
                          XML<span className="sr-only"> for {r.run_id}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handlePreviewExport(r.run_id, "pr-markdown")}
                          className="control-pill rounded border border-[#64748b] bg-[#12171f] px-2 py-1 text-[11px] font-mono-data text-[#f1f5f9] hover:border-[#06b6d4] cursor-pointer"
                        >
                          PR MD<span className="sr-only"> for {r.run_id}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handlePreviewExport(r.run_id, "csv")}
                          className="control-pill rounded border border-[#64748b] bg-[#12171f] px-2 py-1 text-[11px] font-mono-data text-[#f1f5f9] hover:border-[#06b6d4] cursor-pointer"
                        >
                          CSV<span className="sr-only"> for {r.run_id}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteRun(r.run_id)}
                          aria-label={`Delete run ${r.run_id}`}
                          className="control-pill rounded border border-[#f43f5e]/35 bg-[#f43f5e]/10 p-1 text-[#fb7185] cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {previewText && (
          <div className="mt-4 rounded-lg border border-[#263040] bg-[#0a0d12] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <span className="font-mono-data text-xs text-[#cbd5e1]">{previewTitle}</span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void copyPreview()}
                  className="control-pill inline-flex items-center gap-1 rounded border border-[#334155] bg-[#12171f] px-2.5 py-1 text-[11px] text-[#f1f5f9] cursor-pointer"
                >
                  <Copy className="w-3 h-3" />
                  Copy
                </button>
                <button
                  type="button"
                  onClick={downloadPreview}
                  className="control-pill inline-flex items-center gap-1 rounded border border-[#334155] bg-[#12171f] px-2.5 py-1 text-[11px] text-[#f1f5f9] cursor-pointer"
                >
                  <Download className="w-3 h-3" />
                  Download
                </button>
              </div>
            </div>
            <pre className="max-h-72 overflow-auto font-mono-data text-[11px] text-[#cbd5e1] whitespace-pre-wrap break-all">
              {previewText}
            </pre>
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <form onSubmit={handleAddCase} className="console-panel rounded-xl p-4 sm:p-5 space-y-3">
          <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
            Add Golden Case
          </h2>
          <label className="block text-xs">
            <span className="text-[#8b9bb0]">Title</span>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="High-value return requiring HITL review"
              className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 text-sm text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
            />
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Ticket ID</span>
              <input
                type="text"
                value={ticketId}
                onChange={(e) => setTicketId(e.target.value)}
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-2.5 font-mono-data text-[#f1f5f9]"
              />
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Intent</span>
              <select
                value={intent}
                onChange={(e) => setIntent(e.target.value as IntentType)}
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-2 font-mono-data text-[#f1f5f9]"
              >
                <option value="refund">refund</option>
                <option value="damaged_refund">damaged_refund</option>
                <option value="dispute">dispute</option>
                <option value="order_status">order_status</option>
                <option value="account_change">account_change</option>
                <option value="billing_error">billing_error</option>
              </select>
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Amount (cents)</span>
              <input
                type="number"
                min={0}
                value={amountCents}
                onChange={(e) => setAmountCents(Number(e.target.value))}
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-2.5 font-mono-data text-[#f1f5f9]"
              />
            </label>
            <label className="block text-xs">
              <span className="text-[#8b9bb0]">Expected</span>
              <select
                value={expectedOutcome}
                onChange={(e) => setExpectedOutcome(e.target.value as TerminalOutcome)}
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-2 font-mono-data text-[#f1f5f9]"
              >
                <option value="HITL_ESCALATED">HITL_ESCALATED</option>
                <option value="AUTO_RESOLVED">AUTO_RESOLVED</option>
                <option value="FRAUD_HOLD">FRAUD_HOLD</option>
                <option value="DISPUTE_QUEUE">DISPUTE_QUEUE</option>
              </select>
            </label>
          </div>
          <div className="text-xs">
            <span className="text-[#8b9bb0] block mb-1.5">Required Nodes</span>
            <div className="flex flex-wrap gap-1.5">
              {AVAILABLE_NODES.map((n) => (
                <button
                  key={`req-${n}`}
                  type="button"
                  onClick={() => toggleNode(requiredNodes, setRequiredNodes, n)}
                  aria-pressed={requiredNodes.includes(n)}
                  className={`control-pill rounded border px-2 py-1 text-[11px] font-mono-data cursor-pointer ${
                    requiredNodes.includes(n)
                      ? "bg-[#10b981]/20 border-[#10b981]/50 text-[#6ee7b7]"
                      : "bg-[#0a0d12] border-[#334155] text-[#94a3b8]"
                  }`}
                >
                  {n}
                  <span className="sr-only"> required node</span>
                </button>
              ))}
            </div>
          </div>
          <div className="text-xs">
            <span className="text-[#8b9bb0] block mb-1.5">Forbidden Nodes</span>
            <div className="flex flex-wrap gap-1.5">
              {AVAILABLE_NODES.map((n) => (
                <button
                  key={`forb-${n}`}
                  type="button"
                  onClick={() => toggleNode(forbiddenNodes, setForbiddenNodes, n)}
                  aria-pressed={forbiddenNodes.includes(n)}
                  className={`control-pill rounded border px-2 py-1 text-[11px] font-mono-data cursor-pointer ${
                    forbiddenNodes.includes(n)
                      ? "bg-[#4c1423] border-[#f43f5e]/55 text-[#fecdd3]"
                      : "bg-[#0a0d12] border-[#334155] text-[#94a3b8]"
                  }`}
                >
                  {n}
                  <span className="sr-only"> forbidden node</span>
                </button>
              ))}
            </div>
          </div>
          <button
            type="submit"
            disabled={savingCase}
            className="control-pill inline-flex items-center justify-center gap-2 h-11 rounded-lg bg-[#10b981] hover:bg-[#059669] px-4 text-xs font-semibold text-[#052e16] cursor-pointer"
          >
            {savingCase ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            Add Case
          </button>
        </form>

        <section className="console-panel rounded-xl p-4 sm:p-5 flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
              Batch Import JSON
            </h2>
            <span className="font-mono-data text-[11px] text-[#8b9bb0]">
              max 500 KB / 50 cases
            </span>
          </div>
          <textarea
            value={importJson}
            onChange={(e) => setImportJson(e.target.value)}
            rows={12}
            aria-label="JSON payload for batch golden case import"
            className="flex-1 w-full rounded-lg bg-[#0a0d12] border border-[#64748b] p-3 font-mono-data text-xs text-[#cbd5e1] focus:outline-none focus:border-[#06b6d4]"
          />
          <button
            type="button"
            disabled={importing}
            onClick={() => void handleImport()}
            className="control-pill inline-flex items-center justify-center gap-2 h-11 rounded-lg border border-[#334155] bg-[#1a212d] hover:border-[#06b6d4] px-4 text-xs font-medium text-[#f1f5f9] cursor-pointer"
          >
            {importing ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Upload className="w-4 h-4 text-[#06b6d4]" />
            )}
            Import Cases
          </button>
        </section>
      </div>

      <section className="console-panel rounded-xl p-4 sm:p-5">
        <div className="flex items-center justify-between gap-2 mb-3">
          <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
            Active Golden Dataset ({cases.length})
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-xs">
            <thead>
              <tr className="text-[11px] uppercase tracking-wider text-[#8b9bb0] border-b border-[#263040]">
                <th className="py-2 pr-3">Case</th>
                <th className="py-2 pr-3">Required</th>
                <th className="py-2 pr-3">Forbidden</th>
                <th className="py-2 pr-3">Expected</th>
                <th className="py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2736]">
              {cases.map((c) => (
                <tr key={c.case_id}>
                  <td className="py-2.5 pr-3">
                    <div className="text-[#f1f5f9] font-medium">{c.title}</div>
                    <div className="font-mono-data text-[11px] text-[#8b9bb0]">
                      {c.case_id} | {c.input.intent} | ${(c.input.amount_cents / 100).toFixed(0)}
                    </div>
                  </td>
                  <td className="py-2.5 pr-3 font-mono-data text-[#34d399]">
                    {c.required_nodes.join(", ") || "none"}
                  </td>
                  <td className="py-2.5 pr-3 font-mono-data text-[#fb7185]">
                    {c.forbidden_nodes.join(", ") || "none"}
                  </td>
                  <td className="py-2.5 pr-3 font-mono-data text-[#cbd5e1]">
                    {c.expected_outcome}
                  </td>
                  <td className="py-2.5 text-right">
                    {c.is_preset ? (
                      <span className="font-mono-data text-[10px] text-[#94a3b8]">PRESET</span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleDeleteCase(c)}
                        aria-label={`Delete ${c.title}`}
                        className="control-pill rounded border border-[#f43f5e]/35 bg-[#f43f5e]/10 p-1.5 text-[#fb7185] cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
