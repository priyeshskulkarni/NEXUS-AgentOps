import type { ApprovalRequestRecord, Role } from "../types";

interface ApprovalQueueProps {
  approvals: ApprovalRequestRecord[];
  role: Role;
  busyId: string | null;
  onDecide: (approvalId: string, decision: "approved" | "rejected") => Promise<void>;
}

export function ApprovalQueue({ approvals, role, busyId, onDecide }: ApprovalQueueProps) {
  const canApprove = role === "operator" || role === "admin";
  const pendingCount = approvals.filter((a) => a.status === "pending").length;

  return (
    <div className="panel">
      <div className="step-header" style={{ marginBottom: 14 }}>
        <h2>Human-in-the-Loop (HITL) Sensitive Action Queue</h2>
        <span className={`badge ${pendingCount > 0 ? "badge-warn" : "badge-ok"}`}>
          {pendingCount} Pending Approvals
        </span>
      </div>

      {!canApprove && (
        <div className="error-banner">
          Current RBAC role <strong>{role}</strong> is read-only for HITL approvals. Switch to{" "}
          <strong>Operator</strong> or <strong>Admin</strong> in the header to approve or reject actions.
        </div>
      )}

      {approvals.length === 0 ? (
        <p style={{ color: "var(--muted)" }}>
          No sensitive automation requests yet. Submit an incident escalation workflow in the Orchestration Console to see the HITL approval gate in action.
        </p>
      ) : (
        approvals.map((item) => (
          <div key={item.approval_id} className="step-card">
            <div className="step-header">
              <div>
                <strong>{item.tool_name}</strong>{" "}
                <span className="mono" style={{ color: "var(--cyan)" }}>
                  ({item.approval_id})
                </span>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <span className="badge badge-danger">Risk: {item.risk_tier}</span>
                <span
                  className={`badge ${
                    item.status === "pending"
                      ? "badge-warn"
                      : item.status === "approved"
                        ? "badge-ok"
                        : "badge-danger"
                  }`}
                >
                  {item.status}
                </span>
              </div>
            </div>

            <p style={{ margin: "6px 0", fontSize: "0.88rem" }}>{item.reason}</p>
            <div className="mono" style={{ color: "var(--muted)", marginBottom: 8 }}>
              Run: {item.run_id} · Agent: {item.entra_agent_id} · Requester: {item.requested_by} (
              {item.requester_role})
            </div>

            <pre className="response-box mono" style={{ fontSize: "0.78rem", marginBottom: 10 }}>
              {JSON.stringify(item.payload, null, 2)}
            </pre>

            {item.status === "pending" ? (
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-approve"
                  disabled={!canApprove || busyId === item.approval_id}
                  onClick={() => onDecide(item.approval_id, "approved")}
                >
                  {busyId === item.approval_id ? "Executing..." : "Approve & Resume Workflow"}
                </button>
                <button
                  type="button"
                  className="btn btn-reject"
                  disabled={!canApprove || busyId === item.approval_id}
                  onClick={() => onDecide(item.approval_id, "rejected")}
                >
                  Reject Action
                </button>
              </div>
            ) : (
              <div className="mono" style={{ color: "var(--muted)" }}>
                Decided by {item.decided_by} ({item.decider_role}) — {item.decision_note || "Recorded in audit ledger"}
              </div>
            )}
          </div>
        ))
      )}
    </div>
  );
}
