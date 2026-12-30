import type { HealthResponse, Role } from "../types";

interface HeaderBarProps {
  role: Role;
  provider: string;
  health: HealthResponse | null;
  onRoleChange: (role: Role) => void;
  onProviderChange: (provider: string) => void;
}

export function HeaderBar({
  role,
  provider,
  health,
  onRoleChange,
  onProviderChange,
}: HeaderBarProps) {
  const ollama = health?.providers.find((p) => p.provider === "ollama");
  const foundry = health?.providers.find((p) => p.provider === "azure_foundry");

  return (
    <header className="header-bar">
      <div>
        <h1 className="brand-title">
          <span className="brand-dot" />
          NEXUS-AgentOps
          <span className="badge badge-info">v1.0 Enterprise Control Plane</span>
        </h1>
        <p className="brand-sub">
          LangGraph Multi-Agent Orchestrator · MCP JSON-RPC 2.0 · Zero-Trust RBAC &amp; HITL · Microsoft Agent 365 / Foundry / Copilot Studio Ready
        </p>
      </div>

      <div className="header-controls">
        <div className="control-group">
          <label htmlFor="rbac-role">Active RBAC Role</label>
          <select
            id="rbac-role"
            value={role}
            onChange={(e) => onRoleChange(e.target.value as Role)}
          >
            <option value="viewer">Viewer (Read-Only)</option>
            <option value="analyst">Analyst (Research + Data)</option>
            <option value="operator">Operator (Automation + HITL)</option>
            <option value="admin">Admin (Full Governance)</option>
          </select>
        </div>

        <div className="control-group">
          <label htmlFor="model-provider">LLM Provider Route</label>
          <select
            id="model-provider"
            value={provider}
            onChange={(e) => onProviderChange(e.target.value)}
          >
            <option value="ollama">Ollama Local (Verified)</option>
            <option value="azure_foundry">Azure AI Foundry (Auto-Fallback)</option>
            <option value="heuristic">Deterministic Policy Engine</option>
          </select>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span
            className={`badge ${ollama?.status === "online" ? "badge-ok" : "badge-warn"}`}
          >
            Ollama: {ollama?.status ?? "checking"}
          </span>
          <span
            className={`badge ${foundry?.status === "configured" ? "badge-ok" : "badge-violet"}`}
          >
            Foundry: {foundry?.status === "configured" ? "configured" : "creds needed"}
          </span>
        </div>
      </div>
    </header>
  );
}
