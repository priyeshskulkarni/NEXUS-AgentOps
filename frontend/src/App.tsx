import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { AgentInventory } from "./components/AgentInventory";
import { ApprovalQueue } from "./components/ApprovalQueue";
import { EvalDashboard } from "./components/EvalDashboard";
import { HeaderBar } from "./components/HeaderBar";
import { TaskConsole } from "./components/TaskConsole";
import { TraceInspector } from "./components/TraceInspector";
import type {
  Agent365Inventory,
  ApprovalRequestRecord,
  EvalReport,
  HealthResponse,
  Role,
  TaskRunResponse,
  TraceSpanRecord,
} from "./types";

type TabId = "console" | "approvals" | "inventory" | "traces" | "evals";

export default function App() {
  const [tab, setTab] = useState<TabId>("console");
  const [role, setRole] = useState<Role>("operator");
  const [provider, setProvider] = useState<string>("ollama");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [activeRun, setActiveRun] = useState<TaskRunResponse | null>(null);
  const [recentRuns, setRecentRuns] = useState<TaskRunResponse[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequestRecord[]>([]);
  const [spans, setSpans] = useState<TraceSpanRecord[]>([]);
  const [inventory, setInventory] = useState<Agent365Inventory | null>(null);
  const [foundrySpec, setFoundrySpec] = useState<Record<string, unknown> | null>(null);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);
  const [loadingTask, setLoadingTask] = useState(false);
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [runningEvals, setRunningEvals] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, r, a, t, inv, spec, ev] = await Promise.all([
        api.getHealth(),
        api.listRuns(),
        api.listApprovals(),
        api.listTraces(),
        api.getAgent365Inventory(),
        api.getFoundrySpec(),
        api.getLatestEvals(),
      ]);
      setHealth(h);
      setRecentRuns(r.runs);
      setApprovals(a.approvals);
      setSpans(t.spans);
      setInventory(inv);
      setFoundrySpec(spec);
      setEvalReport(ev);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach NEXUS-AgentOps API.");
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
    <div className="app-shell">
      <HeaderBar
        role={role}
        provider={provider}
        health={health}
        onRoleChange={setRole}
        onProviderChange={setProvider}
      />

      <nav className="nav-tabs" aria-label="Control plane views">
        <button
          type="button"
          className={`tab-btn ${tab === "console" ? "active" : ""}`}
          onClick={() => setTab("console")}
        >
          Orchestration Console
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === "approvals" ? "active" : ""}`}
          onClick={() => setTab("approvals")}
        >
          HITL Approval Queue
          {pendingApprovals > 0 && <span className="badge badge-warn">{pendingApprovals}</span>}
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === "inventory" ? "active" : ""}`}
          onClick={() => setTab("inventory")}
        >
          Agent 365 Inventory
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === "traces" ? "active" : ""}`}
          onClick={() => setTab("traces")}
        >
          OpenTelemetry Traces ({spans.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === "evals" ? "active" : ""}`}
          onClick={() => setTab("evals")}
        >
          Evaluations
        </button>
      </nav>

      {error && <div className="error-banner">{error}</div>}

      {tab === "console" && (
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
      {tab === "evals" && (
        <EvalDashboard
          report={evalReport}
          running={runningEvals}
          onRunBenchmarks={handleRunEvals}
        />
      )}
    </div>
  );
}
