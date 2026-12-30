"""Microsoft Agent 365 control-plane blueprints and Entra Agent ID inventory."""

from __future__ import annotations

from typing import Any

from backend.config import get_settings
from backend.models import AgentBlueprint, RiskTier, Role


AGENT_BLUEPRINTS: list[AgentBlueprint] = [
    AgentBlueprint(
        agent_id="security_compliance",
        display_name="Security & Compliance Agent",
        entra_agent_id="entra-agent-sec-001",
        blueprint_id="bp-nexus-zero-trust-gate",
        human_sponsor="ciso-office@enterprise.local",
        department="Information Security",
        lifecycle_state="active",
        risk_tier=RiskTier.CRITICAL,
        allowed_roles=[Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN],
        allowed_mcp_tools=["get_policy_document"],
        conditional_access_policy="CA-Agent-ZeroTrust-Strict",
        requires_hitl_for_writes=True,
        protocols=["langgraph", "opentelemetry-genai", "agent365-governance"],
        description=(
            "Screens prompts for injection/exfiltration, redacts PII, enforces RBAC scopes, "
            "and gates sensitive tool execution."
        ),
    ),
    AgentBlueprint(
        agent_id="orchestrator",
        display_name="Orchestrator Agent",
        entra_agent_id="entra-agent-orch-002",
        blueprint_id="bp-nexus-supervisor",
        human_sponsor="ai-platform-lead@enterprise.local",
        department="Enterprise AI Platform",
        lifecycle_state="active",
        risk_tier=RiskTier.MEDIUM,
        allowed_roles=[Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN],
        allowed_mcp_tools=[],
        conditional_access_policy="CA-Agent-Standard-Managed",
        requires_hitl_for_writes=True,
        protocols=["langgraph", "a2a", "activity-protocol", "opentelemetry-genai"],
        description=(
            "Decomposes enterprise requests, delegates tasks to specialist agents, manages "
            "model routing/fallback, and synthesizes audited executive responses."
        ),
    ),
    AgentBlueprint(
        agent_id="research",
        display_name="Research Agent",
        entra_agent_id="entra-agent-res-003",
        blueprint_id="bp-nexus-knowledge-rag",
        human_sponsor="knowledge-ops@enterprise.local",
        department="Enterprise Architecture & Strategy",
        lifecycle_state="active",
        risk_tier=RiskTier.LOW,
        allowed_roles=[Role.VIEWER, Role.ANALYST, Role.OPERATOR, Role.ADMIN],
        allowed_mcp_tools=["search_enterprise_docs", "get_policy_document"],
        conditional_access_policy="CA-Agent-ReadOnly-Corpus",
        requires_hitl_for_writes=False,
        protocols=["mcp-jsonrpc-2.0", "opentelemetry-genai"],
        description=(
            "Queries governed enterprise policy and operations documents over MCP and "
            "produces citation-grounded research briefs."
        ),
    ),
    AgentBlueprint(
        agent_id="data_analyst",
        display_name="Data Analyst Agent",
        entra_agent_id="entra-agent-data-004",
        blueprint_id="bp-nexus-finops-analytics",
        human_sponsor="finops-director@enterprise.local",
        department="Cloud FinOps & Analytics",
        lifecycle_state="active",
        risk_tier=RiskTier.MEDIUM,
        allowed_roles=[Role.ANALYST, Role.OPERATOR, Role.ADMIN],
        allowed_mcp_tools=["query_operational_metrics", "detect_metric_anomalies"],
        conditional_access_policy="CA-Agent-Analytics-Scoped",
        requires_hitl_for_writes=False,
        protocols=["mcp-jsonrpc-2.0", "opentelemetry-genai"],
        description=(
            "Analyses regional operational telemetry via MCP, computes z-score & SLA breaches, "
            "and produces structured interactive chart specs."
        ),
    ),
    AgentBlueprint(
        agent_id="automation",
        display_name="Automation Agent",
        entra_agent_id="entra-agent-auto-005",
        blueprint_id="bp-nexus-hitl-executor",
        human_sponsor="sre-manager@enterprise.local",
        department="Platform Reliability Engineering",
        lifecycle_state="active",
        risk_tier=RiskTier.HIGH,
        allowed_roles=[Role.OPERATOR, Role.ADMIN],
        allowed_mcp_tools=["create_service_ticket", "trigger_workflow_webhook"],
        conditional_access_policy="CA-Agent-HighRisk-HITL-Required",
        requires_hitl_for_writes=True,
        protocols=["mcp-jsonrpc-2.0", "activity-protocol", "adaptive-cards-1.5"],
        description=(
            "Prepares incident escalations and webhook workflows, halting for explicit "
            "Human-in-the-Loop approval before executing any write action."
        ),
    ),
]

BLUEPRINT_BY_ID: dict[str, AgentBlueprint] = {
    bp.agent_id: bp for bp in AGENT_BLUEPRINTS
}


def get_agent_blueprint(agent_id: str) -> AgentBlueprint:
    """Return Agent 365 governance blueprint for a specialist agent."""
    return BLUEPRINT_BY_ID[agent_id]


def build_agent365_inventory() -> dict[str, Any]:
    """Return Microsoft Agent 365 control-plane inventory manifest."""
    settings = get_settings()
    return {
        "control_plane": "Microsoft Agent 365 Compatible Manifest",
        "tenant_id": settings.agent365_tenant_id,
        "environment": settings.agent365_environment,
        "telemetry": {
            "standard": "OpenTelemetry GenAI Semantic Conventions",
            "otlp_export_active": bool(settings.otel_exporter_otlp_endpoint.strip()),
            "local_span_capture_active": True,
        },
        "governance_pillars": {
            "management": "Centralized inventory of 5 specialist agents with blueprints",
            "governance": "Lifecycle state, MCP tool allowlists, and mandatory HITL write gates",
            "security": "Unique Entra Agent IDs, human sponsors, RBAC, and prompt-injection defense",
            "observability": "End-to-end distributed OpenTelemetry spans across agents and MCP calls",
        },
        "agents": [bp.model_dump(mode="json") for bp in AGENT_BLUEPRINTS],
    }
