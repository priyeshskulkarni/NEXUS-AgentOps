"""Human-in-the-Loop (HITL) approval queue manager with Adaptive Card payloads."""

from __future__ import annotations

import uuid
from typing import Any

from backend.db import DatabaseStore, utcnow
from backend.models import ApprovalRequestRecord, ApprovalStatus, RiskTier, Role
from backend.security.rbac import can_decide_approval


def build_approval_adaptive_card(
    approval_id: str,
    run_id: str,
    agent_id: str,
    entra_agent_id: str,
    tool_name: str,
    risk_tier: RiskTier,
    reason: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Generate a Microsoft Teams / Copilot Studio Adaptive Card v1.5 for HITL sign-off."""
    facts = [
        {"title": "Approval ID", "value": approval_id},
        {"title": "Workflow Run", "value": run_id},
        {"title": "Agent", "value": f"{agent_id} ({entra_agent_id})"},
        {"title": "Governed MCP Tool", "value": tool_name},
        {"title": "Risk Tier", "value": risk_tier.value.upper()},
    ]
    for key, value in list(payload.items())[:5]:
        facts.append({"title": str(key), "value": str(value)})

    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {
                "type": "TextBlock",
                "size": "Medium",
                "weight": "Bolder",
                "color": "Attention" if risk_tier in (RiskTier.HIGH, RiskTier.CRITICAL) else "Accent",
                "text": "NEXUS-AgentOps: Human Approval Required",
            },
            {
                "type": "TextBlock",
                "wrap": True,
                "text": reason,
            },
            {
                "type": "FactSet",
                "facts": facts,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Approve & Execute",
                "style": "positive",
                "data": {
                    "nexus_action": "approval_decision",
                    "approval_id": approval_id,
                    "decision": "approved",
                },
            },
            {
                "type": "Action.Submit",
                "title": "Reject Action",
                "style": "destructive",
                "data": {
                    "nexus_action": "approval_decision",
                    "approval_id": approval_id,
                    "decision": "rejected",
                },
            },
        ],
    }


def create_hitl_approval(
    store: DatabaseStore,
    run_id: str,
    conversation_id: str,
    requested_by: str,
    requester_role: Role,
    agent_id: str,
    entra_agent_id: str,
    tool_name: str,
    risk_tier: RiskTier,
    reason: str,
    payload: dict[str, Any],
) -> ApprovalRequestRecord:
    """Create a pending HITL approval item and log an immutable compliance audit entry."""
    approval_id = f"apr-{uuid.uuid4().hex[:10]}"
    card = build_approval_adaptive_card(
        approval_id=approval_id,
        run_id=run_id,
        agent_id=agent_id,
        entra_agent_id=entra_agent_id,
        tool_name=tool_name,
        risk_tier=risk_tier,
        reason=reason,
        payload=payload,
    )
    record = ApprovalRequestRecord(
        approval_id=approval_id,
        run_id=run_id,
        conversation_id=conversation_id,
        requested_by=requested_by,
        requester_role=requester_role,
        agent_id=agent_id,
        entra_agent_id=entra_agent_id,
        tool_name=tool_name,
        risk_tier=risk_tier,
        reason=reason,
        payload=payload,
        status=ApprovalStatus.PENDING,
        adaptive_card=card,
        created_at=utcnow(),
    )
    store.create_approval(record)
    store.add_audit_event(
        event_type="hitl_approval_requested",
        actor_id=requested_by,
        actor_role=requester_role.value,
        run_id=run_id,
        agent_id=agent_id,
        outcome="pending_approval",
        details={
            "approval_id": approval_id,
            "tool_name": tool_name,
            "risk_tier": risk_tier.value,
        },
    )
    return record


def validate_and_resolve_approval(
    store: DatabaseStore,
    approval_id: str,
    decision: ApprovalStatus,
    actor_id: str,
    actor_role: Role,
    note: str = "",
) -> ApprovalRequestRecord:
    """Validate actor RBAC and transition a pending HITL approval to approved/rejected."""
    if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
        raise ValueError("Approval decision must be 'approved' or 'rejected'.")
    if not can_decide_approval(actor_role):
        store.add_audit_event(
            event_type="hitl_approval_denied",
            actor_id=actor_id,
            actor_role=actor_role.value,
            outcome="rbac_denied",
            details={"approval_id": approval_id},
        )
        raise PermissionError(
            f"Role '{actor_role.value}' is not permitted to decide HITL approvals. "
            "Requires 'operator' or 'admin'."
        )

    existing = store.get_approval(approval_id)
    if existing is None:
        raise KeyError(f"Approval request '{approval_id}' not found.")
    if existing.status != ApprovalStatus.PENDING:
        raise ValueError(
            f"Approval request '{approval_id}' is already finalized ({existing.status.value})."
        )

    resolved = store.resolve_approval(
        approval_id=approval_id,
        decision=decision,
        decided_by=actor_id,
        decider_role=actor_role,
        decision_note=note,
    )
    assert resolved is not None
    store.add_audit_event(
        event_type="hitl_approval_decided",
        actor_id=actor_id,
        actor_role=actor_role.value,
        run_id=resolved.run_id,
        agent_id=resolved.agent_id,
        outcome=decision.value,
        details={
            "approval_id": approval_id,
            "tool_name": resolved.tool_name,
            "note": note,
        },
    )
    return resolved
