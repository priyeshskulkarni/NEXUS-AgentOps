"""Pydantic domain models for NEXUS-AgentOps API, orchestration, and governance."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Role(str, Enum):
    """Enterprise RBAC roles supported by NEXUS-AgentOps."""

    VIEWER = "viewer"
    ANALYST = "analyst"
    OPERATOR = "operator"
    ADMIN = "admin"


class RiskTier(str, Enum):
    """Risk classification for tools and agent actions."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class WorkflowStatus(str, Enum):
    """Lifecycle states of a multi-agent workflow run."""

    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    BLOCKED_SECURITY = "blocked_security"
    DENIED_RBAC = "denied_rbac"
    REJECTED = "rejected"
    FAILED = "failed"


class ApprovalStatus(str, Enum):
    """Human-in-the-loop approval lifecycle states."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class TaskRequest(BaseModel):
    """Incoming enterprise task submitted to the Orchestrator Agent."""

    prompt: str = Field(..., min_length=3, max_length=4000)
    conversation_id: str | None = None
    user_id: str = Field(default="priyesh.kulkarni@enterprise.local")
    role: Role = Field(default=Role.OPERATOR)
    provider: str | None = Field(
        default=None,
        description="Preferred LLM provider: ollama, azure_foundry, or heuristic.",
    )
    model: str | None = Field(
        default=None,
        description="Optional override for model/deployment name.",
    )
    auto_approve_low_risk: bool = Field(default=True)


class AgentStepRecord(BaseModel):
    """Audit record of a single specialist agent execution step."""

    step_index: int
    agent_id: str
    agent_name: str
    entra_agent_id: str
    action: str
    status: str
    duration_ms: float
    provider_used: str = "deterministic"
    model_used: str = "policy-engine"
    fallback_triggered: bool = False
    summary: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    output: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime


class ChartPoint(BaseModel):
    """Single point in an analytical chart series."""

    label: str
    value: float
    secondary_value: float | None = None
    anomaly: bool = False


class ChartSpec(BaseModel):
    """Structured chart specification produced by the Data Analyst Agent."""

    chart_id: str
    title: str
    subtitle: str
    chart_type: str = "bar"
    x_label: str
    y_label: str
    unit: str = ""
    points: list[ChartPoint] = Field(default_factory=list)


class ApprovalRequestRecord(BaseModel):
    """Pending or resolved human-in-the-loop approval record."""

    approval_id: str
    run_id: str
    conversation_id: str
    requested_by: str
    requester_role: Role
    agent_id: str
    entra_agent_id: str
    tool_name: str
    risk_tier: RiskTier
    reason: str
    payload: dict[str, Any]
    status: ApprovalStatus
    adaptive_card: dict[str, Any] = Field(default_factory=dict)
    decided_by: str | None = None
    decider_role: Role | None = None
    decision_note: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class ApprovalDecisionRequest(BaseModel):
    """Human decision payload to approve or reject a pending sensitive action."""

    decision: ApprovalStatus = Field(
        ..., description="Must be 'approved' or 'rejected'."
    )
    actor_id: str = Field(default="secops.approver@enterprise.local")
    actor_role: Role = Field(default=Role.ADMIN)
    note: str = Field(default="")


class SecurityAssessment(BaseModel):
    """Result returned by the Security & Compliance Agent."""

    allowed: bool
    blocked_reason: str | None = None
    injection_detected: bool = False
    injection_signals: list[str] = Field(default_factory=list)
    pii_redacted: bool = False
    redacted_entities: list[str] = Field(default_factory=list)
    rbac_authorized: bool = True
    required_capabilities: list[str] = Field(default_factory=list)
    risk_tier: RiskTier = RiskTier.LOW
    sanitized_prompt: str


class TaskRunResponse(BaseModel):
    """Full structured output of an orchestrated multi-agent workflow run."""

    run_id: str
    conversation_id: str
    status: WorkflowStatus
    prompt: str
    sanitized_prompt: str
    user_id: str
    role: Role
    provider_requested: str
    provider_used: str
    model_used: str
    fallback_used: bool = False
    planned_agents: list[str] = Field(default_factory=list)
    security: SecurityAssessment
    steps: list[AgentStepRecord] = Field(default_factory=list)
    charts: list[ChartSpec] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    pending_approval: ApprovalRequestRecord | None = None
    final_response: str
    trace_id: str
    created_at: datetime
    updated_at: datetime


class TraceSpanRecord(BaseModel):
    """Serialized OpenTelemetry span exposed to the Trace Inspector."""

    span_id: str
    trace_id: str
    parent_span_id: str | None = None
    run_id: str | None = None
    name: str
    status: str
    start_time: datetime
    end_time: datetime
    duration_ms: float
    attributes: dict[str, Any] = Field(default_factory=dict)


class AuditEventRecord(BaseModel):
    """Immutable compliance ledger entry."""

    event_id: str
    event_type: str
    actor_id: str
    actor_role: str
    run_id: str | None = None
    agent_id: str | None = None
    outcome: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MessageRecord(BaseModel):
    """Conversation turn stored in persistent memory."""

    message_id: str
    conversation_id: str
    sender: str
    content: str
    run_id: str | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    """Conversation list item with turn count."""

    conversation_id: str
    user_id: str
    role: Role
    title: str
    message_count: int
    updated_at: datetime


class AgentBlueprint(BaseModel):
    """Microsoft Agent 365 & Entra Agent ID governance blueprint."""

    agent_id: str
    display_name: str
    entra_agent_id: str
    blueprint_id: str
    human_sponsor: str
    department: str
    lifecycle_state: str
    risk_tier: RiskTier
    allowed_roles: list[Role]
    allowed_mcp_tools: list[str]
    conditional_access_policy: str
    requires_hitl_for_writes: bool
    protocols: list[str]
    description: str
