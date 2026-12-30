import type { HealthResponse, Role } from "../types";

interface TopBarProps {
  activeViewLabel: string;
  role: Role;
  health: HealthResponse | null;
  pendingApprovals: number;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onRoleChange: (role: Role) => void;
  onOpenApprovals: () => void;
}

export function TopBar({
  activeViewLabel,
  role,
  health,
  pendingApprovals,
  searchQuery,
  onSearchChange,
  onRoleChange,
  onOpenApprovals,
}: TopBarProps) {
  const ollama = health?.providers.find((p) => p.provider === "ollama");
  const operational = health?.status === "healthy";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <div className="brand-lockup">
          <div className="brand-orb" aria-hidden="true">
            NX
          </div>
          <div>
            <div className="brand-name">NEXUS AgentOps</div>
            <div className="brand-pro">PRO · ENTERPRISE</div>
          </div>
        </div>

        <div className="breadcrumb">
          <span>AgentOps</span>
          <span>/</span>
          <strong>{activeViewLabel}</strong>
          <span className="pill-env">
            {health?.environment?.toUpperCase() ?? "DEV"}
          </span>
        </div>
      </div>

      <div className="topbar-search">
        <span className="search-icon" aria-hidden="true">
          ⌕
        </span>
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search agents, traces, logs, policies..."
          aria-label="Search agents, traces, logs"
        />
        <span className="kbd-hint">⌘K</span>
      </div>

      <div className="topbar-right">
        <span className="status-pill live-dot">Live</span>
        <span
          className="status-pill"
          style={
            ollama?.status === "online"
              ? undefined
              : {
                  borderColor: "rgba(245, 158, 11, 0.4)",
                  background: "rgba(245, 158, 11, 0.1)",
                  color: "#fbbf24",
                }
          }
        >
          {operational
            ? ollama?.status === "online"
              ? "All Systems Operational"
              : "API Online · Ollama Standby"
            : "Connecting..."}
        </span>

        <select
          className="role-select-top"
          aria-label="Active RBAC Role"
          value={role}
          onChange={(e) => onRoleChange(e.target.value as Role)}
        >
          <option value="viewer">Role: Viewer</option>
          <option value="analyst">Role: Analyst</option>
          <option value="operator">Role: Operator</option>
          <option value="admin">Role: Admin</option>
        </select>

        <button
          type="button"
          className="bell-btn"
          title="Pending HITL Approvals"
          onClick={onOpenApprovals}
        >
          🔔
          {pendingApprovals > 0 && (
            <span className="bell-count">{pendingApprovals}</span>
          )}
        </button>

        <div className="avatar-pill" title="Priyesh Shailesh Kulkarni">
          PK
        </div>
      </div>
    </header>
  );
}
