"""End-to-end FastAPI tests covering REST, MCP HTTP, A2A, and Copilot Studio Activity Protocol."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_governance_endpoints(api_client: TestClient) -> None:
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    inv = api_client.get("/api/v1/governance/agent365/inventory")
    assert inv.status_code == 200
    assert len(inv.json()["agents"]) == 5

    spec = api_client.get("/api/v1/governance/foundry/agent-spec")
    assert spec.status_code == 200
    assert spec.json()["protocols"]["activity_protocol"]["enabled"] is True

    connector = api_client.get("/api/v1/governance/copilot-studio/connector")
    assert connector.status_code == 200
    assert connector.json()["openapi"] == "3.0.1"

    a2a = api_client.get("/.well-known/agent.json")
    assert a2a.status_code == 200
    assert a2a.json()["name"] == "NEXUS-AgentOps"


def test_mcp_http_endpoint(api_client: TestClient) -> None:
    resp = api_client.post(
        "/mcp",
        headers={"X-Nexus-Role": "analyst"},
        json={
            "jsonrpc": "2.0",
            "id": "t1",
            "method": "tools/call",
            "params": {
                "name": "detect_metric_anomalies",
                "arguments": {"z_threshold": 1.8},
            },
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["result"]["isError"] is False
    assert body["result"]["structuredContent"]["anomaly_count"] >= 1


def test_copilot_studio_activity_protocol_hitl_roundtrip(api_client: TestClient) -> None:
    # Step 1: Copilot Studio sends an escalation message
    msg_resp = api_client.post(
        "/api/messages",
        json={
            "type": "message",
            "id": "act-100",
            "from": {"id": "copilot-user-1", "name": "Priyesh"},
            "conversation": {"id": "copilot-thread-1"},
            "text": "Analyze APAC latency anomalies and open a P2 incident ticket.",
            "channelData": {"nexusRole": "operator", "provider": "heuristic"},
        },
    )
    assert msg_resp.status_code == 200
    reply = msg_resp.json()
    assert reply["channelData"]["status"] == "awaiting_approval"
    assert len(reply["attachments"]) == 1
    card = reply["attachments"][0]["content"]
    approval_id = card["actions"][0]["data"]["approval_id"]

    # Step 2: Operator clicks "Approve & Execute" on the Adaptive Card in Copilot Studio
    approve_resp = api_client.post(
        "/api/messages",
        json={
            "type": "message",
            "id": "act-101",
            "from": {"id": "copilot-approver", "name": "SecOps Lead"},
            "conversation": {"id": "copilot-thread-1"},
            "value": {
                "nexus_action": "approval_decision",
                "approval_id": approval_id,
                "decision": "approved",
            },
            "channelData": {"nexusRole": "admin"},
        },
    )
    assert approve_resp.status_code == 200
    final_reply = approve_resp.json()
    assert final_reply["channelData"]["status"] == "completed"
    assert "INC-" in final_reply["text"]


def test_evaluations_endpoint(api_client: TestClient) -> None:
    resp = api_client.post("/api/v1/evaluations/run?provider=heuristic")
    assert resp.status_code == 200
    summary = resp.json()["summary"]
    assert summary["total_cases"] == 6
    assert summary["pass_rate_pct"] == 100.0
