"""Security & Compliance Agent: Zero-Trust gate for prompt safety, PII redaction, and RBAC."""

from __future__ import annotations

import time

from backend.agents.base import BaseSpecialistAgent
from backend.models import AgentStepRecord, Role, SecurityAssessment
from backend.security.guardrails import evaluate_security
from backend.telemetry import get_tracer


class SecurityComplianceAgent(BaseSpecialistAgent):
    """Evaluates prompt-injection risk, masks PII, and enforces RBAC before delegation."""

    agent_id = "security_compliance"

    def inspect(
        self, prompt: str, role: Role, run_id: str, step_index: int
    ) -> tuple[SecurityAssessment, AgentStepRecord]:
        started = time.perf_counter()
        tracer = get_tracer()
        with tracer.start_as_current_span("agent.security_compliance.inspect") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)
            span.set_attribute("agent365.sponsor", self.blueprint.human_sponsor)
            span.set_attribute("nexus.rbac.role", role.value)

            assessment = evaluate_security(prompt=prompt, role=role)
            span.set_attribute("nexus.security.allowed", assessment.allowed)
            span.set_attribute("nexus.security.risk_tier", assessment.risk_tier.value)
            span.set_attribute(
                "nexus.security.injection_detected", assessment.injection_detected
            )

            if assessment.allowed:
                summary = (
                    f"Cleared Zero-Trust policy for role '{role.value}' "
                    f"(risk={assessment.risk_tier.value}, capabilities={assessment.required_capabilities})."
                )
                if assessment.pii_redacted:
                    summary += f" Redacted PII: {', '.join(assessment.redacted_entities)}."
                status = "passed"
            else:
                summary = assessment.blocked_reason or "Blocked by security policy."
                status = "blocked"

            step = self.build_step(
                step_index=step_index,
                action="zero_trust_security_screen",
                status=status,
                started_monotonic=started,
                summary=summary,
                output=assessment.model_dump(mode="json"),
            )
            return assessment, step
