# Microsoft AI Ecosystem Integration Guide

This guide explicitly distinguishes **locally implemented & verified capabilities** from **cloud-deployment steps requiring an active Azure / Microsoft 365 subscription**.

## Verification Matrix (Honest Status)

| Platform / Protocol | Implemented in NEXUS-AgentOps | Verification Status |
|---|---|---|
| **Local LLM (Ollama)** | `integrations/ollama/client.py`, `ModelRouter` | **Live-verified locally** against Ollama (`qwen2.5:3b`) |
| **MCP JSON-RPC 2.0 Server & Client** | `backend/mcp/server.py` (HTTP `POST /mcp` + stdio), `backend/mcp/client.py` | **Live-verified locally** via unit & API E2E tests |
| **Microsoft Copilot Studio Activity Protocol** | `POST /api/messages`, Adaptive Card v1.5 HITL approvals, `openapi_connector.json` | **Protocol & Adaptive Card flow unit/E2E tested locally**; tenant registration requires Power Platform environment |
| **A2A Discovery Card** | `GET /.well-known/agent.json` | **Live-verified locally** |
| **Microsoft Foundry / Azure OpenAI Adapter** | `integrations/azure_foundry/client.py`, `agent_spec.py` (`HostedMCPTool`, Activity toggle) | **Adapter payload/auth/fallback unit-tested**; live cloud inference requires `AZURE_FOUNDRY_ENDPOINT` + `AZURE_FOUNDRY_API_KEY` |
| **Microsoft Agent 365 Governance & OTel** | `integrations/agent365/governance.py`, Entra Agent ID blueprints, OpenTelemetry GenAI spans + OTLP/HTTP exporter | **Inventory manifest & local OpenTelemetry spans live-verified**; streaming to Microsoft Agent 365 / Azure Monitor requires setting `OTEL_EXPORTER_OTLP_ENDPOINT` |

## 1. Connecting Live Microsoft Foundry / Azure OpenAI

Set the following environment variables in `.env`:

```env
AZURE_FOUNDRY_ENDPOINT=https://<your-foundry-resource>.openai.azure.com
AZURE_FOUNDRY_API_KEY=<your-api-key>
AZURE_FOUNDRY_DEPLOYMENT=gpt-4o-mini
AZURE_FOUNDRY_API_VERSION=2024-10-21
NEXUS_DEFAULT_PROVIDER=azure_foundry
```

If credentials are absent or the cloud endpoint times out, `ModelRouter` automatically falls back to local **Ollama** and then to the deterministic **Policy Engine**, logging the fallback reason in OpenTelemetry spans.

Export the ready-to-register **Foundry Agent Specification** (with `HostedMCPTool` read/write approval separation and Activity Protocol enabled):

```bash
curl http://127.0.0.1:8000/api/v1/governance/foundry/agent-spec
```

## 2. Connecting Microsoft Copilot Studio

Two supported paths are built into `NEXUS-AgentOps`:

1. **Activity Protocol (External Agent Bridge)**:
   - Expose `POST /api/messages` over HTTPS (e.g., Azure Container Apps / App Service).
   - In Copilot Studio: **Add an agent -> Connect to an external agent** using the Activity endpoint and `/.well-known/agent.json` metadata.
   - When the Automation Agent requires human approval, `/api/messages` returns an **Adaptive Card v1.5** with **Approve & Execute** and **Reject Action** submit buttons that call back into `/api/messages` and resume the paused LangGraph workflow.
2. **Power Platform Custom Connector**:
   - Import `integrations/copilot_studio/openapi_connector.json` (or fetch `GET /api/v1/governance/copilot-studio/connector`) in Power Platform Custom Connectors and attach `RunMultiAgentTask` and `DecideHumanApproval` as actions in Copilot Studio.

## 3. Microsoft Agent 365 Governance & Telemetry

- Inspect the Entra Agent ID fleet blueprints via `GET /api/v1/governance/agent365/inventory`.
- Stream OpenTelemetry GenAI spans (`gen_ai.system`, `gen_ai.request.model`, `gen_ai.usage.*`, `agent365.agent.id`, `agent365.sponsor`) to an OTLP collector or Azure Monitor by setting:

```env
OTEL_EXPORTER_OTLP_ENDPOINT=https://<your-otlp-collector>/v1/traces
```
