"""Typed LangGraph workflow state shared across NEXUS-AgentOps nodes."""

from __future__ import annotations

from typing import Any, TypedDict


class NexusGraphState(TypedDict, total=False):
    """State passed across LangGraph StateGraph nodes."""

    run_id: str
    conversation_id: str
    trace_id: str
    user_id: str
    role: str
    prompt: str
    sanitized_prompt: str
    provider_requested: str
    model_requested: str | None
    memory_context: list[str]
    security: dict[str, Any]
    status: str
    planned_agents: list[str]
    steps: list[dict[str, Any]]
    research_result: dict[str, Any] | None
    analytics_result: dict[str, Any] | None
    automation_result: dict[str, Any] | None
    charts: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    pending_approval: dict[str, Any] | None
    provider_used: str
    model_used: str
    fallback_used: bool
    final_response: str
