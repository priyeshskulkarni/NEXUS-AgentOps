"""Base helper utilities shared by all NEXUS specialist agents."""

from __future__ import annotations

import time
from typing import Any

from backend.db import utcnow
from backend.models import AgentBlueprint, AgentStepRecord
from integrations.agent365.governance import get_agent_blueprint


class BaseSpecialistAgent:
    """Common foundation exposing Entra Agent ID metadata and step audit recording."""

    agent_id: str = "base"

    @property
    def blueprint(self) -> AgentBlueprint:
        return get_agent_blueprint(self.agent_id)

    def build_step(
        self,
        step_index: int,
        action: str,
        status: str,
        started_monotonic: float,
        summary: str,
        provider_used: str = "deterministic",
        model_used: str = "policy-engine",
        fallback_triggered: bool = False,
        tool_calls: list[dict[str, Any]] | None = None,
        output: dict[str, Any] | None = None,
    ) -> AgentStepRecord:
        duration_ms = round((time.perf_counter() - started_monotonic) * 1000.0, 2)
        bp = self.blueprint
        return AgentStepRecord(
            step_index=step_index,
            agent_id=bp.agent_id,
            agent_name=bp.display_name,
            entra_agent_id=bp.entra_agent_id,
            action=action,
            status=status,
            duration_ms=duration_ms,
            provider_used=provider_used,
            model_used=model_used,
            fallback_triggered=fallback_triggered,
            summary=summary,
            tool_calls=tool_calls or [],
            output=output or {},
            timestamp=utcnow(),
        )
