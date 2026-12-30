"""Interoperability protocol routes: MCP JSON-RPC 2.0, Copilot Studio Activity Protocol, and A2A."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request

from backend.mcp.server import get_mcp_server
from backend.models import ApprovalDecisionRequest, Role, TaskRequest
from backend.orchestration.graph import get_orchestration_engine
from integrations.copilot_studio.activity_adapter import (
    build_a2a_agent_card,
    extract_approval_action,
    format_activity_reply,
    parse_activity_role,
)


router = APIRouter(tags=["agent-protocols"])


@router.post("/mcp")
def mcp_http_endpoint(
    payload: dict[str, Any],
    x_nexus_role: str = Header(default="analyst"),
    x_nexus_approval_granted: bool = Header(default=False),
) -> dict[str, Any]:
    """Model Context Protocol (MCP) JSON-RPC 2.0 HTTP endpoint for Foundry, Copilot Studio, and CLI clients."""
    try:
        role = Role(x_nexus_role.lower().strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid X-Nexus-Role header '{x_nexus_role}'."
        ) from exc

    return get_mcp_server().handle_jsonrpc(
        payload=payload,
        role=role,
        approval_granted=x_nexus_approval_granted,
    )


@router.get("/.well-known/agent.json")
def a2a_agent_card(request: Request) -> dict[str, Any]:
    """Agent-to-Agent (A2A) discovery card for Microsoft Foundry & Copilot Studio external agent registration."""
    base_url = str(request.base_url).rstrip("/")
    return build_a2a_agent_card(base_url=base_url)


@router.post("/api/messages")
def copilot_studio_activity_endpoint(activity: dict[str, Any]) -> dict[str, Any]:
    """Microsoft Copilot Studio / Bot Framework Activity Protocol handler with Adaptive Card HITL."""
    act_type = str(activity.get("type", "message")).lower()
    role = parse_activity_role(activity)
    sender = (activity.get("from") or {}).get("id", "copilot-studio-user")
    conversation_id = (activity.get("conversation") or {}).get("id")
    engine = get_orchestration_engine()

    if act_type == "conversationupdate":
        return format_activity_reply(
            incoming=activity,
            text=(
                "Connected to NEXUS-AgentOps Multi-Agent Orchestrator via Activity Protocol. "
                "Submit an enterprise research, analytics, or governed automation request."
            ),
            metadata={"status": "connected"},
        )

    approval_action = extract_approval_action(activity)
    if approval_action is not None:
        approval_id, decision, note = approval_action
        try:
            resumed = engine.resume_after_approval(
                approval_id,
                ApprovalDecisionRequest(
                    decision=decision,
                    actor_id=str(sender),
                    actor_role=role,
                    note=note,
                ),
            )
            return format_activity_reply(
                incoming=activity,
                text=resumed.final_response,
                metadata={
                    "run_id": resumed.run_id,
                    "status": resumed.status.value,
                    "approval_id": approval_id,
                },
            )
        except (PermissionError, KeyError, ValueError) as exc:
            return format_activity_reply(
                incoming=activity,
                text=f"Approval action could not be processed: {exc}",
                metadata={"error": str(exc)},
            )

    text = str(activity.get("text", "")).strip()
    if not text:
        raise HTTPException(
            status_code=400, detail="Activity 'text' or Adaptive Card 'value' is required."
        )

    provider = str((activity.get("channelData") or {}).get("provider", "heuristic"))
    run = engine.run_task(
        TaskRequest(
            prompt=text,
            conversation_id=str(conversation_id) if conversation_id else None,
            user_id=str(sender),
            role=role,
            provider=provider,
        )
    )
    card = run.pending_approval.adaptive_card if run.pending_approval else None
    return format_activity_reply(
        incoming=activity,
        text=run.final_response,
        adaptive_card=card,
        metadata={
            "run_id": run.run_id,
            "status": run.status.value,
            "trace_id": run.trace_id,
            "planned_agents": run.planned_agents,
        },
    )
