"""Model Context Protocol (MCP) JSON-RPC 2.0 server supporting HTTP and stdio transports."""

from __future__ import annotations

import json
import sys
from typing import Any

from backend.models import Role
from backend.telemetry import get_tracer
from backend.tools.enterprise_tools import load_enterprise_docs
from backend.tools.registry import ToolRegistry, get_tool_registry


MCP_PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {
    "name": "nexus-agentops-mcp",
    "version": "1.0.0",
}


class NexusMCPServer:
    """Spec-compliant MCP JSON-RPC 2.0 server exposing NEXUS enterprise tools and resources."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self.registry = registry or get_tool_registry()

    def handle_jsonrpc(
        self,
        payload: dict[str, Any],
        role: Role = Role.OPERATOR,
        approval_granted: bool = False,
        run_id: str | None = None,
        entra_agent_id: str | None = None,
    ) -> dict[str, Any]:
        """Process a single MCP JSON-RPC 2.0 request and return a JSON-RPC 2.0 response."""
        req_id = payload.get("id")
        method = payload.get("method", "")
        params = payload.get("params") or {}

        if payload.get("jsonrpc") != "2.0" or not method:
            return self._error(req_id, -32600, "Invalid JSON-RPC 2.0 request.")

        tracer = get_tracer()
        with tracer.start_as_current_span(f"mcp.{method}") as span:
            span.set_attribute("mcp.method", method)
            span.set_attribute("nexus.rbac.role", role.value)
            if run_id:
                span.set_attribute("nexus.run_id", run_id)
            if entra_agent_id:
                span.set_attribute("agent365.agent.id", entra_agent_id)

            if method == "initialize":
                return self._result(
                    req_id,
                    {
                        "protocolVersion": MCP_PROTOCOL_VERSION,
                        "serverInfo": SERVER_INFO,
                        "capabilities": {
                            "tools": {"listChanged": False},
                            "resources": {"subscribe": False, "listChanged": False},
                        },
                    },
                )

            if method == "notifications/initialized":
                return self._result(req_id, {"acknowledged": True})

            if method == "tools/list":
                return self._result(req_id, {"tools": self.registry.to_mcp_tool_list()})

            if method == "tools/call":
                tool_name = str(params.get("name", ""))
                arguments = params.get("arguments") or {}
                span.set_attribute("gen_ai.tool.name", tool_name)
                try:
                    data = self.registry.execute(
                        tool_name=tool_name,
                        arguments=arguments,
                        role=role,
                        approval_granted=approval_granted,
                    )
                    return self._result(
                        req_id,
                        {
                            "content": [
                                {"type": "text", "text": json.dumps(data, indent=2)}
                            ],
                            "structuredContent": data,
                            "isError": False,
                        },
                    )
                except KeyError as exc:
                    return self._error(req_id, -32602, str(exc))
                except PermissionError as exc:
                    return self._result(
                        req_id,
                        {
                            "content": [{"type": "text", "text": str(exc)}],
                            "isError": True,
                            "governanceError": str(exc),
                        },
                    )
                except Exception as exc:
                    return self._error(req_id, -32000, f"Tool execution error: {exc}")

            if method == "resources/list":
                docs = load_enterprise_docs()
                resources = [
                    {
                        "uri": f"nexus://policies/{doc['doc_id']}",
                        "name": doc["title"],
                        "mimeType": "application/json",
                        "description": f"{doc['category']} policy owned by {doc['owner']}",
                    }
                    for doc in docs
                ]
                return self._result(req_id, {"resources": resources})

            if method == "resources/read":
                uri = str(params.get("uri", ""))
                doc_id = uri.replace("nexus://policies/", "").strip()
                docs = load_enterprise_docs()
                for doc in docs:
                    if doc["doc_id"].lower() == doc_id.lower():
                        return self._result(
                            req_id,
                            {
                                "contents": [
                                    {
                                        "uri": uri,
                                        "mimeType": "application/json",
                                        "text": json.dumps(doc, indent=2),
                                    }
                                ]
                            },
                        )
                return self._error(req_id, -32602, f"Resource '{uri}' not found.")

            return self._error(req_id, -32601, f"Unsupported MCP method '{method}'.")

    @staticmethod
    def _result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message},
        }


_MCP_SERVER: NexusMCPServer | None = None


def get_mcp_server() -> NexusMCPServer:
    """Return singleton NexusMCPServer instance."""
    global _MCP_SERVER
    if _MCP_SERVER is None:
        _MCP_SERVER = NexusMCPServer()
    return _MCP_SERVER


def run_stdio_server() -> None:
    """Run MCP JSON-RPC 2.0 server over stdin/stdout (newline-delimited JSON)."""
    server = get_mcp_server()
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            request = json.loads(raw)
        except json.JSONDecodeError:
            response = server._error(None, -32700, "Parse error: invalid JSON.")
        else:
            response = server.handle_jsonrpc(request, role=Role.ANALYST)
        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
