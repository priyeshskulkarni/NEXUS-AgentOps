"""Tests for Microsoft Foundry, Copilot Studio Activity Protocol, Agent 365, and ModelRouter fallback."""

from __future__ import annotations

import httpx

from backend.config import Settings
from integrations.agent365.governance import build_agent365_inventory
from integrations.azure_foundry.agent_spec import build_foundry_agent_spec
from integrations.azure_foundry.client import AzureFoundryClient
from integrations.copilot_studio.activity_adapter import (
    build_a2a_agent_card,
    format_activity_reply,
)
from integrations.router import ModelRouter


def test_azure_foundry_unconfigured_reports_honest_status() -> None:
    cfg = Settings(AZURE_FOUNDRY_ENDPOINT="", AZURE_FOUNDRY_API_KEY="")
    client = AzureFoundryClient(settings=cfg)
    assert client.is_configured is False
    health = client.health()
    assert health["status"] == "unconfigured_credentials_required"


def test_azure_foundry_adapter_request_and_response_with_mock_transport() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("api-key")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Foundry response verified."}}],
                "usage": {"prompt_tokens": 18, "completion_tokens": 6},
            },
        )

    cfg = Settings(
        AZURE_FOUNDRY_ENDPOINT="https://demo-foundry.openai.azure.com",
        AZURE_FOUNDRY_API_KEY="test-key-value",
        AZURE_FOUNDRY_DEPLOYMENT="gpt-4o-mini",
        AZURE_FOUNDRY_API_VERSION="2024-10-21",
    )
    client = AzureFoundryClient(settings=cfg)
    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_http:
        result = client.chat(
            system_prompt="System prompt",
            user_content="User prompt",
            max_tokens=128,
            http_client=mock_http,
        )

    assert result.provider == "azure_foundry"
    assert result.text == "Foundry response verified."
    assert result.input_tokens == 18
    assert captured["api_key"] == "test-key-value"
    assert "deployments/gpt-4o-mini/chat/completions" in str(captured["url"])


def test_model_router_fallback_when_providers_unavailable() -> None:
    cfg = Settings(
        OLLAMA_BASE_URL="http://127.0.0.1:19999",
        OLLAMA_TIMEOUT_SECONDS=1.0,
        AZURE_FOUNDRY_ENDPOINT="",
        AZURE_FOUNDRY_API_KEY="",
    )
    router = ModelRouter(settings=cfg)
    res = router.complete(
        system_prompt="Static system prompt",
        user_content="Test payload",
        preferred_provider="azure_foundry",
        fallback_text="Deterministic fallback succeeded.",
    )
    assert res.provider == "heuristic"
    assert res.fallback_triggered is True
    assert res.text == "Deterministic fallback succeeded."


def test_foundry_spec_agent365_inventory_and_a2a_card() -> None:
    spec = build_foundry_agent_spec("https://nexus.corp.example")
    assert spec["protocols"]["activity_protocol"]["copilot_studio_compatible"] is True
    assert len(spec["tools"]) == 2
    assert spec["tools"][1]["require_approval"] == "always"

    inv = build_agent365_inventory()
    assert len(inv["agents"]) == 5
    assert all(a["entra_agent_id"].startswith("entra-agent-") for a in inv["agents"])

    card = build_a2a_agent_card("https://nexus.corp.example")
    assert card["protocols"]["mcp_http"] == "https://nexus.corp.example/mcp"
    reply = format_activity_reply({"id": "act-1", "conversation": {"id": "c-1"}}, "Hello")
    assert reply["type"] == "message"
    assert reply["replyToId"] == "act-1"
