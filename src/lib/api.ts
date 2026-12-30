import type {
  CaseInput,
  DiffRun,
  DiffRunListItem,
  GateThresholds,
  GoldenCase,
  GraphVersion,
  GraphVersionConfig,
  MetaInfo,
  TerminalOutcome,
  Verdict,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/$/, "");

class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (typeof errBody.detail === "string" && errBody.detail.trim()) {
        message = errBody.detail;
      }
    } catch {
      // Fallback to HTTP status message
    }
    throw new ApiError(res.status, message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function fetchMeta(): Promise<MetaInfo> {
  return requestJson<MetaInfo>("/api/meta");
}

export async function fetchVersions(): Promise<GraphVersion[]> {
  return requestJson<GraphVersion[]>("/api/versions");
}

export async function createVersion(payload: {
  label: string;
  description: string;
  config: GraphVersionConfig;
}): Promise<GraphVersion> {
  return requestJson<GraphVersion>("/api/versions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateVersion(
  versionId: string,
  payload: {
    label?: string;
    description?: string;
    config?: GraphVersionConfig;
  },
): Promise<GraphVersion> {
  return requestJson<GraphVersion>(`/api/versions/${encodeURIComponent(versionId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteVersion(versionId: string): Promise<void> {
  return requestJson<void>(`/api/versions/${encodeURIComponent(versionId)}`, {
    method: "DELETE",
  });
}

export async function fetchCases(): Promise<GoldenCase[]> {
  return requestJson<GoldenCase[]>("/api/cases");
}

export async function createCase(payload: {
  title: string;
  category: string;
  input: CaseInput;
  required_nodes: string[];
  forbidden_nodes: string[];
  expected_outcome: TerminalOutcome;
  max_steps: number;
}): Promise<GoldenCase> {
  return requestJson<GoldenCase>("/api/cases", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function importCasesJson(rawJson: string): Promise<{
  imported_count: number;
  cases: GoldenCase[];
}> {
  const res = await fetch(`${API_BASE}/api/cases/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: rawJson,
  });
  if (!res.ok) {
    let message = `Import failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody.detail) message = errBody.detail;
    } catch {
      // Keep status text
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as { imported_count: number; cases: GoldenCase[] };
}

export async function deleteCase(caseId: string): Promise<void> {
  return requestJson<void>(`/api/cases/${encodeURIComponent(caseId)}`, {
    method: "DELETE",
  });
}

export async function runDiffSuite(payload: {
  base_version_id: string;
  cand_version_id: string;
  thresholds?: GateThresholds;
}): Promise<DiffRun> {
  return requestJson<DiffRun>("/api/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchRuns(params?: {
  limit?: number;
  offset?: number;
  verdict?: Verdict | "";
}): Promise<DiffRunListItem[]> {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  if (params?.verdict) qs.set("verdict", params.verdict);
  const query = qs.toString();
  return requestJson<DiffRunListItem[]>(`/api/runs${query ? `?${query}` : ""}`);
}

export async function fetchRun(runId: string): Promise<DiffRun> {
  return requestJson<DiffRun>(`/api/runs/${encodeURIComponent(runId)}`);
}

export async function deleteRun(runId: string): Promise<void> {
  return requestJson<void>(`/api/runs/${encodeURIComponent(runId)}`, {
    method: "DELETE",
  });
}

export async function fetchRunExport(
  runId: string,
  format: "junit" | "pr-markdown" | "csv",
): Promise<string> {
  const res = await fetch(
    `${API_BASE}/api/runs/${encodeURIComponent(runId)}/export/${format}`,
    { cache: "no-store" },
  );
  if (!res.ok) {
    throw new ApiError(res.status, `Export failed (${res.status})`);
  }
  return res.text();
}

export function triggerTextDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
