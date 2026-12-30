# NEXUS-AgentOps Architecture

## System Overview

NEXUS-AgentOps is an enterprise multi-agent orchestration and governance control plane built around five specialized agents coordinated by a **LangGraph `StateGraph`**, exposing governed tools over **Model Context Protocol (MCP) JSON-RPC 2.0** and interoperability endpoints for the **Microsoft AI Agent ecosystem**.

```mermaid
flowchart TD
    User["Enterprise User / React Dashboard / Copilot Studio Activity"] --> API["FastAPI Gateway (/api/v1, /mcp, /api/messages, /.well-known/agent.json)"]
    API --> Sec["Security & Compliance Agent (Entra ID: entra-agent-sec-001)"]
    Sec -->|"Prompt Injection or RBAC Denied"| Blocked["Blocked / Denied Audit Ledger"]
    Sec -->|"Cleared + PII Redacted"| Orch["Orchestrator Agent (Entra ID: entra-agent-orch-002)"]
    Orch --> Res["Research Agent (entra-agent-res-003)"]
    Orch --> Data["Data Analyst Agent (entra-agent-data-004)"]
    Orch --> Auto["Automation Agent (entra-agent-auto-005)"]
    Res --> MCP["Governed MCP JSON-RPC 2.0 Server"]
    Data --> MCP
    Auto -->|"High-Risk Write"| HITL["Human-in-the-Loop Approval Queue + Adaptive Card"]
    HITL -->|"Approved by Operator/Admin"| MCP
    Orch --> Router["Model Router (Ollama -> Azure AI Foundry -> Deterministic Fallback)"]
    API --> DB["SQLAlchemy Persistence (SQLite / PostgreSQL)"]
    API --> OTel["OpenTelemetry GenAI Spans -> Local Store + Optional OTLP/HTTP (Agent 365 / Azure Monitor)"]
```

## Five Specialist Agents

1. **Security & Compliance Agent (`entra-agent-sec-001`)**: Runs first on every workflow. Screens for prompt injection, approval-bypass attempts, and secret exfiltration; masks PII (`email`, `SSN`, `phone`, `API keys`); enforces Role-Based Access Control (`viewer`, `analyst`, `operator`, `admin`).
2. **Orchestrator Agent (`entra-agent-orch-002`)**: Decomposes requests into specialist delegations, invokes the multi-provider `ModelRouter` with automatic fallback, and synthesizes grounded executive responses using persistent conversation memory.
3. **Research Agent (`entra-agent-res-003`)**: Calls governed MCP tools (`search_enterprise_docs`, `get_policy_document`) to gather cited evidence from enterprise policies and architecture standards.
4. **Data Analyst Agent (`entra-agent-data-004`)**: Calls governed MCP tools (`query_operational_metrics`, `detect_metric_anomalies`) to calculate KPI aggregates, detect z-score and SLA breaches, and emit structured chart specifications.
5. **Automation Agent (`entra-agent-auto-005`)**: Prepares incident escalations (`create_service_ticket`) and external alerts (`trigger_workflow_webhook`). High-risk write tools **always pause** in `awaiting_approval` state until an `operator` or `admin` approves via the React Dashboard, REST API, or Microsoft Copilot Studio Adaptive Card.

## Governance, Memory & Observability

- **Persistent Memory**: Conversations, messages, workflow runs, HITL approval decisions, trace spans, and immutable audit events persist in SQLAlchemy (SQLite for zero-config local dev; PostgreSQL in `docker-compose.yml`).
- **OpenTelemetry Instrumentation**: Every workflow run, agent step, MCP JSON-RPC call, and LLM provider invocation emits OpenTelemetry spans carrying `gen_ai.*` and `agent365.*` attributes.
- **Zero-Trust RBAC Matrix**:
  - `viewer`: Research & dashboard inspection only (cannot run analytics, automation, or approve actions).
  - `analyst`: Research, KPI analytics, and evaluation benchmarks.
  - `operator`: Research, KPI analytics, HITL-gated automation, and HITL approval authority.
  - `admin`: Full orchestration, approval authority, and governance management.
