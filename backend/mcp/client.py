"""Governed MCP Client used by specialist agents to call MCP tools with auditability."""

from __future__ import annotations

import uuid
from typing import Any

from backend.mcp.server import NexusMCPServer, get_mcp_server
from backend.models import Role


class GovernedMCPClient:
    """In-process MCP JSON-RPC 2.0 client bridge enforcing RBAC and Agent 365 attribution."""

    def __init__(self, server: NexusMCPServer | None = None) -> None:
        self.server = server or get_mcp_server()

    def list_tools(self, role: Role = Role.ANALYST) -> list[dict[str, Any]]:
        resp = self.server.handle_jsonrpc(
            {"jsonrpc": "2.0", "id": uuid.uuid4().hex[:8], "method": "tools/list"},
            role=role,
        )
        return list(resp.get("result", {}).get("tools", []))

    def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        role: Role,
        approval_granted: bool = False,
        run_id: str | None = None,
        entra_agent_id: str | None = None,
    ) -> dict[str, Any]:
        """Invoke a registered MCP tool via JSON-RPC 2.0 and unwrap structuredContent."""
        request = {
            "jsonrpc": "2.0",
            "id": f"mcp-{uuid.uuid4().hex[:8]}",
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
        response = self.server.handle_jsonrpc(
            request,
            role=role,
            approval_granted=approval_granted,
            run_id=run_id,
            entra_agent_id=entra_agent_id,
        )
        if "error" in response:
            raise RuntimeError(response["error"]["message"])
        result = response.get("result", {})
        if result.get("isError"):
            raise PermissionError(result.get("governanceError", "MCP tool call denied."))
        return dict(result.get("structuredContent", {}))
