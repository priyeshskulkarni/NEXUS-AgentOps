"""Governance, HITL approvals, RBAC, traces, audit ledger, and Microsoft Agent 365 routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from backend.db import get_store
from backend.models import ApprovalDecisionRequest, ApprovalStatus, TaskRunResponse
from backend.orchestration.graph import get_orchestration_engine
from backend.security.rbac import get_rbac_matrix
from backend.tools.registry import get_tool_registry
from integrations.agent365.governance import build_agent365_inventory
from integrations.azure_foundry.agent_spec import build_foundry_agent_spec


router = APIRouter(prefix="/api/v1", tags=["governance-and-observability"])


@router.get("/approvals")
def list_approvals(
    status: ApprovalStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """List pending and historical Human-in-the-Loop approval requests."""
    items = get_store().list_approvals(status=status, limit=limit)
    return {
        "count": len(items),
        "approvals": [item.model_dump(mode="json") for item in items],
    }


@router.post("/approvals/{approval_id}/decision", response_model=TaskRunResponse)
def decide_approval(
    approval_id: str, decision_req: ApprovalDecisionRequest
) -> TaskRunResponse:
    """Approve or reject a pending HITL automation action and resume workflow execution."""
    engine = get_orchestration_engine()
    try:
        return engine.resume_after_approval(approval_id, decision_req)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/traces")
def list_traces(
    run_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    """Return captured OpenTelemetry spans across agents, LLM providers, and MCP tools."""
    spans = get_store().list_spans(run_id=run_id, limit=limit)
    return {
        "count": len(spans),
        "spans": [s.model_dump(mode="json") for s in spans],
    }


@router.get("/audit")
def list_audit_events(limit: int = Query(default=100, ge=1, le=300)) -> dict[str, Any]:
    """Return immutable security, RBAC, and HITL compliance audit events."""
    events = get_store().list_audit_events(limit=limit)
    return {
        "count": len(events),
        "events": [e.model_dump(mode="json") for e in events],
    }


@router.get("/governance/rbac")
def get_rbac_policies() -> dict[str, Any]:
    """Expose enterprise RBAC policy matrix."""
    return {"roles": get_rbac_matrix()}


@router.get("/governance/tools")
def list_governed_tools() -> dict[str, Any]:
    """Expose registered MCP tools with risk tiers and HITL requirements."""
    return {"tools": get_tool_registry().to_mcp_tool_list()}


@router.get("/governance/agent365/inventory")
def get_agent365_inventory() -> dict[str, Any]:
    """Return Microsoft Agent 365 compatible agent fleet inventory and Entra Agent IDs."""
    return build_agent365_inventory()


@router.get("/governance/foundry/agent-spec")
def get_foundry_agent_spec(request: Request) -> dict[str, Any]:
    """Export Microsoft Foundry Agent Service specification referencing this deployment's MCP & Activity endpoints."""
    base_url = str(request.base_url).rstrip("/")
    return build_foundry_agent_spec(public_base_url=base_url)


@router.get("/governance/copilot-studio/connector")
def get_copilot_studio_connector() -> dict[str, Any]:
    """Serve OpenAPI 3.0 Power Platform / Copilot Studio Custom Connector schema."""
    connector_path = (
        Path(__file__).resolve().parents[2]
        / "integrations"
        / "copilot_studio"
        / "openapi_connector.json"
    )
    with connector_path.open("r", encoding="utf-8") as fh:
        return dict(json.load(fh))
