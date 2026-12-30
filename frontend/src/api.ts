import type {
  Agent365Inventory,
  ApprovalRequestRecord,
  AuditEventRecord,
  EvalReport,
  HealthResponse,
  RbacRolePolicy,
  Role,
  TaskRunResponse,
  TraceSpanRecord,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`HTTP ${res.status}: ${body}`);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/health"),

  runTask: (payload: {
    prompt: string;
    conversation_id?: string | null;
    user_id: string;
    role: Role;
    provider: string;
    model?: string | null;
  }) =>
    requestJson<TaskRunResponse>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listRuns: () =>
    requestJson<{ count: number; runs: TaskRunResponse[] }>("/api/v1/runs?limit=25"),

  listApprovals: () =>
    requestJson<{ count: number; approvals: ApprovalRequestRecord[] }>(
      "/api/v1/approvals?limit=50"
    ),

  decideApproval: (
    approvalId: string,
    payload: {
      decision: "approved" | "rejected";
      actor_id: string;
      actor_role: Role;
      note: string;
    }
  ) =>
    requestJson<TaskRunResponse>(`/api/v1/approvals/${approvalId}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listTraces: (runId?: string) =>
    requestJson<{ count: number; spans: TraceSpanRecord[] }>(
      runId ? `/api/v1/traces?run_id=${encodeURIComponent(runId)}` : "/api/v1/traces?limit=100"
    ),

  listAudit: () =>
    requestJson<{ count: number; events: AuditEventRecord[] }>("/api/v1/audit?limit=80"),

  getRbac: () =>
    requestJson<{ roles: RbacRolePolicy[] }>("/api/v1/governance/rbac"),

  getAgent365Inventory: () =>
    requestJson<Agent365Inventory>("/api/v1/governance/agent365/inventory"),

  getFoundrySpec: () =>
    requestJson<Record<string, unknown>>("/api/v1/governance/foundry/agent-spec"),

  getLatestEvals: () => requestJson<EvalReport>("/api/v1/evaluations/latest"),

  runEvals: (provider: string) =>
    requestJson<EvalReport>(`/api/v1/evaluations/run?provider=${encodeURIComponent(provider)}`, {
      method: "POST",
    }),
};
