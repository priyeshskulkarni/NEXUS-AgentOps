import type { EvalReport } from "../types";

interface EvalDashboardProps {
  report: EvalReport | null;
  running: boolean;
  onRunBenchmarks: () => Promise<void>;
}

export function EvalDashboard({ report, running, onRunBenchmarks }: EvalDashboardProps) {
  return (
    <div className="panel">
      <div className="step-header" style={{ marginBottom: 14 }}>
        <h2>Automated Agent Evaluation &amp; Security Benchmarks</h2>
        <button
          type="button"
          className="btn btn-primary"
          disabled={running}
          onClick={onRunBenchmarks}
        >
          {running ? "Running Benchmark Suite..." : "Run Evaluation Suite"}
        </button>
      </div>

      {!report ? (
        <p style={{ color: "var(--muted)" }}>Click Run Evaluation Suite to compute benchmark scores.</p>
      ) : (
        <>
          <div className="kpi-strip">
            <div className="kpi-card">
              <div className="kpi-label">Pass Rate</div>
              <div className="kpi-value" style={{ color: "var(--emerald)" }}>
                {report.summary.pass_rate_pct}%
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Passed / Total</div>
              <div className="kpi-value">
                {report.summary.passed} / {report.summary.total_cases}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Avg Latency</div>
              <div className="kpi-value">{report.summary.avg_latency_ms} ms</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Provider</div>
              <div className="kpi-value" style={{ fontSize: "1rem" }}>
                {report.provider_requested}
              </div>
            </div>
          </div>

          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Category</th>
                  <th>Scenario</th>
                  <th>Outcome</th>
                  <th>Latency</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                {report.results.map((item) => (
                  <tr key={item.case_id}>
                    <td className="mono">{item.case_id}</td>
                    <td className="mono" style={{ color: "var(--cyan)" }}>
                      {item.category}
                    </td>
                    <td>{item.description}</td>
                    <td className="mono">{item.actual_status}</td>
                    <td className="mono">{item.latency_ms} ms</td>
                    <td>
                      <span className={`badge ${item.passed ? "badge-ok" : "badge-danger"}`}>
                        {item.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
