import { useState } from "react";
import type { Role, TaskRunResponse } from "../types";
import {
  QUICK_PRESETS,
  WORKFLOW_EDGES,
  WORKFLOW_NODES,
  type WorkflowEdgeDef,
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

  const executedAgents = new Set<string>(
    activeRun
      ? activeRun.steps.map((s) => s.agent_id)
      : ["security_compliance", "orchestrator", "research", "data_analyst", "automation"]
  );
  const blockedSecurity =
    activeRun?.status === "blocked_security" || activeRun?.status === "denied_rbac";
  const awaitingHitl = activeRun?.status === "awaiting_approval";

  const isNodeActive = (id: string): boolean => {
    if (id === "gateway") return true;
    if (id === "merge" || id === "mcp_vault") return !blockedSecurity;
    return executedAgents.has(id);
  };

  const isEdgeLive = (edge: WorkflowEdgeDef): boolean => {
    if (loading) return true;
    if (blockedSecurity) return edge.id === "e-gw-sec";
    return isNodeActive(edge.from) && isNodeActive(edge.to);
  };

  const selectedNode =
    WORKFLOW_NODES.find((n) => n.id === selectedNodeId) ?? WORKFLOW_NODES[6];
  const selectedStep = activeRun?.steps
    .slice()
    .reverse()
    .find((s) => s.agent_id === selectedNode.id);

  const activeCount = WORKFLOW_NODES.filter((n) => isNodeActive(n.id)).length;
  const idleCount = WORKFLOW_NODES.length - activeCount;

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim() || loading) return;
    await onSubmitTask(prompt.trim());
  };

  return (
    <section className="card-pane" aria-label="Agent Workflow Graph">
      <div className="pane-head">
        <div className="pane-title">
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              background: "var(--emerald)",
            }}
          />
          Workflow Canvas
          <span className="badge badge-ok">LIVE</span>
        </div>
        <button
          type="button"
          className="btn btn-ghost"
          style={{ padding: "4px 10px", fontSize: "0.72rem" }}
          onClick={onToggleFocus}
        >
          {focusMode ? "Exit Focus" : "Focus Mode"}
        </button>
      </div>

      <div className="graph-status-strip">
        <span>
          LangGraph DAG ·{" "}
          <strong style={{ color: "var(--text)" }}>
            {activeRun ? activeRun.run_id : "Ready"}
          </strong>
        </span>
        <div style={{ display: "flex", gap: 12 }}>
          <span style={{ color: "#84c5a2" }}>{activeCount} active</span>
          <span style={{ color: "#e69d84" }}>
            {loading ? "running" : awaitingHitl ? "1 HITL gate" : "0 pending"}
          </span>
          <span style={{ color: "var(--muted)" }}>{idleCount} idle</span>
        </div>
      </div>

      <div className="graph-canvas-wrap">
        <svg
          viewBox="0 0 856 426"
          width="100%"
          style={{ display: "block", minHeight: 375 }}
          role="img"
          aria-label="Minimalist Horizontal Multi-Agent Workflow Canvas"
        >
          {WORKFLOW_EDGES.map((edge, idx) => {
            const live = isEdgeLive(edge);
            const stroke =
              blockedSecurity && edge.id === "e-gw-sec"
                ? "#d46a6a"
                : live
                  ? "#a8a49c"
                  : "#44413c";
            return (
              <g key={edge.id}>
                <path
                  d={edge.path}
                  fill="none"
                  stroke={stroke}
                  strokeWidth={live ? 1.7 : 1.2}
                  strokeOpacity={live ? 0.85 : 0.4}
                />
                {live && (
                  <circle
                    r="2.8"
                    fill={blockedSecurity ? "#d46a6a" : "#d97757"}
                  >
                    <animateMotion
                      dur={`${2.4 + (idx % 3) * 0.45}s`}
                      repeatCount="indefinite"
                      path={edge.path}
                    />
                  </circle>
                )}
              </g>
            );
          })}

          {WORKFLOW_NODES.map((node) => {
            const active = isNodeActive(node.id);
            const isSel = selectedNodeId === node.id;
            const isBlockedNode =
              node.id === "security_compliance" && blockedSecurity;
            const isHitlAction =
              (node.id === "mcp_vault" || node.id === "automation") &&
              awaitingHitl;
            const cardStroke = isBlockedNode
              ? "#d46a6a"
              : isHitlAction
                ? "#d46a6a"
                : isSel
                  ? "#d97757"
                  : active
                    ? "#55524b"
                    : "#383632";
            const portXLeft = node.x;
            const portXRight = node.x + node.w;
            const midY = node.y + node.h / 2;

            const subX = node.x + node.w * 0.36;
            const subY = node.y + node.h;
            const subLabel =
              node.id === "orchestrator" && activeRun
                ? `${activeRun.provider_used}`
                : node.subNode?.label;

            return (
              <g key={node.id}>
                {/* Dashed connector + circular Model/MCP sub-node */}
                {node.subNode && (
                  <g opacity={active ? 1 : 0.42}>
                    <path
                      d={`M ${subX} ${subY} C ${subX} ${subY + 18}, ${node.subNode.cx} ${node.subNode.cy - 34}, ${node.subNode.cx} ${node.subNode.cy - 21}`}
                      fill="none"
                      stroke="#6d6a63"
                      strokeWidth="1.2"
                      strokeDasharray="4 4"
                    />
                    <rect
                      x={subX - 3.5}
                      y={subY - 3.5}
                      width="7"
                      height="7"
                      transform={`rotate(45 ${subX} ${subY})`}
                      fill="#7f7c74"
                    />
                    <text
                      x={(subX + node.subNode.cx) / 2 + 12}
                      y={subY + 16}
                      textAnchor="middle"
                      fill="#8c8981"
                      fontSize="8.5"
                      fontFamily="monospace"
                    >
                      {node.subNode.edgeLabel}
                    </text>
                    <circle
                      cx={node.subNode.cx}
                      cy={node.subNode.cy}
                      r="19"
                      fill="#282724"
                      stroke={active ? "#5e5b54" : "#3a3834"}
                      strokeWidth="1.4"
                    />
                    <text
                      x={node.subNode.cx}
                      y={node.subNode.cy + 4}
                      textAnchor="middle"
                      fill="#ecebe6"
                      fontSize="12"
                    >
                      {node.subNode.icon}
                    </text>
                    <text
                      x={node.subNode.cx}
                      y={node.subNode.cy + 31}
                      textAnchor="middle"
                      fill="#b8b5ad"
                      fontSize="8.5"
                      fontWeight="500"
                    >
                      {subLabel}
                    </text>
                  </g>
                )}

                {/* Main Workflow Node Card */}
                <g
                  className="wf-node-group"
                  opacity={active || isBlockedNode ? 1 : 0.45}
                  onClick={() => setSelectedNodeId(node.id)}
                >
                  {node.kind === "trigger" ? (
                    <path
                      className="wf-node-card"
                      d={`M ${node.x + 26} ${node.y} H ${node.x + node.w - 9} Q ${node.x + node.w} ${node.y} ${node.x + node.w} ${node.y + 9} V ${node.y + node.h - 9} Q ${node.x + node.w} ${node.y + node.h} ${node.x + node.w - 9} ${node.y + node.h} H ${node.x + 26} A 26 29 0 0 1 ${node.x + 26} ${node.y} Z`}
                      fill="#2d2c29"
                      stroke={cardStroke}
                      strokeWidth={isSel ? 1.8 : 1.4}
                    />
                  ) : (
                    <rect
                      className="wf-node-card"
                      x={node.x}
                      y={node.y}
                      width={node.w}
                      height={node.h}
                      rx="9"
                      fill="#2d2c29"
                      stroke={cardStroke}
                      strokeWidth={isBlockedNode || isHitlAction || isSel ? 1.8 : 1.4}
                    />
                  )}

                  {/* Trigger bolt accent */}
                  {node.kind === "trigger" && (
                    <text x={node.x - 14} y={midY + 4} fill="#d97757" fontSize="11">
                      ⚡
                    </text>
                  )}

                  {/* Icon + Title inside card (or centered for compact square cards) */}
                  {node.w <= 80 ? (
                    <>
                      <circle
                        cx={node.x + node.w / 2}
                        cy={midY}
                        r="14"
                        fill={node.iconBg}
                        fillOpacity="0.22"
                      />
                      <text
                        x={node.x + node.w / 2}
                        y={midY + 5}
                        textAnchor="middle"
                        fill={node.iconBg}
                        fontSize="14"
                        fontWeight="700"
                      >
                        {node.icon}
                      </text>
                      <text
                        x={node.x + node.w / 2}
                        y={node.y + node.h + 15}
                        textAnchor="middle"
                        fill="#ecebe6"
                        fontSize="9.5"
                        fontWeight="600"
                      >
                        {node.title}
                      </text>
                      <text
                        x={node.x + node.w / 2}
                        y={node.y + node.h + 26}
                        textAnchor="middle"
                        fill="#8c8981"
                        fontSize="8.2"
                      >
                        {node.subtitle}
                      </text>
                      {isHitlAction && node.id === "mcp_vault" && (
                        <text
                          x={node.x + node.w - 10}
                          y={node.y + node.h - 7}
                          textAnchor="middle"
                          fill="#d46a6a"
                          fontSize="10"
                        >
                          ▲
                        </text>
                      )}
                    </>
                  ) : (
                    <>
                      <circle
                        cx={node.x + 22}
                        cy={midY}
                        r="12"
                        fill={node.iconBg}
                        fillOpacity="0.2"
                      />
                      <text
                        x={node.x + 22}
                        y={midY + 4}
                        textAnchor="middle"
                        fill={node.iconBg}
                        fontSize="12"
                        fontWeight="700"
                      >
                        {node.icon}
                      </text>
                      <text
                        x={node.x + 41}
                        y={midY - 2}
                        fill="#ecebe6"
                        fontSize="10"
                        fontWeight="600"
                      >
                        {node.title}
                      </text>
                      <text
                        x={node.x + 41}
                        y={midY + 11}
                        fill="#8c8981"
                        fontSize="8.3"
                      >
                        {node.subtitle}
                      </text>
                    </>
                  )}

                  {/* Clean n8n-style left & right connector ports */}
                  {node.kind !== "trigger" && (
                    <circle
                      cx={portXLeft}
                      cy={midY}
                      r="3.8"
                      fill="#c5c2ba"
                      stroke="#1d1c1a"
                      strokeWidth="1.2"
                    />
                  )}
                  <circle
                    cx={portXRight}
                    cy={midY}
                    r="3.8"
                    fill="#c5c2ba"
                    stroke="#1d1c1a"
                    strokeWidth="1.2"
                  />
                </g>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="node-inspector-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <span className="badge badge-info">{selectedNode.title}</span>
          <span className="mono" style={{ color: "var(--muted)" }}>
            {selectedNode.entraId}
          </span>
          <span style={{ color: "var(--text-soft)" }}>
            {selectedStep
              ? `${selectedStep.summary} (${selectedStep.duration_ms} ms)`
              : "Select any workflow node to inspect its Entra ID, MCP tools, and execution state."}
          </span>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {awaitingHitl && (
            <button
              type="button"
              className="btn btn-approve"
              style={{ padding: "5px 10px", fontSize: "0.73rem" }}
              onClick={onOpenApprovals}
            >
              Review HITL Gate ({activeRun?.pending_approval?.approval_id})
            </button>
          )}
          {activeRun && (
            <button
              type="button"
              className="btn btn-ghost"
              style={{ padding: "5px 10px", fontSize: "0.73rem" }}
              onClick={onOpenDetails}
            >
              Brief &amp; Charts →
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
            style={{ maxHeight: 148, overflowY: "auto", fontSize: "0.78rem" }}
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
              <span className="mono" style={{ color: "var(--accent)" }}>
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
