"""Data Analyst Agent: queries operational telemetry via MCP and builds chart specs."""

from __future__ import annotations

import time
from typing import Any

from backend.agents.base import BaseSpecialistAgent
from backend.mcp.client import GovernedMCPClient
from backend.models import AgentStepRecord, ChartPoint, ChartSpec, Role
from backend.telemetry import get_tracer


class DataAnalystAgent(BaseSpecialistAgent):
    """Performs KPI aggregation, anomaly detection, and structured chart generation via MCP."""

    agent_id = "data_analyst"

    def __init__(self, mcp_client: GovernedMCPClient | None = None) -> None:
        self.mcp = mcp_client or GovernedMCPClient()

    def run(
        self,
        prompt: str,
        role: Role,
        run_id: str,
        step_index: int,
    ) -> tuple[dict[str, Any], list[ChartSpec], AgentStepRecord]:
        started = time.perf_counter()
        tracer = get_tracer()
        region = self._extract_region(prompt)

        with tracer.start_as_current_span("agent.data_analyst.execute") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)

            metrics_args: dict[str, Any] = {}
            if region:
                metrics_args["region"] = region

            metrics = self.mcp.call_tool(
                tool_name="query_operational_metrics",
                arguments=metrics_args,
                role=role,
                run_id=run_id,
                entra_agent_id=self.blueprint.entra_agent_id,
            )
            anomaly_report = self.mcp.call_tool(
                tool_name="detect_metric_anomalies",
                arguments={"z_threshold": 1.8},
                role=role,
                run_id=run_id,
                entra_agent_id=self.blueprint.entra_agent_id,
            )

            anomalies = anomaly_report.get("anomalies", [])
            anomaly_keys = {(a["month"], a["region"]) for a in anomalies}
            rows = metrics.get("rows", [])

            spend_chart = ChartSpec(
                chart_id="cloud-spend-trend",
                title="Monthly Cloud Spend & Anomaly Detection",
                subtitle=(
                    f"Filtered region: {region}"
                    if region
                    else "Cross-region monthly cloud spend (USD)"
                ),
                chart_type="bar",
                x_label="Month / Region",
                y_label="Cloud Spend (USD)",
                unit="USD",
                points=[
                    ChartPoint(
                        label=f"{r['month'][5:]} {r['region']}",
                        value=float(r["cloud_spend_usd"]),
                        secondary_value=float(r["avg_latency_ms"]),
                        anomaly=(r["month"], r["region"]) in anomaly_keys,
                    )
                    for r in rows[-9:]
                ],
            )

            latency_chart = ChartSpec(
                chart_id="latency-sla-chart",
                title="Latency vs SLA Threshold (450 ms)",
                subtitle="Highlighted bars exceed enterprise SLA latency policy (POL-OPS-004)",
                chart_type="bar",
                x_label="Month / Region",
                y_label="Avg Latency (ms)",
                unit="ms",
                points=[
                    ChartPoint(
                        label=f"{r['month'][5:]} {r['region']}",
                        value=float(r["avg_latency_ms"]),
                        secondary_value=float(r["error_rate_pct"]),
                        anomaly=float(r["avg_latency_ms"]) > 450.0,
                    )
                    for r in rows[-9:]
                ],
            )

            charts = [spend_chart, latency_chart]
            result = {
                "region_filter": region,
                "summary": metrics.get("summary", {}),
                "by_region": metrics.get("by_region", {}),
                "anomaly_count": len(anomalies),
                "anomalies": anomalies,
            }
            step = self.build_step(
                step_index=step_index,
                action="mcp_kpi_anomaly_analysis",
                status="completed",
                started_monotonic=started,
                summary=(
                    f"Analysed {metrics.get('count', 0)} metric records and detected "
                    f"{len(anomalies)} anomaly/SLA breach signals."
                ),
                tool_calls=[
                    {
                        "protocol": "mcp-jsonrpc-2.0",
                        "tool_name": "query_operational_metrics",
                        "arguments": metrics_args,
                    },
                    {
                        "protocol": "mcp-jsonrpc-2.0",
                        "tool_name": "detect_metric_anomalies",
                        "arguments": {"z_threshold": 1.8},
                    },
                ],
                output=result,
            )
            return result, charts, step

    @staticmethod
    def _extract_region(prompt: str) -> str | None:
        upper = prompt.upper()
        for region in ("APAC", "EMEA", "NA"):
            if f" {region}" in f" {upper} " and region in upper:
                # Only narrow when user asks exclusively about one region.
                others = [r for r in ("APAC", "EMEA", "NA") if r != region and r in upper]
                if not others:
                    return region
        return None
