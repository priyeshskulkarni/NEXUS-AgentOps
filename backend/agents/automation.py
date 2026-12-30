"""Automation Agent: drafts governed write actions and executes only after HITL approval."""

from __future__ import annotations

import time
from typing import Any

from backend.agents.base import BaseSpecialistAgent
from backend.db import DatabaseStore
from backend.mcp.client import GovernedMCPClient
from backend.models import AgentStepRecord, ApprovalRequestRecord, RiskTier, Role
from backend.security.approvals import create_hitl_approval
from backend.telemetry import get_tracer


class AutomationAgent(BaseSpecialistAgent):
    """Prepares high-risk workflow actions gated by HITL approvals and executes them over MCP."""

    agent_id = "automation"

    def __init__(self, mcp_client: GovernedMCPClient | None = None) -> None:
        self.mcp = mcp_client or GovernedMCPClient()

    def propose_action(
        self,
        store: DatabaseStore,
        prompt: str,
        analytics_result: dict[str, Any] | None,
        user_id: str,
        role: Role,
        run_id: str,
        conversation_id: str,
        step_index: int,
    ) -> tuple[dict[str, Any], ApprovalRequestRecord, AgentStepRecord]:
        """Prepare a governed write action and pause execution in the HITL approval queue."""
        started = time.perf_counter()
        tracer = get_tracer()
        tool_name, tool_payload, reason = self._plan_write_action(prompt, analytics_result)

        with tracer.start_as_current_span("agent.automation.propose_hitl") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)
            span.set_attribute("gen_ai.tool.name", tool_name)
            span.set_attribute("nexus.hitl.required", True)

            approval = create_hitl_approval(
                store=store,
                run_id=run_id,
                conversation_id=conversation_id,
                requested_by=user_id,
                requester_role=role,
                agent_id=self.agent_id,
                entra_agent_id=self.blueprint.entra_agent_id,
                tool_name=tool_name,
                risk_tier=RiskTier.HIGH,
                reason=reason,
                payload=tool_payload,
            )

            output = {
                "state": "awaiting_approval",
                "approval_id": approval.approval_id,
                "tool_name": tool_name,
                "payload": tool_payload,
            }
            step = self.build_step(
                step_index=step_index,
                action="hitl_gate_proposed",
                status="awaiting_approval",
                started_monotonic=started,
                summary=(
                    f"Paused before executing high-risk MCP tool '{tool_name}'. "
                    f"Created HITL approval request {approval.approval_id}."
                ),
                output=output,
            )
            return output, approval, step

    def execute_approved(
        self,
        approval: ApprovalRequestRecord,
        approver_role: Role,
        step_index: int,
    ) -> tuple[dict[str, Any], AgentStepRecord]:
        """Execute an explicitly approved MCP automation action."""
        started = time.perf_counter()
        tracer = get_tracer()
        with tracer.start_as_current_span("agent.automation.execute_approved") as span:
            span.set_attribute("nexus.run_id", approval.run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)
            span.set_attribute("gen_ai.tool.name", approval.tool_name)
            span.set_attribute("nexus.hitl.approval_id", approval.approval_id)

            exec_result = self.mcp.call_tool(
                tool_name=approval.tool_name,
                arguments=approval.payload,
                role=approver_role,
                approval_granted=True,
                run_id=approval.run_id,
                entra_agent_id=self.blueprint.entra_agent_id,
            )

            output = {
                "state": "executed",
                "approval_id": approval.approval_id,
                "tool_name": approval.tool_name,
                "decided_by": approval.decided_by,
                "execution_result": exec_result,
            }
            step = self.build_step(
                step_index=step_index,
                action="mcp_governed_write_executed",
                status="completed",
                started_monotonic=started,
                summary=(
                    f"Executed approved MCP tool '{approval.tool_name}' "
                    f"(authorized by {approval.decided_by})."
                ),
                tool_calls=[
                    {
                        "protocol": "mcp-jsonrpc-2.0",
                        "tool_name": approval.tool_name,
                        "arguments": approval.payload,
                        "approval_id": approval.approval_id,
                    }
                ],
                output=output,
            )
            return output, step

    @staticmethod
    def _plan_write_action(
        prompt: str, analytics_result: dict[str, Any] | None
    ) -> tuple[str, dict[str, Any], str]:
        lowered = prompt.lower()
        anomalies = (analytics_result or {}).get("anomalies", [])
        top_region = anomalies[0]["region"] if anomalies else "APAC"

        if "webhook" in lowered or "notify" in lowered or "dispatch" in lowered:
            payload = {
                "workflow_name": "enterprise-sla-alert-dispatch",
                "target_channel": "cloud-finops-sre",
                "payload": {
                    "region": top_region,
                    "anomaly_count": len(anomalies),
                    "trigger_prompt": prompt[:180],
                },
            }
            reason = (
                "Policy POL-SEC-001 requires explicit human sign-off prior to dispatching "
                "an external automation webhook."
            )
            return "trigger_workflow_webhook", payload, reason

        summary_line = (
            f"Automated escalation prepared from {len(anomalies)} detected KPI anomalies in {top_region}."
            if anomalies
            else f"Incident escalation requested: {prompt[:180]}"
        )
        payload = {
            "title": f"P2 SLA & Cloud Spend Escalation — {top_region}",
            "severity": "P2",
            "region": top_region,
            "summary": summary_line,
            "assignee_group": "Cloud FinOps & SRE",
        }
        reason = (
            "Policy POL-OPS-004 & POL-SEC-001 mandate human-in-the-loop approval before "
            "creating a live Priority-2 incident ticket."
        )
        return "create_service_ticket", payload, reason
