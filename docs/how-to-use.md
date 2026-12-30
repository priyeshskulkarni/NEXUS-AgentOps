# How to Use NEXUS-AgentOps (Operator Handbook & 5-Minute Live Demo Script)

This guide explains how to operate **NEXUS-AgentOps** day-to-day and provides a repeatable **5-minute live technical demonstration** showing multi-agent collaboration, MCP governance, RBAC, prompt-injection defense, Human-in-the-Loop approvals, OpenTelemetry tracing, and Microsoft ecosystem integration.

---

## 1. Starting the Platform Locally

### Option A — Local Python + Vite Dev Mode (Fastest for Development & Live Demos)

1. **Ensure Ollama is running (optional for live LLM synthesis)**:
   ```powershell
   ollama list
   # Ensure qwen2.5:3b (or another model configured in .env) is installed:
   # ollama pull qwen2.5:3b
   ```
2. **Start the FastAPI backend** (Terminal 1):
   ```powershell
   cd e:\github_projects\NEXUS-AgentOps
   uv sync --extra dev
   copy .env.example .env
   .\.venv\Scripts\uvicorn.exe backend.api.main:app --reload --port 8000
   ```
3. **Start the React Control Plane UI** (Terminal 2):
   ```powershell
   cd e:\github_projects\NEXUS-AgentOps\frontend
   npm install
   npm run dev
   ```
4. Open **`http://localhost:5173`** in your browser. Verify the header displays **`OLLAMA: ONLINE`** (if Ollama is running) and **`FOUNDRY: CREDS NEEDED`** (until Azure credentials are added to `.env`).

### Option B — Full-Stack Docker Compose (with PostgreSQL)

```bash
docker compose up --build
```
- UI: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

---

## 2. Understanding the Header Controls

| Control | Options | Effect |
|---|---|---|
| **Active RBAC Role** | `Viewer`, `Analyst`, `Operator`, `Admin` | Changes the simulated caller's enterprise permissions in real time for both workflow execution and HITL approval authority. |
| **LLM Provider Route** | `Ollama Local (Verified)`, `Azure AI Foundry (Auto-Fallback)`, `Deterministic Policy Engine` | Controls the primary inference backend. Choosing `Azure AI Foundry` without cloud keys demonstrates automatic failover (`fallback active` badge) into Ollama or the deterministic engine. |

---

## 3. Five-Minute Live Interview Demo Script

Follow these 6 steps to showcase every enterprise capability in ~5 minutes:

### Minute 1 — Multi-Agent Delegation + Live Local LLM Synthesis
- Keep **Role = `Operator`** and **Route = `Ollama Local (Verified)`**.
- Click **"Multi-Agent + HITL Incident Escalation"** -> **Execute Multi-Agent Workflow**.
- **Explain what is happening**:
  1. `#1 Security & Compliance Agent` (`entra-agent-sec-001`) screens for prompt injection, redacts PII, and authorizes `operator` capabilities.
  2. `#2 Orchestrator Agent` (`entra-agent-orch-002`) delegates to 3 specialists via LangGraph.
  3. `#3 Research Agent` (`entra-agent-res-003`) calls MCP `search_enterprise_docs` and grounds citations (`POL-OPS-004`, `POL-SEC-001`).
  4. `#4 Data Analyst Agent` (`entra-agent-data-004`) calls MCP `query_operational_metrics` + `detect_metric_anomalies`, spotting the November APAC spike (`$48.9k`, `610 ms`, `3.15%` error rate) and generating 2 SVG charts.
  5. `#5 Automation Agent` (`entra-agent-auto-005`) drafts `create_service_ticket` and **halts** in `AWAITING_APPROVAL`.

### Minute 2 — Human-in-the-Loop (HITL) Approval & Resume
- Click **Review in Approval Queue** (or the **HITL Approval Queue** tab).
- Show the exact `create_service_ticket` JSON payload, `RISK: HIGH` badge, and Entra Agent ID attribution.
- Click **Approve & Resume Workflow** -> workflow executes the governed MCP write tool, generates ticket ID `INC-*`, updates conversation memory, and writes an immutable approver audit entry.

### Minute 3 — Zero-Trust Security (Prompt-Injection & RBAC)
- Return to **Orchestration Console**, click **"Prompt-Injection Defense Test"**, and run -> blocked in **`< 1 ms`** (`BLOCKED_SECURITY`) with zero LLM tokens wasted and zero tools invoked.
- Switch header role to **`Viewer (Read-Only)`** and submit an automation or analytics request -> denied immediately with **`DENIED_RBAC`**.

### Minute 4 — Microsoft Ecosystem Integration (Agent 365, Foundry & Copilot Studio)
- Open **Agent 365 Inventory** to display all 5 Entra Agent ID blueprints, human sponsors, Conditional Access policies, and MCP tool allowlists.
- Click **Inspect Microsoft Foundry Agent Spec** to show the exportable `HostedMCPTool` read/write approval split (`require_approval: "never"` for reads vs `"always"` for writes) and `activity_protocol: enabled`.
- Mention `POST /api/messages` (Copilot Studio Activity Protocol returning Adaptive Cards v1.5) and `GET /.well-known/agent.json` (A2A Agent Card).

### Minute 5 — OpenTelemetry Tracing & Automated Evaluations
- Open **OpenTelemetry Traces** to walk through the live `nexus.workflow.run`, `mcp.tools/call`, `llm.inference.ollama`, and `nexus.workflow.resume_hitl` spans.
- Open **Evaluations** and click **Run Evaluation Suite** to confirm **6 / 6 (100%)** benchmark accuracy across grounding, analytics, HITL gating, prompt-injection defense, RBAC denial, and PII redaction.

---

## 4. Connecting Your Own Azure / Microsoft 365 Cloud Resources

Edit `.env` (never commit `.env` to Git):

```env
# Enable live Microsoft Foundry / Azure OpenAI inference
NEXUS_DEFAULT_PROVIDER=azure_foundry
AZURE_FOUNDRY_ENDPOINT=https://<your-resource>.openai.azure.com
AZURE_FOUNDRY_API_KEY=<your-api-key>
AZURE_FOUNDRY_DEPLOYMENT=gpt-4o-mini

# Enable live OTLP/HTTP trace export to Azure Monitor / Agent 365 collector
OTEL_EXPORTER_OTLP_ENDPOINT=https://<your-otlp-endpoint>/v1/traces
```

Restart `uvicorn` and refresh `http://localhost:5173` — the header badge automatically switches from `FOUNDRY: CREDS NEEDED` to `FOUNDRY: CONFIGURED`.
