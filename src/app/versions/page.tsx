"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Copy, GitCompareArrows, Loader2, Plus, Trash2, AlertCircle, Check } from "lucide-react";
import { createVersion, deleteVersion, fetchVersions } from "@/lib/api";
import type { GraphVersion, GraphVersionConfig, ModelTier } from "@/lib/types";

const EMPTY_CONFIG: GraphVersionConfig = {
  refund_hitl_threshold_cents: 5000,
  require_identity_verification: true,
  rag_min_score: 0.65,
  max_retries: 1,
  model_tier: "balanced",
  enable_policy_double_check: false,
  auto_escalate_disputes: true,
};

export default function VersionsPage() {
  const [versions, setVersions] = useState<GraphVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [label, setLabel] = useState("");
  const [description, setDescription] = useState("");
  const [config, setConfig] = useState<GraphVersionConfig>(EMPTY_CONFIG);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchVersions();
      setVersions(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load versions.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const clonePreset = (v: GraphVersion) => {
    setLabel(`${v.label} (Copy)`);
    setDescription(v.description);
    setConfig({ ...v.config });
    setNotice(`Loaded parameters from ${v.label}. Edit and save to register a new candidate.`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!label.trim()) {
      setError("Version label is required.");
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createVersion({
        label: label.trim(),
        description: description.trim(),
        config,
      });
      setVersions((prev) => [...prev, created]);
      setLabel("");
      setDescription("");
      setConfig(EMPTY_CONFIG);
      setNotice(`Created candidate version "${created.label}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create version.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (v: GraphVersion) => {
    setError(null);
    setNotice(null);
    try {
      await deleteVersion(v.version_id);
      setVersions((prev) => prev.filter((item) => item.version_id !== v.version_id));
      setNotice(`Deleted custom version "${v.label}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete version.");
    }
  };

  const baseline = versions[0];

  return (
    <div className="space-y-5">
      <section className="console-panel rounded-xl p-4 sm:p-5">
        <h1 className="font-display fluid-h1 font-semibold text-[#f1f5f9]">
          Candidate Versions & Policy Rules
        </h1>
        <p className="text-sm text-[#8b9bb0] mt-1 max-w-2xl">
          Clone a baseline preset or tune guardrails, RAG cutoffs, retry limits, and model tier to
          produce a validated LangGraph candidate snapshot.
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

      <div className="grid grid-cols-1 xl:grid-cols-[420px_1fr] gap-5 items-start">
        <form onSubmit={handleSubmit} className="console-panel rounded-xl p-4 sm:p-5 space-y-4">
          <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
            Create Candidate Config
          </h2>

          <label className="block text-xs">
            <span className="text-[#8b9bb0] font-medium">Label</span>
            <input
              type="text"
              required
              maxLength={120}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="v2.3 Stricter Refund Gate"
              className="mt-1 w-full h-11 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 text-sm text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
            />
          </label>

          <label className="block text-xs">
            <span className="text-[#8b9bb0] font-medium">Description</span>
            <textarea
              rows={2}
              maxLength={500}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Summary of routing or model tier changes"
              className="mt-1 w-full rounded-lg bg-[#0a0d12] border border-[#64748b] p-3 text-sm text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="block text-xs">
              <span className="text-[#8b9bb0] font-medium">HITL Threshold (cents)</span>
              <input
                type="number"
                min={0}
                max={1000000}
                value={config.refund_hitl_threshold_cents}
                onChange={(e) =>
                  setConfig((c) => ({
                    ...c,
                    refund_hitl_threshold_cents: Number(e.target.value),
                  }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>

            <label className="block text-xs">
              <span className="text-[#8b9bb0] font-medium">Model Tier</span>
              <select
                value={config.model_tier}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, model_tier: e.target.value as ModelTier }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              >
                <option value="fast">fast</option>
                <option value="balanced">balanced</option>
                <option value="frontier">frontier</option>
              </select>
            </label>

            <label className="block text-xs">
              <span className="text-[#8b9bb0] font-medium">RAG Min Score (0..1)</span>
              <input
                type="number"
                step="0.01"
                min={0}
                max={1}
                value={config.rag_min_score}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, rag_min_score: Number(e.target.value) }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>

            <label className="block text-xs">
              <span className="text-[#8b9bb0] font-medium">Max Retries (0..5)</span>
              <input
                type="number"
                min={0}
                max={5}
                value={config.max_retries}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, max_retries: Number(e.target.value) }))
                }
                className="mt-1 w-full h-10 rounded-lg bg-[#0a0d12] border border-[#64748b] px-3 font-mono-data text-[#f1f5f9] focus:outline-none focus:border-[#06b6d4]"
              />
            </label>
          </div>

          <div className="space-y-2.5 pt-2 border-t border-[#263040] text-xs text-[#cbd5e1]">
            <label className="flex items-center gap-2.5 cursor-pointer min-h-[32px]">
              <input
                type="checkbox"
                checked={config.require_identity_verification}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, require_identity_verification: e.target.checked }))
                }
                className="h-4 w-4 rounded accent-[#06b6d4]"
              />
              <span>Require verify_identity on sensitive intents</span>
            </label>
            <label className="flex items-center gap-2.5 cursor-pointer min-h-[32px]">
              <input
                type="checkbox"
                checked={config.auto_escalate_disputes}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, auto_escalate_disputes: e.target.checked }))
                }
                className="h-4 w-4 rounded accent-[#06b6d4]"
              />
              <span>Auto-escalate disputes to HITL queue</span>
            </label>
            <label className="flex items-center gap-2.5 cursor-pointer min-h-[32px]">
              <input
                type="checkbox"
                checked={config.enable_policy_double_check}
                onChange={(e) =>
                  setConfig((c) => ({ ...c, enable_policy_double_check: e.target.checked }))
                }
                className="h-4 w-4 rounded accent-[#06b6d4]"
              />
              <span>Enable secondary policy_double_check node</span>
            </label>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="control-pill w-full inline-flex items-center justify-center gap-2 h-11 rounded-lg bg-[#10b981] hover:bg-[#059669] disabled:opacity-60 text-xs font-semibold text-[#052e16] active:scale-[0.98] cursor-pointer transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#34d399]"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            <span>{saving ? "Saving..." : "Save Candidate Version"}</span>
          </button>
        </form>

        <section className="console-panel rounded-xl p-4 sm:p-5 min-w-0">
          <div className="flex items-center justify-between gap-2 mb-4">
            <h2 className="font-display text-base font-semibold text-[#f1f5f9]">
              Registered Graph Versions
            </h2>
            <span className="font-mono-data text-xs text-[#8b9bb0]">{versions.length} total</span>
          </div>

          {loading ? (
            <div className="py-10 text-center text-sm text-[#8b9bb0]">
              <Loader2 className="w-5 h-5 animate-spin mx-auto mb-2 text-[#06b6d4]" />
              Loading versions...
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[740px] text-left text-xs">
                <thead>
                  <tr className="text-[11px] uppercase tracking-wider text-[#8b9bb0] border-b border-[#263040]">
                    <th className="py-2 pr-3">Version</th>
                    <th className="py-2 pr-3">HITL Gate</th>
                    <th className="py-2 pr-3">Identity</th>
                    <th className="py-2 pr-3">RAG / Retries</th>
                    <th className="py-2 pr-3">Tier</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1e2736]">
                  {versions.map((v) => (
                    <tr key={v.version_id} className="align-top">
                      <td className="py-3 pr-3 max-w-[260px]">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-medium text-[#f1f5f9]">{v.label}</span>
                          {v.is_preset && (
                            <span className="control-pill rounded border border-[#334155] bg-[#1a212d] px-1.5 py-0.5 text-[10px] font-mono-data text-[#8b9bb0]">
                              PRESET
                            </span>
                          )}
                        </div>
                        <div className="font-mono-data text-[11px] text-[#8b9bb0] mt-0.5">
                          {v.version_id}
                        </div>
                        {v.description && (
                          <p className="text-[11px] text-[#8b9bb0] mt-1 leading-snug">
                            {v.description}
                          </p>
                        )}
                      </td>
                      <td className="py-3 pr-3 font-mono-data text-[#cbd5e1]">
                        ${(v.config.refund_hitl_threshold_cents / 100).toFixed(0)}
                      </td>
                      <td className="py-3 pr-3 font-mono-data">
                        <span
                          className={
                            v.config.require_identity_verification
                              ? "text-[#34d399]"
                              : "text-[#fb7185]"
                          }
                        >
                          {v.config.require_identity_verification ? "required" : "bypassed"}
                        </span>
                      </td>
                      <td className="py-3 pr-3 font-mono-data text-[#cbd5e1]">
                        {v.config.rag_min_score.toFixed(2)} / {v.config.max_retries}
                      </td>
                      <td className="py-3 pr-3 font-mono-data text-[#22d3ee]">
                        {v.config.model_tier}
                      </td>
                      <td className="py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <Link
                            href={`/?base=${encodeURIComponent(
                              baseline?.version_id ?? v.version_id,
                            )}&cand=${encodeURIComponent(v.version_id)}`}
                            className="control-pill inline-flex items-center gap-1 rounded-md border border-[#334155] bg-[#12171f] px-2.5 py-1.5 text-[11px] text-[#f1f5f9] hover:border-[#06b6d4]"
                          >
                            <GitCompareArrows className="w-3.5 h-3.5 text-[#06b6d4]" />
                            Compare<span className="sr-only"> {v.label}</span>
                          </Link>
                          <button
                            type="button"
                            onClick={() => clonePreset(v)}
                            className="control-pill inline-flex items-center gap-1 rounded-md border border-[#334155] bg-[#0a0d12] px-2.5 py-1.5 text-[11px] text-[#cbd5e1] hover:border-[#64748b] cursor-pointer"
                          >
                            <Copy className="w-3.5 h-3.5" />
                            Clone<span className="sr-only"> {v.label}</span>
                          </button>
                          {!v.is_preset && (
                            <button
                              type="button"
                              onClick={() => void handleDelete(v)}
                              aria-label={`Delete ${v.label}`}
                              className="control-pill inline-flex items-center justify-center rounded-md border border-[#f43f5e]/35 bg-[#f43f5e]/10 p-1.5 text-[#fb7185] hover:bg-[#f43f5e]/20 cursor-pointer"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
