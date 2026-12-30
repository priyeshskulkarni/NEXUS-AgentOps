import { useState } from "react";
import type { Role, TaskRunResponse } from "../types";
import {
  QUICK_PRESETS,
  TOPOLOGY_EDGES,
  TOPOLOGY_NODES,
  type EdgeDef,
} from "./topologyData";

interface AgentHandoffGraphProps {
  role: Role;
  provider: string;
  activeRun: TaskRunResponse | null;
  loading: boolean;
  focusMode: boolean;
  onToggleFocus: () => void;
  onSubmitTask: (prompt: string) => Promise<void>;
  onOpenApprovals: () => void;
  onOpenDetails: () => void;
}

export function AgentHandoffGraph({
  role,
  provider,
  activeRun,
  loading,
  focusMode,
  onToggleFocus,
  onSubmitTask,
  onOpenApprovals,
  onOpenDetails,
}: AgentHandoffGraphProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string>("orchestrator");
  const [prompt, setPrompt] = useState<string>(QUICK_PRESETS[0].prompt);

  const executedAgentIds = new Set<string>(
    activeRun
      ? activeRun.steps.map((s) => s.agent_id)
      : ["security_compliance", "orchestrator", "research", "data_analyst", "automation"]
  );
  const blockedSecurity =
    activeRun?.status === "blocked_security" || activeRun?.status === "denied_rbac";
  const awaitingHitl = activeRun?.status === "awaiting_approval";

  const isNodeActive = (id: string): boolean => {
    if (id === "gateway") return true;
    if (id === "mcp_vault") {
      return (
        !blockedSecurity &&
        (executedAgentIds.has("research") ||
          executedAgentIds.has("data_analyst") ||
          executedAgentIds.has("automation"))
      );
    }
    return executedAgentIds.has(id);
  };

  const isEdgeLive = (edge: EdgeDef): boolean => {
    if (loading) return true;
    if (blockedSecurity) {
      return edge.id === "e-gw-sec";
    }
    return isNodeActive(edge.from) && isNodeActive(edge.to);
  };

  const selectedNode =
    TOPOLOGY_NODES.find((n) => n.id === selectedNodeId) ?? TOPOLOGY_NODES[2];
  const selectedStep = activeRun?.steps
    .slice()
    .reverse()
    .find((s) => s.agent_id === selectedNode.id);

  const activeCount = TOPOLOGY_NODES.filter((n) => isNodeActive(n.id)).length;
  const idleCount = TOPOLOGY_NODES.length - activeCount;

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim() || loading) return;
    await onSubmitTask(prompt.trim());
  };

  return (
    <section className="card-pane" aria-label="Agent Hand-off Topology">
      <div className="pane-head">
        <div className="pane-title">
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              background: "#00d9ff",
              boxShadow: "0 0 10px #00d9ff",
            }}
          />
          Agent Hand-off
          <span className="badge badge-ok">LIVE</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ padding: "4px 10px", fontSize: "0.72rem" }}
            onClick={onToggleFocus}
          >
            {focusMode ? "Exit Focus" : "Focus Mode"}
          </button>
        </div>
      </div>

      <div className="graph-status-strip">
        <span>
          Agent Status/Context ·{" "}
          <strong style={{ color: "var(--text)" }}>
            {activeRun ? activeRun.run_id : "Standby Topology"}
          </strong>
        </span>
        <div style={{ display: "flex", gap: 12 }}>
          <span style={{ color: "#34d399" }}>● {activeCount} active</span>
          <span style={{ color: "#38bdf8" }}>
            {loading ? "2 processing" : awaitingHitl ? "1 HITL paused" : "0 processing"}
          </span>
          <span style={{ color: "#f59e0b" }}>{idleCount} idle</span>
        </div>
      </div>

      <div className="graph-canvas-wrap">
        <svg
          viewBox="0 0 700 412"
          width="100%"
          style={{ display: "block", minHeight: 370 }}
          role="img"
          aria-label="Live Multi-Agent Hand-off Topology Graph"
        >
          <defs>
            <filter id="neonGlow" x="-40%" y="-40%" width="180%" height="180%">
              <feGaussianBlur stdDeviation="4.5" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
            <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#00d9ff" stopOpacity="0.1" />
              <stop offset="100%" stopColor="#050912" stopOpacity="0" />
            </radialGradient>
          </defs>

          <rect x="0" y="0" width="700" height="412" fill="url(#centerGlow)" />

          {TOPOLOGY_EDGES.map((edge, idx) => {
            const live = isEdgeLive(edge);
            return (
              <g key={edge.id}>
                <path
                  d={edge.path}
                  fill="none"
                  stroke={live ? edge.color : "#1e2e4d"}
                  strokeWidth={live ? 2.1 : 1.1}
                  strokeOpacity={live ? 0.65 : 0.35}
                  className={live ? "animated-edge" : undefined}
                />
                {live && (
                  <circle r="3.4" fill={edge.color} filter="url(#neonGlow)">
                    <animateMotion
                      dur={`${2.1 + (idx % 4) * 0.45}s`}
                      repeatCount="indefinite"
                      path={edge.path}
                    />
                  </circle>
                )}
              </g>
            );
          })}

          {TOPOLOGY_NODES.map((node) => {
            const active = isNodeActive(node.id);
            const isSelected = selectedNodeId === node.id;
            const isAlert =
              (node.id === "security_compliance" && blockedSecurity) ||
              (node.id === "automation" && awaitingHitl);
            const ringColor =
              node.id === "security_compliance" && blockedSecurity
                ? "#ef4444"
                : node.color;

            return (
              <g
                key={node.id}
                className="graph-node-group"
                transform={`translate(${node.x}, ${node.y})`}
                onClick={() => setSelectedNodeId(node.id)}
              >
                <circle
                  className="node-outer-halo"
                  r={isSelected ? 40 : 35}
                  fill={ringColor}
                  fillOpacity={active ? 0.14 : 0.04}
                  stroke={ringColor}
                  strokeOpacity={active ? 0.38 : 0.15}
                  strokeWidth={isSelected ? 1.8 : 1}
                  filter="url(#neonGlow)"
                />
                <circle
                  r="26"
                  fill="#060c19"
                  stroke={ringColor}
                  strokeWidth={active ? 2.6 : 1.4}
                  strokeOpacity={active ? 0.95 : 0.4}
                  filter={active ? "url(#neonGlow)" : undefined}
                />
                <circle
                  r="19"
                  fill={ringColor}
                  fillOpacity={active ? 0.16 : 0.05}
                  stroke={ringColor}
                  strokeOpacity={0.35}
                  strokeWidth="1"
                />
                <circle
                  cx="19"
                  cy="-17"
                  r="4.5"
                  fill={isAlert ? "#ef4444" : active ? "#10b981" : "#475569"}
                  stroke="#050912"
                  strokeWidth="1.5"
                />
                <text
                  y="5"
                  textAnchor="middle"
                  fill={active ? "#f8fafc" : "#64748b"}
                  fontSize="14"
                  fontWeight="700"
                >
                  {node.icon}
                </text>
                <text
                  y="49"
                  textAnchor="middle"
                  fill={active ? "#e2e8f0" : "#64748b"}
                  fontSize="9.5"
                  fontWeight="700"
                  letterSpacing="0.8"
                  fontFamily="monospace"
                >
                  {node.label}
                </text>
                <text
                  y="62"
                  textAnchor="middle"
                  fill="#6f82a3"
                  fontSize="8.2"
                  fontFamily="monospace"
                >
                  {node.sub}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="node-inspector-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <span
            className="badge badge-info"
            style={{ borderColor: selectedNode.color, color: selectedNode.color }}
          >
            {selectedNode.label}
          </span>
          <span className="mono" style={{ color: "var(--muted)" }}>
            {selectedNode.entraId}
          </span>
          <span style={{ color: "var(--text-soft)" }}>
            {selectedStep
              ? `${selectedStep.summary} (${selectedStep.duration_ms} ms)`
              : "Click any orbital node to inspect its Entra ID, MCP tools, and live execution state."}
          </span>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {awaitingHitl && (
            <button
              type="button"
              className="btn btn-approve"
              style={{ padding: "5px 10px", fontSize: "0.74rem" }}
              onClick={onOpenApprovals}
            >
              Review HITL Gate ({activeRun?.pending_approval?.approval_id})
            </button>
          )}
          {activeRun && (
            <button
              type="button"
              className="btn btn-ghost"
              style={{ padding: "5px 10px", fontSize: "0.74rem" }}
              onClick={onOpenDetails}
            >
              View Brief &amp; Charts →
            </button>
          )}
        </div>
      </div>

      <div className="command-dock">
        <div className="preset-strip">
          {QUICK_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className="preset-pill"
              onClick={() => setPrompt(p.prompt)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <form className="prompt-row" onSubmit={handleRun}>
          <input
            type="text"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Dispatch an enterprise multi-agent workflow..."
            aria-label="Enterprise workflow prompt"
          />
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Orchestrating..." : `Run (${provider} · ${role})`}
          </button>
        </form>

        {activeRun && (
          <div
            className="response-box"
            style={{ maxHeight: 155, overflowY: "auto", fontSize: "0.78rem" }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: 6,
                gap: 8,
              }}
            >
              <span className="mono" style={{ color: "var(--cyan)" }}>
                {activeRun.run_id} · {activeRun.provider_used} / {activeRun.model_used}
              </span>
              <span
                className={`badge ${
                  activeRun.status === "completed"
                    ? "badge-ok"
                    : activeRun.status === "awaiting_approval"
                      ? "badge-warn"
                      : "badge-danger"
                }`}
              >
                {activeRun.status}
              </span>
            </div>
            {activeRun.final_response}
          </div>
        )}
      </div>
    </section>
  );
}
