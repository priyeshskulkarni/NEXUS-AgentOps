import { useState } from "react";
import type { Agent365Inventory } from "../types";

interface AgentInventoryProps {
  inventory: Agent365Inventory | null;
  foundrySpec: Record<string, unknown> | null;
}

export function AgentInventory({ inventory, foundrySpec }: AgentInventoryProps) {
  const [showFoundryJson, setShowFoundryJson] = useState(false);

  if (!inventory) {
    return <div className="panel">Loading Microsoft Agent 365 fleet inventory...</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="panel">
        <div className="step-header">
          <h2>Microsoft Agent 365 &amp; Entra Agent ID Fleet Inventory</h2>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => setShowFoundryJson((prev) => !prev)}
          >
            {showFoundryJson ? "Hide Foundry Spec JSON" : "Inspect Microsoft Foundry Agent Spec"}
          </button>
        </div>

        <div className="kpi-strip" style={{ marginTop: 12 }}>
          <div className="kpi-card">
            <div className="kpi-label">Registered Agents</div>
            <div className="kpi-value">{inventory.agents.length}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Telemetry Standard</div>
            <div className="kpi-value" style={{ fontSize: "0.95rem" }}>
              OpenTelemetry GenAI
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Local Span Capture</div>
            <div className="kpi-value" style={{ color: "var(--emerald)" }}>
              ACTIVE
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">OTLP Cloud Export</div>
            <div className="kpi-value" style={{ fontSize: "0.95rem", color: "var(--amber)" }}>
              {inventory.telemetry.otlp_export_active ? "CONFIGURED" : "ENDPOINT OPTIONAL"}
            </div>
          </div>
        </div>

        {showFoundryJson && foundrySpec && (
          <div style={{ marginBottom: 16 }}>
            <h3>Exportable Microsoft Foundry Agent Spec (HostedMCPTool + Activity Protocol)</h3>
            <pre className="response-box mono" style={{ maxHeight: 320, overflow: "auto" }}>
              {JSON.stringify(foundrySpec, null, 2)}
            </pre>
          </div>
        )}

        <div className="grid-auto">
          {inventory.agents.map((agent) => (
            <div key={agent.agent_id} className="step-card">
              <div className="step-header">
                <strong>{agent.display_name}</strong>
                <span className="badge badge-ok">{agent.lifecycle_state}</span>
              </div>
              <div className="mono" style={{ color: "var(--cyan)", marginBottom: 6 }}>
                {agent.entra_agent_id} · {agent.blueprint_id}
              </div>
              <p style={{ fontSize: "0.84rem", color: "#cbd5e1", margin: "0 0 10px" }}>
                {agent.description}
              </p>
              <div className="mono" style={{ fontSize: "0.76rem", color: "var(--muted)" }}>
                <div>Sponsor: {agent.human_sponsor}</div>
                <div>Policy: {agent.conditional_access_policy}</div>
                <div>
                  MCP Tools:{" "}
                  {agent.allowed_mcp_tools.length > 0
                    ? agent.allowed_mcp_tools.join(", ")
                    : "None (Coordination only)"}
                </div>
                <div>Protocols: {agent.protocols.join(", ")}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
