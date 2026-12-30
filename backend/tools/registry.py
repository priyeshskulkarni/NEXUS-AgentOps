"""Governed Tool Registry enforcing RBAC scopes, risk tiers, and HITL approval metadata."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from backend.models import RiskTier, Role
from backend.security.rbac import has_capability
from backend.tools import enterprise_tools


@dataclass(frozen=True)
class GovernedTool:
    """Metadata and callable definition for an enterprise tool exposed over MCP."""

    name: str
    description: str
    required_capability: str
    risk_tier: RiskTier
    requires_hitl: bool
    input_schema: dict[str, Any]
    handler: Callable[..., dict[str, Any]]


class ToolRegistry:
    """Central registry of governed tools exposed to agents and external MCP clients."""

    def __init__(self) -> None:
        self._tools: dict[str, GovernedTool] = {
            "search_enterprise_docs": GovernedTool(
                name="search_enterprise_docs",
                description="Search internal enterprise policies, architecture guides, and quarterly briefs.",
                required_capability="tool:search_enterprise_docs",
                risk_tier=RiskTier.LOW,
                requires_hitl=False,
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query keywords."},
                        "top_k": {"type": "integer", "default": 3},
                    },
                    "required": ["query"],
                },
                handler=enterprise_tools.search_enterprise_docs,
            ),
            "get_policy_document": GovernedTool(
                name="get_policy_document",
                description="Fetch a specific enterprise policy document by its document ID (e.g. POL-SEC-001).",
                required_capability="tool:get_policy_document",
                risk_tier=RiskTier.LOW,
                requires_hitl=False,
                input_schema={
                    "type": "object",
                    "properties": {
                        "doc_id": {"type": "string", "description": "Enterprise document identifier."}
                    },
                    "required": ["doc_id"],
                },
                handler=enterprise_tools.get_policy_document,
            ),
            "query_operational_metrics": GovernedTool(
                name="query_operational_metrics",
                description="Query and aggregate regional workflow volume, latency, error rate, SLA, and cloud spend.",
                required_capability="tool:query_operational_metrics",
                risk_tier=RiskTier.LOW,
                requires_hitl=False,
                input_schema={
                    "type": "object",
                    "properties": {
                        "region": {"type": "string", "description": "Optional region filter (NA, EMEA, APAC)."},
                        "month": {"type": "string", "description": "Optional month filter (YYYY-MM)."},
                    },
                },
                handler=enterprise_tools.query_operational_metrics,
            ),
            "detect_metric_anomalies": GovernedTool(
                name="detect_metric_anomalies",
                description="Run z-score and SLA-policy anomaly detection over operational metrics.",
                required_capability="tool:detect_metric_anomalies",
                risk_tier=RiskTier.MEDIUM,
                requires_hitl=False,
                input_schema={
                    "type": "object",
                    "properties": {
                        "z_threshold": {"type": "number", "default": 1.8},
                    },
                },
                handler=enterprise_tools.detect_metric_anomalies,
            ),
            "create_service_ticket": GovernedTool(
                name="create_service_ticket",
                description="Create a Priority incident escalation ticket. Requires Human-in-the-Loop approval.",
                required_capability="tool:create_service_ticket",
                risk_tier=RiskTier.HIGH,
                requires_hitl=True,
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "severity": {"type": "string", "default": "P2"},
                        "region": {"type": "string", "default": "APAC"},
                        "summary": {"type": "string"},
                        "assignee_group": {"type": "string", "default": "Cloud FinOps & SRE"},
                    },
                    "required": ["title"],
                },
                handler=enterprise_tools.create_service_ticket,
            ),
            "trigger_workflow_webhook": GovernedTool(
                name="trigger_workflow_webhook",
                description="Dispatch an approved enterprise automation webhook notification. Requires HITL approval.",
                required_capability="tool:trigger_workflow_webhook",
                risk_tier=RiskTier.HIGH,
                requires_hitl=True,
                input_schema={
                    "type": "object",
                    "properties": {
                        "workflow_name": {"type": "string"},
                        "target_channel": {"type": "string", "default": "secops-alerts"},
                        "payload": {"type": "object"},
                    },
                    "required": ["workflow_name"],
                },
                handler=enterprise_tools.trigger_workflow_webhook,
            ),
        }

    def get(self, tool_name: str) -> GovernedTool:
        if tool_name not in self._tools:
            raise KeyError(f"Unknown governed tool '{tool_name}'.")
        return self._tools[tool_name]

    def list_tools(self) -> list[GovernedTool]:
        return list(self._tools.values())

    def to_mcp_tool_list(self) -> list[dict[str, Any]]:
        """Serialize registered tools to MCP tools/list format."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.input_schema,
                "annotations": {
                    "riskTier": tool.risk_tier.value,
                    "requiresHumanApproval": tool.requires_hitl,
                    "requiredCapability": tool.required_capability,
                },
            }
            for tool in self._tools.values()
        ]

    def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        role: Role,
        approval_granted: bool = False,
    ) -> dict[str, Any]:
        """Invoke a governed tool after enforcing RBAC and HITL approval policy."""
        tool = self.get(tool_name)
        if not has_capability(role, tool.required_capability):
            raise PermissionError(
                f"RBAC denied tool '{tool.name}' for role '{role.value}'."
            )
        if tool.requires_hitl and not approval_granted:
            raise PermissionError(
                f"Tool '{tool.name}' requires explicit Human-in-the-Loop approval before execution."
            )
        return tool.handler(**arguments)


_REGISTRY: ToolRegistry | None = None


def get_tool_registry() -> ToolRegistry:
    """Return singleton ToolRegistry instance."""
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = ToolRegistry()
    return _REGISTRY
