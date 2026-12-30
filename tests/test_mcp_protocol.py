"""Tests for Model Context Protocol (MCP) JSON-RPC 2.0 server and governed client."""

from __future__ import annotations

import pytest

from backend.mcp.client import GovernedMCPClient
from backend.mcp.server import NexusMCPServer
from backend.models import Role


def test_mcp_initialize_and_tools_list() -> None:
    server = NexusMCPServer()
    init_resp = server.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
    )
    assert init_resp["jsonrpc"] == "2.0"
    assert init_resp["result"]["serverInfo"]["name"] == "nexus-agentops-mcp"

    tools_resp = server.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    )
    tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
    assert {
        "search_enterprise_docs",
        "query_operational_metrics",
        "detect_metric_anomalies",
        "create_service_ticket",
        "trigger_workflow_webhook",
    }.issubset(tool_names)


def test_mcp_resources_list_and_read() -> None:
    server = NexusMCPServer()
    list_resp = server.handle_jsonrpc(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/list"}
    )
    resources = list_resp["result"]["resources"]
    assert len(resources) >= 5

    read_resp = server.handle_jsonrpc(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "resources/read",
            "params": {"uri": "nexus://policies/POL-SEC-001"},
        }
    )
    assert "Entra Agent ID" in read_resp["result"]["contents"][0]["text"]


def test_mcp_hitl_and_rbac_enforcement() -> None:
    client = GovernedMCPClient()

    # Viewer cannot call analytics tool
    with pytest.raises(PermissionError):
        client.call_tool("query_operational_metrics", {}, role=Role.VIEWER)

    # Admin cannot invoke high-risk write tool without HITL approval_granted=True
    with pytest.raises(PermissionError):
        client.call_tool(
            "create_service_ticket",
            {"title": "Unauthorized write"},
            role=Role.ADMIN,
            approval_granted=False,
        )

    # Succeeds once explicit approval_granted=True
    ticket = client.call_tool(
        "create_service_ticket",
        {"title": "Approved APAC SLA Escalation", "severity": "P2", "region": "APAC"},
        role=Role.ADMIN,
        approval_granted=True,
    )
    assert ticket["ticket_id"].startswith("INC-")
    assert ticket["status"] == "open"
