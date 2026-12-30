import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { AgentHandoffGraph } from "./components/AgentHandoffGraph";
import { AgentInventory } from "./components/AgentInventory";
import { ApprovalQueue } from "./components/ApprovalQueue";
import { ComplianceAuditView } from "./components/ComplianceAuditView";
import { EvalDashboard } from "./components/EvalDashboard";
import { LiveStreamTerminal } from "./components/LiveStreamTerminal";
import { ResourceGauges } from "./components/ResourceGauges";
import { SidebarNav, type NavTabId } from "./components/SidebarNav";
import { TaskConsole } from "./components/TaskConsole";
import { TopBar } from "./components/TopBar";
import { TraceInspector } from "./components/TraceInspector";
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

const VIEW_LABELS: Record<NavTabId, string> = {
  dashboard: "Dashboard",
  orchestration: "Orchestration & Charts",
  approvals: "HITL Approvals",
  inventory: "Agent 365 Fleet",
  traces: "OpenTelemetry",
  audit: "Compliance & Audit",
  evals: "Eval Benchmarks",
};

export default function App() {
  const [tab, setTab] = useState<NavTabId>("dashboard");
  const [role, setRole] = useState<Role>("operator");
  const [provider, setProvider] = useState<string>("ollama");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [focusMode, setFocusMode] = useState<boolean>(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [activeRun, setActiveRun] = useState<TaskRunResponse | null>(null);
  const [recentRuns, setRecentRuns] = useState<TaskRunResponse[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequestRecord[]>([]);
  const [spans, setSpans] = useState<TraceSpanRecord[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEventRecord[]>([]);
  const [rbacRoles, setRbacRoles] = useState<RbacRolePolicy[]>([]);
  const [inventory, setInventory] = useState<Agent365Inventory | null>(null);
  const [foundrySpec, setFoundrySpec] = useState<Record<string, unknown> | null>(null);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);

  const [loadingTask, setLoadingTask] = useState(false);
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [runningEvals, setRunningEvals] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, r, a, t, aud, rbac, inv, spec, ev] = await Promise.all([
        api.getHealth(),
        api.listRuns(),
        api.listApprovals(),
        api.listTraces(),
        api.listAudit(),
        api.getRbac(),
        api.getAgent365Inventory(),
        api.getFoundrySpec(),
        api.getLatestEvals(),
      ]);
      setHealth(h);
      setRecentRuns(r.runs);
      setActiveRun((prev) => prev ?? (r.runs[0] ?? null));
      setApprovals(a.approvals);
      setSpans(t.spans);
      setAuditEvents(aud.events);
      setRbacRoles(rbac.roles);
      setInventory(inv);
      setFoundrySpec(spec);
      setEvalReport(ev);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to reach NEXUS-AgentOps API."
      );
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const handleSubmitTask = async (prompt: string) => {
    setLoadingTask(true);
    setError(null);
    try {
      const result = await api.runTask({
        prompt,
        conversation_id: activeRun?.conversation_id ?? null,
        user_id: "priyesh.kulkarni@enterprise.local",
        role,
        provider,
      });
      setActiveRun(result);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workflow execution failed.");
    } finally {
      setLoadingTask(false);
    }
  };

  const handleDecideApproval = async (
    approvalId: string,
    decision: "approved" | "rejected"
  ) => {
    setBusyApprovalId(approvalId);
    setError(null);
    try {
      const updatedRun = await api.decideApproval(approvalId, {
        decision,
        actor_id: "priyesh.approver@enterprise.local",
        actor_role: role,
        note: `Reviewed in NEXUS-AgentOps Control Plane (${decision}).`,
      });
      setActiveRun(updatedRun);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval action failed.");
    } finally {
      setBusyApprovalId(null);
    }
  };

  const handleRunEvals = async () => {
    setRunningEvals(true);
    setError(null);
    try {
      const report = await api.runEvals("heuristic");
      setEvalReport(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation run failed.");
    } finally {
      setRunningEvals(false);
    }
  };

  const pendingApprovals = approvals.filter((a) => a.status === "pending").length;

  return (
    <div className="ops-shell">
      <TopBar
        activeViewLabel={VIEW_LABELS[tab]}
        role={role}
        health={health}
        pendingApprovals={pendingApprovals}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onRoleChange={setRole}
        onOpenApprovals={() => setTab("approvals")}
      />

      <div className="ops-body">
        <SidebarNav
          activeTab={tab}
          pendingApprovals={pendingApprovals}
          spanCount={spans.length}
          agentCount={inventory?.agents.length ?? 5}
          evalPassRate={evalReport?.summary.pass_rate_pct ?? null}
          onSelect={setTab}
        />

        <main style={{ minWidth: 0 }}>
          {error && (
            <div style={{ padding: "12px 14px 0" }}>
              <div className="error-banner">{error}</div>
            </div>
          )}

          {tab === "dashboard" ? (
            <div className={`command-grid ${focusMode ? "focus-mode" : ""}`}>
              {!focusMode && (
                <ResourceGauges
                  provider={provider}
                  role={role}
                  health={health}
                  activeRun={activeRun}
                  spans={spans}
                  onProviderChange={setProvider}
                />
              )}

              <AgentHandoffGraph
                role={role}
                provider={provider}
                activeRun={activeRun}
                loading={loadingTask}
                focusMode={focusMode}
                onToggleFocus={() => setFocusMode((f) => !f)}
                onSubmitTask={handleSubmitTask}
                onOpenApprovals={() => setTab("approvals")}
                onOpenDetails={() => setTab("orchestration")}
              />

              {!focusMode && (
                <LiveStreamTerminal
                  runs={recentRuns}
                  spans={spans}
                  auditEvents={auditEvents}
                  searchQuery={searchQuery}
                  onRefresh={() => void refreshAll()}
                />
              )}
            </div>
          ) : (
            <div className="view-container">
              {tab === "orchestration" && (
                <TaskConsole
                  role={role}
                  provider={provider}
                  activeRun={activeRun}
                  recentRuns={recentRuns}
                  loading={loadingTask}
                  onSubmitTask={handleSubmitTask}
                  onSelectRun={setActiveRun}
                  onJumpToApprovals={() => setTab("approvals")}
                />
              )}
              {tab === "approvals" && (
                <ApprovalQueue
                  approvals={approvals}
                  role={role}
                  busyId={busyApprovalId}
                  onDecide={handleDecideApproval}
                />
              )}
              {tab === "inventory" && (
                <AgentInventory inventory={inventory} foundrySpec={foundrySpec} />
              )}
              {tab === "traces" && (
                <TraceInspector spans={spans} onRefresh={() => void refreshAll()} />
              )}
              {tab === "audit" && (
                <ComplianceAuditView roles={rbacRoles} auditEvents={auditEvents} />
              )}
              {tab === "evals" && (
                <EvalDashboard
                  report={evalReport}
                  running={runningEvals}
                  onRunBenchmarks={handleRunEvals}
                />
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
