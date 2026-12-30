"""Microsoft Copilot Studio Activity Protocol (/api/messages) and A2A Agent Card adapter."""

from __future__ import annotations

from typing import Any

from backend.models import ApprovalStatus, Role


def build_a2a_agent_card(base_url: str = "http://127.0.0.1:8000") -> dict[str, Any]:
    """Return an Agent-to-Agent (A2A) discovery card consumable by Foundry and Copilot Studio."""
    clean_base = base_url.rstrip("/")
    return {
        "name": "NEXUS-AgentOps",
        "description": (
            "Enterprise Multi-Agent Intelligence & Orchestration Platform with LangGraph, "
            "governed MCP tools, RBAC, prompt-injection guardrails, and HITL approvals."
        ),
        "url": clean_base,
        "version": "1.0.0",
        "provider": {
            "organization": "Priyesh Shailesh Kulkarni — NEXUS AgentOps",
            "url": "https://github.com/priyeshskulkarni/NEXUS-AgentOps",
        },
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "humanInTheLoop": True,
        },
        "protocols": {
            "mcp_http": f"{clean_base}/mcp",
            "activity_protocol": f"{clean_base}/api/messages",
            "rest_openapi": f"{clean_base}/openapi.json",
        },
        "skills": [
            {
                "id": "enterprise-policy-research",
                "name": "Enterprise Policy & Architecture Research",
                "description": "Searches enterprise governance docs and produces cited reports.",
            },
            {
                "id": "operational-kpi-analytics",
                "name": "Operational KPI & Anomaly Analytics",
                "description": "Computes regional SLA, latency, and cloud spend anomalies with chart specs.",
            },
            {
                "id": "governed-incident-automation",
                "name": "HITL-Governed Incident & Webhook Automation",
                "description": "Drafts escalation tickets and webhooks gated by human approval.",
            },
        ],
    }


def parse_activity_role(activity: dict[str, Any]) -> Role:
    """Resolve enterprise RBAC role from Copilot Studio channelData or default to operator."""
    channel_data = activity.get("channelData") or {}
    raw_role = str(channel_data.get("nexusRole", "operator")).lower().strip()
    for role in Role:
        if role.value == raw_role:
            return role
    return Role.OPERATOR


def format_activity_reply(
    incoming: dict[str, Any],
    text: str,
    adaptive_card: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a Bot Framework / Microsoft 365 Agents SDK compliant Activity reply."""
    conversation = incoming.get("conversation") or {"id": "copilot-conv-default"}
    sender = incoming.get("from") or {"id": "copilot-user", "name": "Copilot Studio User"}
    recipient = incoming.get("recipient") or {
        "id": "nexus-agentops-bot",
        "name": "NEXUS-AgentOps",
    }

    reply: dict[str, Any] = {
        "type": "message",
        "from": recipient,
        "recipient": sender,
        "conversation": conversation,
        "replyToId": incoming.get("id"),
        "text": text,
        "channelData": {
            "source": "nexus-agentops",
            "protocol": "microsoft-activity-protocol",
            **(metadata or {}),
        },
    }
    if adaptive_card:
        reply["attachments"] = [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": adaptive_card,
            }
        ]
    return reply


def extract_approval_action(activity: dict[str, Any]) -> tuple[str, ApprovalStatus, str] | None:
    """Inspect an Adaptive Card submit payload inside an Activity message/invoke."""
    value = activity.get("value")
    if not isinstance(value, dict):
        return None
    if value.get("nexus_action") != "approval_decision":
        return None
    approval_id = str(value.get("approval_id", "")).strip()
    decision_raw = str(value.get("decision", "")).lower().strip()
    note = str(value.get("note", "Submitted via Microsoft Copilot Studio Adaptive Card"))
    if not approval_id or decision_raw not in ("approved", "rejected"):
        return None
    return approval_id, ApprovalStatus(decision_raw), note
