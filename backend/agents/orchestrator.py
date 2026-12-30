"""Orchestrator Agent: task decomposition, delegation planning, and executive synthesis."""

from __future__ import annotations

import json
import time
from typing import Any

from backend.agents.base import BaseSpecialistAgent
from backend.models import AgentStepRecord, SecurityAssessment
from backend.telemetry import get_tracer
from integrations.router import ModelRouter, get_model_router


SYNTHESIS_SYSTEM_PROMPT = (
    "You are the NEXUS-AgentOps Enterprise Orchestrator Agent. "
    "Produce a concise, executive, factual briefing grounded strictly in the provided specialist "
    "agent findings (Research citations, Data Analyst metrics/anomalies, and Automation governance state). "
    "Cite document IDs and exact numbers when present. Never invent data."
)


class OrchestratorAgent(BaseSpecialistAgent):
    """Plans specialist agent delegation and synthesizes verified multi-agent responses."""

    agent_id = "orchestrator"

    def __init__(self, router: ModelRouter | None = None) -> None:
        self.router = router or get_model_router()

    def plan_delegation(
        self,
        assessment: SecurityAssessment,
        run_id: str,
        step_index: int,
    ) -> tuple[list[str], AgentStepRecord]:
        """Select specialist agents based on validated required capabilities."""
        started = time.perf_counter()
        tracer = get_tracer()
        with tracer.start_as_current_span("agent.orchestrator.plan") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)

            planned: list[str] = []
            for cap in assessment.required_capabilities:
                if cap == "agent:research" and "research" not in planned:
                    planned.append("research")
                elif cap == "agent:data_analyst" and "data_analyst" not in planned:
                    planned.append("data_analyst")
                elif cap == "agent:automation" and "automation" not in planned:
                    planned.append("automation")

            if not planned:
                planned = ["research"]

            span.set_attribute("nexus.planned_agents", ",".join(planned))
            step = self.build_step(
                step_index=step_index,
                action="delegate_specialists",
                status="completed",
                started_monotonic=started,
                summary=f"Delegated task to specialist agents: {', '.join(planned)}.",
                output={"planned_agents": planned, "risk_tier": assessment.risk_tier.value},
            )
            return planned, step

    def synthesize(
        self,
        sanitized_prompt: str,
        memory_context: list[str],
        research_result: dict[str, Any] | None,
        analytics_result: dict[str, Any] | None,
        automation_result: dict[str, Any] | None,
        preferred_provider: str | None,
        model: str | None,
        run_id: str,
        step_index: int,
    ) -> tuple[str, dict[str, Any], AgentStepRecord]:
        """Synthesize final executive response using ModelRouter with deterministic fallback."""
        started = time.perf_counter()
        tracer = get_tracer()
        fallback_brief = self._build_deterministic_brief(
            research_result=research_result,
            analytics_result=analytics_result,
            automation_result=automation_result,
        )

        structured_evidence = json.dumps(
            {
                "task": sanitized_prompt,
                "recent_memory": memory_context[-4:],
                "research": research_result or {},
                "analytics": analytics_result or {},
                "automation": automation_result or {},
            },
            default=str,
        )

        with tracer.start_as_current_span("agent.orchestrator.synthesize") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)

            completion = self.router.complete(
                system_prompt=SYNTHESIS_SYSTEM_PROMPT,
                user_content=structured_evidence,
                preferred_provider=preferred_provider,
                model=model,
                fallback_text=fallback_brief,
                run_id=run_id,
                agent_id=self.agent_id,
                entra_agent_id=self.blueprint.entra_agent_id,
            )

            meta = {
                "provider_used": completion.provider,
                "model_used": completion.model,
                "fallback_triggered": completion.fallback_triggered,
                "fallback_reason": completion.fallback_reason,
                "input_tokens": completion.input_tokens,
                "output_tokens": completion.output_tokens,
            }
            step = self.build_step(
                step_index=step_index,
                action="executive_synthesis",
                status="completed",
                started_monotonic=started,
                provider_used=completion.provider,
                model_used=completion.model,
                fallback_triggered=completion.fallback_triggered,
                summary=(
                    f"Synthesized multi-agent report via {completion.provider} "
                    f"({completion.model})."
                ),
                output=meta,
            )
            return completion.text, meta, step

    @staticmethod
    def _build_deterministic_brief(
        research_result: dict[str, Any] | None,
        analytics_result: dict[str, Any] | None,
        automation_result: dict[str, Any] | None,
    ) -> str:
        sections: list[str] = ["### NEXUS-AgentOps Executive Summary"]

        if research_result and research_result.get("citations"):
            sections.append("\n**Policy & Document Findings (Research Agent):**")
            for doc in research_result["citations"][:3]:
                sections.append(
                    f"- **[{doc['doc_id']}] {doc['title']}** ({doc['owner']}): {doc['excerpt']}"
                )

        if analytics_result and analytics_result.get("summary"):
            summary = analytics_result["summary"]
            anomalies = analytics_result.get("anomalies", [])
            sections.append("\n**Operational KPI & Anomaly Analysis (Data Analyst Agent):**")
            sections.append(
                f"- Total workflows: **{summary.get('total_workflows', 0):,}** | "
                f"Total cloud spend: **${summary.get('total_cloud_spend_usd', 0):,.2f}** | "
                f"Avg latency: **{summary.get('avg_latency_ms', 0)} ms** | "
                f"Lowest SLA: **{summary.get('lowest_sla_compliance_pct', 0)}%**"
            )
            if anomalies:
                top = anomalies[0]
                sections.append(
                    f"- Detected **{len(anomalies)} anomaly signals**, led by "
                    f"**{top['region']} ({top['month']})** on `{top['metric']}` = **{top['value']}** "
                    f"(z-score {top['z_score']}, severity: {top['severity']})."
                )

        if automation_result:
            sections.append("\n**Workflow Automation & Governance (Automation Agent):**")
            state = automation_result.get("state", "unknown")
            if state == "awaiting_approval":
                sections.append(
                    f"- Action `{automation_result.get('tool_name')}` is **paused awaiting Human-in-the-Loop approval** "
                    f"(Approval ID: `{automation_result.get('approval_id')}`). Approve or reject in the HITL Queue or Copilot Studio Adaptive Card."
                )
            elif state == "executed":
                result_data = automation_result.get("execution_result", {})
                sections.append(
                    f"- Approved action `{automation_result.get('tool_name')}` **executed successfully**: "
                    f"`{json.dumps(result_data)}`"
                )
            elif state == "rejected":
                sections.append(
                    f"- Action `{automation_result.get('tool_name')}` was **rejected by human reviewer** "
                    f"({automation_result.get('decided_by')}). No external change was made."
                )

        return "\n".join(sections)
