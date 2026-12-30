"""Exportable Microsoft Foundry Agent Service specification with HostedMCPTool and Activity Protocol."""

from __future__ import annotations

from typing import Any

from backend.config import get_settings
from backend.tools.registry import get_tool_registry


def build_foundry_agent_spec(public_base_url: str = "https://nexus-agentops.example.internal") -> dict[str, Any]:
    """Generate a Microsoft Foundry Agent Service manifest bridging MCP tools and Copilot Studio."""
    settings = get_settings()
    registry = get_tool_registry()

    read_tools = [t.name for t in registry.list_tools() if not t.requires_hitl]
    write_tools = [t.name for t in registry.list_tools() if t.requires_hitl]

    return {
        "schema_version": "microsoft.foundry.agent/v1",
        "name": "nexus-agentops-orchestrator",
        "display_name": "NEXUS Enterprise Multi-Agent Orchestrator",
        "deployment_model": settings.azure_foundry_deployment,
        "project_endpoint": settings.azure_foundry_project_endpoint or "<SET_AZURE_FOUNDRY_PROJECT_ENDPOINT>",
        "verification_status": (
            "configured"
            if settings.azure_foundry_configured
            else "specification_ready_requires_azure_tenant_deployment"
        ),
        "instructions": (
            "You are the NEXUS Enterprise Orchestrator operating under Zero-Trust RBAC and "
            "Microsoft Agent 365 governance. Delegate policy lookup to Research tools, KPI anomaly "
            "analysis to Data Analyst tools, and require explicit Human-in-the-Loop approval before "
            "calling any high-risk Automation write tool."
        ),
        "protocols": {
            "responses": {"enabled": True},
            "a2a": {
                "enabled": True,
                "agent_card_url": f"{public_base_url.rstrip('/')}/.well-known/agent.json",
            },
            "activity_protocol": {
                "enabled": True,
                "endpoint": f"{public_base_url.rstrip('/')}/api/messages",
                "copilot_studio_compatible": True,
            },
        },
        "tools": [
            {
                "type": "HostedMCPTool",
                "server_label": "nexus-enterprise-readonly-mcp",
                "server_url": f"{public_base_url.rstrip('/')}/mcp",
                "allowed_tools": read_tools,
                "require_approval": "never",
            },
            {
                "type": "HostedMCPTool",
                "server_label": "nexus-enterprise-governed-actions-mcp",
                "server_url": f"{public_base_url.rstrip('/')}/mcp",
                "allowed_tools": write_tools,
                "require_approval": "always",
            },
        ],
        "observability": {
            "protocol": "opentelemetry-otlp-http",
            "genai_semantic_conventions": True,
            "otlp_endpoint": settings.otel_exporter_otlp_endpoint or "<SET_OTEL_EXPORTER_OTLP_ENDPOINT>",
        },
    }
