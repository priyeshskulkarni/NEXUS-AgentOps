export type NavTabId =
  | "dashboard"
  | "orchestration"
  | "approvals"
  | "inventory"
  | "traces"
  | "audit"
  | "evals";

interface SidebarNavProps {
  activeTab: NavTabId;
  pendingApprovals: number;
  spanCount: number;
  agentCount: number;
  evalPassRate: number | null;
  onSelect: (tab: NavTabId) => void;
}

export function SidebarNav({
  activeTab,
  pendingApprovals,
  spanCount,
  agentCount,
  evalPassRate,
  onSelect,
}: SidebarNavProps) {
  return (
    <aside className="sidebar" aria-label="Primary navigation">
      <div>
        <div className="nav-section-label">Core</div>
        <button
          type="button"
          className={`nav-item ${activeTab === "dashboard" ? "active" : ""}`}
          onClick={() => onSelect("dashboard")}
        >
          <span className="nav-item-left">
            <span>⊞</span>
            <span>Dashboard</span>
          </span>
          <span className="nav-tag nav-tag-cyan">LIVE</span>
        </button>

        <button
          type="button"
          className={`nav-item ${activeTab === "orchestration" ? "active" : ""}`}
          onClick={() => onSelect("orchestration")}
        >
          <span className="nav-item-left">
            <span>⇄</span>
            <span>Orchestration</span>
          </span>
        </button>

        <button
          type="button"
          className={`nav-item ${activeTab === "approvals" ? "active" : ""}`}
          onClick={() => onSelect("approvals")}
        >
          <span className="nav-item-left">
            <span>⛨</span>
            <span>HITL Approvals</span>
          </span>
          {pendingApprovals > 0 && (
            <span className="nav-tag nav-tag-red">{pendingApprovals}</span>
          )}
        </button>

        <button
          type="button"
          className={`nav-item ${activeTab === "inventory" ? "active" : ""}`}
          onClick={() => onSelect("inventory")}
        >
          <span className="nav-item-left">
            <span>◈</span>
            <span>Agent 365 Fleet</span>
          </span>
          <span className="nav-tag nav-tag-cyan">{agentCount}</span>
        </button>

        <div className="nav-section-label" style={{ marginTop: 10 }}>
          Insights &amp; Governance
        </div>

        <button
          type="button"
          className={`nav-item ${activeTab === "traces" ? "active" : ""}`}
          onClick={() => onSelect("traces")}
        >
          <span className="nav-item-left">
            <span>∿</span>
            <span>OpenTelemetry</span>
          </span>
          <span className="nav-tag nav-tag-amber">{spanCount}</span>
        </button>

        <button
          type="button"
          className={`nav-item ${activeTab === "audit" ? "active" : ""}`}
          onClick={() => onSelect("audit")}
        >
          <span className="nav-item-left">
            <span>✓</span>
            <span>Compliance &amp; Audit</span>
          </span>
        </button>

        <button
          type="button"
          className={`nav-item ${activeTab === "evals" ? "active" : ""}`}
          onClick={() => onSelect("evals")}
        >
          <span className="nav-item-left">
            <span>✦</span>
            <span>Eval Benchmarks</span>
          </span>
          <span className="nav-tag nav-tag-purple">AI</span>
        </button>
      </div>

      <div className="sidebar-footer">
        <div className="sidebar-footer-status">
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              background: "#10b981",
              boxShadow: "0 0 8px #10b981",
            }}
          />
          System Online
        </div>
        <div className="sidebar-footer-metrics">
          <div>
            Agents
            <strong>
              {agentCount}/{agentCount}
            </strong>
          </div>
          <div style={{ textAlign: "right" }}>
            Eval Score
            <strong>{evalPassRate !== null ? `${evalPassRate}%` : "100%"}</strong>
          </div>
        </div>
      </div>
    </aside>
  );
}
