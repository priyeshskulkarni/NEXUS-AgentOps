import type { AuditEventRecord, RbacRolePolicy } from "../types";

interface ComplianceAuditViewProps {
  roles: RbacRolePolicy[];
  auditEvents: AuditEventRecord[];
}

export function ComplianceAuditView({ roles, auditEvents }: ComplianceAuditViewProps) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="panel">
        <h2>Zero-Trust RBAC Capability Matrix</h2>
        <div className="grid-auto">
          {roles.map((policy) => (
            <div key={policy.role} className="step-card">
              <div className="step-header">
                <strong style={{ textTransform: "uppercase" }}>{policy.role}</strong>
                <span
                  className={`badge ${
                    policy.can_approve_actions ? "badge-ok" : "badge-warn"
                  }`}
                >
                  {policy.can_approve_actions ? "HITL Approver" : "No HITL Approve"}
                </span>
              </div>
              <p style={{ margin: "4px 0 8px", fontSize: "0.8rem", color: "var(--muted)" }}>
                {policy.description}
              </p>
              <div className="mono" style={{ fontSize: "0.72rem", color: "var(--cyan)" }}>
                Max Risk: {policy.max_risk_tier.toUpperCase()} · {policy.capabilities.length}{" "}
                capabilities
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <h2>Immutable Security, RBAC &amp; HITL Audit Ledger</h2>
        {auditEvents.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: "0.84rem" }}>
            No compliance audit events logged yet.
          </p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Event ID</th>
                  <th>Type</th>
                  <th>Actor / Role</th>
                  <th>Outcome</th>
                  <th>Run ID</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {auditEvents.slice(0, 40).map((evt) => (
                  <tr key={evt.event_id}>
                    <td className="mono">{evt.event_id}</td>
                    <td className="mono" style={{ color: "var(--cyan)" }}>
                      {evt.event_type}
                    </td>
                    <td className="mono">
                      {evt.actor_id} ({evt.actor_role})
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          evt.outcome.includes("denied") || evt.outcome.includes("blocked")
                            ? "badge-danger"
                            : evt.outcome.includes("pending")
                              ? "badge-warn"
                              : "badge-ok"
                        }`}
                      >
                        {evt.outcome}
                      </span>
                    </td>
                    <td className="mono">{evt.run_id ?? "—"}</td>
                    <td className="mono" style={{ color: "var(--muted)", fontSize: "0.72rem" }}>
                      {JSON.stringify(evt.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
