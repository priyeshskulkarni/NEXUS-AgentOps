import type { HealthResponse, Role, TaskRunResponse, TraceSpanRecord } from "../types";

interface ResourceGaugesProps {
  provider: string;
  role: Role;
  health: HealthResponse | null;
  activeRun: TaskRunResponse | null;
  spans: TraceSpanRecord[];
  onProviderChange: (provider: string) => void;
}

export function ResourceGauges({
  provider,
  role,
  health,
  activeRun,
  spans,
  onProviderChange,
}: ResourceGaugesProps) {
  const ollama = health?.providers.find((p) => p.provider === "ollama");
  const foundry = health?.providers.find((p) => p.provider === "azure_foundry");

  const tokenTotals = spans.reduce(
    (acc, span) => {
      const inp = Number(span.attributes["gen_ai.usage.input_tokens"] ?? 0);
      const out = Number(span.attributes["gen_ai.usage.output_tokens"] ?? 0);
      return acc + (Number.isFinite(inp) ? inp : 0) + (Number.isFinite(out) ? out : 0);
    },
    0
  );

  const lastLlmSpan = spans.find((s) => s.name.startsWith("llm.inference."));
  const lastTokens = lastLlmSpan
    ? Number(lastLlmSpan.attributes["gen_ai.usage.output_tokens"] ?? 0)
    : 0;
  const lastSecs = lastLlmSpan ? Math.max(lastLlmSpan.duration_ms / 1000, 0.05) : 1;
  const tokPerSec = lastTokens > 0 ? Math.min(999, Math.round(lastTokens / lastSecs)) : 0;

  const totalSegments = 36;
  const activeSegments = Math.min(
    totalSegments,
    Math.max(activeRun ? 10 : 4, Math.round((Math.min(tokPerSec, 120) / 120) * totalSegments))
  );

  const estCost =
    activeRun?.provider_used === "azure_foundry"
      ? (tokenTotals * 0.0000006).toFixed(4)
      : "0.00";

  const providers = [
    {
      id: "ollama",
      label: `Ollama (${ollama?.default_model ?? "qwen2.5:3b"})`,
      dot: ollama?.status === "online" ? "#10b981" : "#f59e0b",
      sub: ollama?.status === "online" ? "Local · Online" : "Offline",
    },
    {
      id: "azure_foundry",
      label: "Azure AI Foundry",
      dot: foundry?.status === "configured" ? "#00d9ff" : "#a855f7",
      sub:
        foundry?.status === "configured"
          ? `${foundry?.deployment ?? "gpt-4o-mini"} · Active`
          : `${foundry?.deployment ?? "gpt-4o-mini"} · Fallback`,
    },
    {
      id: "heuristic",
      label: "Policy Engine",
      dot: "#38bdf8",
      sub: "Deterministic · 0ms",
    },
  ];

  return (
    <section className="card-pane" aria-label="Essential and Resource Gauges">
      <div className="pane-head">
        <div>
          <h2 className="pane-title">Essential &amp; Resource Gauges</h2>
          <div className="pane-sub">
            context/tokens: {tokenTotals.toLocaleString()}/200000
          </div>
        </div>
      </div>

      <div className="gauge-body">
        <div className="radial-wrap">
          <svg
            viewBox="0 0 180 180"
            width="164"
            height="164"
            role="img"
            aria-label="Live token throughput gauge"
          >
            {Array.from({ length: totalSegments }).map((_, idx) => {
              const angle = (idx / totalSegments) * 300 - 240;
              const rad = (angle * Math.PI) / 180;
              const x1 = 90 + Math.cos(rad) * 62;
              const y1 = 90 + Math.sin(rad) * 62;
              const x2 = 90 + Math.cos(rad) * 74;
              const y2 = 90 + Math.sin(rad) * 74;
              const lit = idx < activeSegments;
              const stroke = lit
                ? idx > 26
                  ? "#a855f7"
                  : idx > 14
                    ? "#00d9ff"
                    : "#10b981"
                : "#192742";
              return (
                <line
                  key={idx}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke={stroke}
                  strokeWidth={lit ? 3.2 : 2.2}
                  strokeLinecap="round"
                />
              );
            })}
            <circle
              cx="90"
              cy="90"
              r="52"
              fill="#070d1b"
              stroke="#1a2946"
              strokeWidth="1.2"
            />
            <text
              x="90"
              y="88"
              textAnchor="middle"
              fill="#f8fafc"
              fontSize="24"
              fontWeight="700"
              fontFamily="monospace"
            >
              {tokPerSec}
            </text>
            <text
              x="90"
              y="106"
              textAnchor="middle"
              fill="#6f82a3"
              fontSize="8.5"
              letterSpacing="1.2"
              fontFamily="monospace"
            >
              TOKENS/SEC
            </text>
            <rect
              x="67"
              y="138"
              width="46"
              height="18"
              rx="6"
              fill="#111d36"
              stroke="#253b63"
            />
            <text
              x="90"
              y="150"
              textAnchor="middle"
              fill="#93c5fd"
              fontSize="8.5"
              fontWeight="700"
              fontFamily="monospace"
            >
              {activeRun ? activeRun.provider_used.toUpperCase().slice(0, 6) : "READY"}
            </text>
          </svg>
        </div>

        <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12 }}>
          <div className="metric-row" style={{ marginBottom: 8 }}>
            <span>Token Burn Rate</span>
            <span className="mono" style={{ color: "var(--cyan)" }}>
              {tokenTotals.toLocaleString()} tok
            </span>
          </div>
          <div className="metric-row" style={{ marginBottom: 8 }}>
            <span>COST TOTAL</span>
            <strong style={{ color: "#34d399" }}>${estCost}</strong>
          </div>
          <div className="metric-row">
            <span>GOVERNANCE</span>
            <span className="badge badge-info">{role}</span>
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12 }}>
          <div
            className="nav-section-label"
            style={{ padding: "0 0 8px", fontSize: "0.64rem" }}
          >
            Models &amp; Providers In Use
          </div>
          <div className="model-toggle-list">
            {providers.map((item) => {
              const isOn = provider === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`model-row ${isOn ? "selected" : ""}`}
                  onClick={() => onProviderChange(item.id)}
                >
                  <div style={{ textAlign: "left", minWidth: 0 }}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        fontSize: "0.75rem",
                        fontWeight: 600,
                        color: "var(--text)",
                      }}
                    >
                      <span
                        className="model-dot"
                        style={{
                          background: item.dot,
                          boxShadow: `0 0 8px ${item.dot}`,
                        }}
                      />
                      <span
                        style={{
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {item.label}
                      </span>
                    </div>
                    <div
                      className="mono"
                      style={{
                        fontSize: "0.66rem",
                        color: "var(--muted)",
                        marginLeft: 15,
                        marginTop: 2,
                      }}
                    >
                      {item.sub}
                    </div>
                  </div>
                  <div className={`switch-track ${isOn ? "on" : ""}`}>
                    <div className="switch-thumb" />
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="chain-box">
          <div
            style={{
              fontSize: "0.68rem",
              color: "var(--muted)",
              marginBottom: 4,
            }}
          >
            LangGraph Orchestration Engine
          </div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              color: "#34d399",
              fontSize: "0.74rem",
              fontWeight: 700,
              letterSpacing: "0.06em",
            }}
          >
            <span
              style={{
                width: 7,
                height: 7,
                borderRadius: "50%",
                background: "#10b981",
                boxShadow: "0 0 8px #10b981",
              }}
            />
            ACTIVATED
          </div>
          <div
            style={{
              fontSize: "0.72rem",
              fontWeight: 700,
              marginTop: 6,
              letterSpacing: "0.04em",
            }}
          >
            ZERO-TRUST AGENT CHAINS
          </div>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.7rem",
              color: "var(--muted)",
              lineHeight: 1.45,
            }}
          >
            Live delegation across 5 Entra-identified agents, MCP JSON-RPC 2.0 tools,
            and HITL Adaptive Card approvals.
          </p>
        </div>
      </div>
    </section>
  );
}
