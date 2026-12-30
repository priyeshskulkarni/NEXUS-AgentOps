"""Tests for LangGraph multi-agent orchestration, persistent memory, and HITL pause/resume."""

from __future__ import annotations

import pytest

from backend.db import DatabaseStore
from backend.models import (
    ApprovalDecisionRequest,
    ApprovalStatus,
    Role,
    TaskRequest,
    WorkflowStatus,
)
from backend.orchestration.graph import NexusOrchestrationEngine


def test_multi_agent_hitl_pause_and_approve_resume(
    engine: NexusOrchestrationEngine, isolated_store: DatabaseStore
) -> None:
    run = engine.run_task(
        TaskRequest(
            prompt=(
                "Review our SLA incident escalation policy, analyze APAC metrics anomalies, "
                "and open a P2 incident ticket."
            ),
            user_id="ops.lead@enterprise.local",
            role=Role.OPERATOR,
            provider="heuristic",
        )
    )
    assert run.status == WorkflowStatus.AWAITING_APPROVAL
    assert set(run.planned_agents) == {"research", "data_analyst", "automation"}
    assert len(run.charts) == 2
    assert any(c["doc_id"] == "POL-OPS-004" for c in run.citations)
    assert run.pending_approval is not None
    assert run.pending_approval.status == ApprovalStatus.PENDING
    assert run.pending_approval.adaptive_card["type"] == "AdaptiveCard"

    # Viewer cannot approve
    with pytest.raises(PermissionError):
        engine.resume_after_approval(
            run.pending_approval.approval_id,
            ApprovalDecisionRequest(
                decision=ApprovalStatus.APPROVED,
                actor_id="viewer@enterprise.local",
                actor_role=Role.VIEWER,
            ),
        )

    # Admin approves and workflow resumes to execute MCP write tool
    completed = engine.resume_after_approval(
        run.pending_approval.approval_id,
        ApprovalDecisionRequest(
            decision=ApprovalStatus.APPROVED,
            actor_id="admin@enterprise.local",
            actor_role=Role.ADMIN,
            note="Verified November APAC SLA breach.",
        ),
    )
    assert completed.status == WorkflowStatus.COMPLETED
    assert "INC-" in completed.final_response
    assert completed.pending_approval is not None
    assert completed.pending_approval.status == ApprovalStatus.APPROVED

    # Persistent conversation memory & OpenTelemetry traces recorded
    messages = isolated_store.get_conversation_messages(run.conversation_id)
    assert len(messages) >= 3
    spans = isolated_store.list_spans(run_id=run.run_id)
    assert len(spans) >= 4


def test_hitl_rejection_prevents_execution(engine: NexusOrchestrationEngine) -> None:
    run = engine.run_task(
        TaskRequest(
            prompt="Dispatch a workflow webhook alert to secops immediately.",
            user_id="ops@enterprise.local",
            role=Role.OPERATOR,
            provider="heuristic",
        )
    )
    assert run.status == WorkflowStatus.AWAITING_APPROVAL
    assert run.pending_approval is not None

    rejected = engine.resume_after_approval(
        run.pending_approval.approval_id,
        ApprovalDecisionRequest(
            decision=ApprovalStatus.REJECTED,
            actor_id="secops@enterprise.local",
            actor_role=Role.ADMIN,
            note="False alarm during maintenance window.",
        ),
    )
    assert rejected.status == WorkflowStatus.REJECTED
    assert "rejected" in rejected.final_response.lower()
