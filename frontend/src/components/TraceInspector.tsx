import type { TraceSpanRecord } from "../types";

interface TraceInspectorProps {
  spans: TraceSpanRecord[];
  onRefresh: () => void;
}

export function TraceInspector({ spans, onRefresh }: TraceInspectorProps) {
  return (
    <div className="panel">
      <div className="step-header" style={{ marginBottom: 14 }}>
        <h2>OpenTelemetry Distributed Execution Traces</h2>
        <button type="button" className="btn btn-ghost" onClick={onRefresh}>
          Refresh Spans
        </button>
      </div>

      {spans.length === 0 ? (
        <p style={{ color: "var(--muted)" }}>
          No OpenTelemetry spans recorded yet. Run a task to inspect agent, LLM, and MCP spans.
        </p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Span Name</th>
                <th>Run ID</th>
                <th>Duration</th>
                <th>Entra Agent ID / Provider</th>
                <th>Attributes</th>
              </tr>
            </thead>
            <tbody>
              {spans.slice(0, 40).map((span) => (
                <tr key={span.span_id}>
                  <td className="mono" style={{ color: "var(--cyan)" }}>
                    {span.name}
                  </td>
                  <td className="mono">{span.run_id ?? "—"}</td>
                  <td className="mono">{span.duration_ms.toFixed(2)} ms</td>
                  <td className="mono">
                    {String(
                      span.attributes["agent365.agent.id"] ??
                        span.attributes["gen_ai.system"] ??
                        "system"
                    )}
                  </td>
                  <td className="mono" style={{ color: "var(--muted)", fontSize: "0.75rem" }}>
                    {Object.entries(span.attributes)
                      .slice(0, 4)
                      .map(([k, v]) => `${k}=${String(v)}`)
                      .join(" · ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
