"""API routes for multi-agent tasks, workflow runs, persistent memory, and evaluations."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_store
from backend.models import TaskRequest, TaskRunResponse
from backend.orchestration.graph import get_orchestration_engine
from evaluations.run_evals import get_latest_eval_report, run_evaluation_suite
from integrations.router import get_model_router


router = APIRouter(prefix="/api/v1", tags=["agents-and-orchestration"])


@router.post("/tasks", response_model=TaskRunResponse)
def submit_task(request: TaskRequest) -> TaskRunResponse:
    """Submit a task to the NEXUS-AgentOps LangGraph multi-agent orchestrator."""
    engine = get_orchestration_engine()
    return engine.run_task(request)


@router.get("/runs")
def list_runs(limit: int = Query(default=25, ge=1, le=100)) -> dict[str, Any]:
    """Return recent multi-agent workflow runs."""
    runs = get_store().list_runs(limit=limit)
    return {"count": len(runs), "runs": runs}


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    """Fetch a single workflow run with all specialist steps and artifacts."""
    found = get_store().get_run(run_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return found[0]


@router.get("/conversations")
def list_conversations(limit: int = Query(default=25, ge=1, le=100)) -> dict[str, Any]:
    """List persistent conversation memory threads."""
    items = get_store().list_conversations(limit=limit)
    return {
        "count": len(items),
        "conversations": [c.model_dump(mode="json") for c in items],
    }


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str) -> dict[str, Any]:
    """Return ordered message history for a conversation thread."""
    messages = get_store().get_conversation_messages(conversation_id, limit=100)
    return {
        "conversation_id": conversation_id,
        "count": len(messages),
        "messages": [m.model_dump(mode="json") for m in messages],
    }


@router.get("/providers")
def list_providers() -> dict[str, Any]:
    """Inspect model providers, local Ollama status, and Azure AI Foundry readiness."""
    statuses = get_model_router().provider_statuses()
    return {"providers": statuses}


@router.post("/evaluations/run")
def trigger_evaluations(provider: str = Query(default="heuristic")) -> dict[str, Any]:
    """Run the NEXUS-AgentOps evaluation benchmark suite and persist report."""
    return run_evaluation_suite(provider=provider)


@router.get("/evaluations/latest")
def latest_evaluations() -> dict[str, Any]:
    """Fetch latest saved evaluation benchmark report or run a fresh baseline."""
    latest = get_latest_eval_report()
    if latest is not None:
        return latest
    return run_evaluation_suite(provider="heuristic")
