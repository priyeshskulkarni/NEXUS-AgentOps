"""Role-Based Access Control (RBAC) policy engine and Entra Agent ID scopes."""

from __future__ import annotations

from dataclasses import dataclass

from backend.models import Role


@dataclass(frozen=True)
class RolePolicy:
    """Capabilities granted to a specific enterprise RBAC role."""

    role: Role
    description: str
    capabilities: frozenset[str]
    can_approve_actions: bool
    max_risk_tier: str


ROLE_POLICIES: dict[Role, RolePolicy] = {
    Role.VIEWER: RolePolicy(
        role=Role.VIEWER,
        description="Read-only observer: document research and dashboard inspection only.",
        capabilities=frozenset(
            {
                "agent:research",
                "tool:search_enterprise_docs",
                "tool:get_policy_document",
                "view:traces",
                "view:inventory",
            }
        ),
        can_approve_actions=False,
        max_risk_tier="low",
    ),
    Role.ANALYST: RolePolicy(
        role=Role.ANALYST,
        description="Knowledge & data specialist: research, dataset analytics, and evaluations.",
        capabilities=frozenset(
            {
                "agent:research",
                "agent:data_analyst",
                "tool:search_enterprise_docs",
                "tool:get_policy_document",
                "tool:query_operational_metrics",
                "tool:detect_metric_anomalies",
                "view:traces",
                "view:inventory",
                "eval:run",
            }
        ),
        can_approve_actions=False,
        max_risk_tier="medium",
    ),
    Role.OPERATOR: RolePolicy(
        role=Role.OPERATOR,
        description="Operations lead: can invoke automation workflows (with HITL) and approve medium/high actions.",
        capabilities=frozenset(
            {
                "agent:research",
                "agent:data_analyst",
                "agent:automation",
                "tool:search_enterprise_docs",
                "tool:get_policy_document",
                "tool:query_operational_metrics",
                "tool:detect_metric_anomalies",
                "tool:create_service_ticket",
                "tool:trigger_workflow_webhook",
                "approval:decide",
                "view:traces",
                "view:inventory",
                "eval:run",
            }
        ),
        can_approve_actions=True,
        max_risk_tier="high",
    ),
    Role.ADMIN: RolePolicy(
        role=Role.ADMIN,
        description="Enterprise AI Governance Admin: full orchestration, approval authority, policy & Agent 365 control.",
        capabilities=frozenset(
            {
                "agent:research",
                "agent:data_analyst",
                "agent:automation",
                "agent:security",
                "tool:search_enterprise_docs",
                "tool:get_policy_document",
                "tool:query_operational_metrics",
                "tool:detect_metric_anomalies",
                "tool:create_service_ticket",
                "tool:trigger_workflow_webhook",
                "approval:decide",
                "governance:manage",
                "view:traces",
                "view:inventory",
                "eval:run",
            }
        ),
        can_approve_actions=True,
        max_risk_tier="critical",
    ),
}


def has_capability(role: Role, capability: str) -> bool:
    """Return True if the given role holds the required capability."""
    policy = ROLE_POLICIES.get(role)
    if policy is None:
        return False
    return capability in policy.capabilities


def authorize_capabilities(
    role: Role, required_capabilities: list[str]
) -> tuple[bool, list[str]]:
    """Validate that a role satisfies all required capabilities."""
    missing = [cap for cap in required_capabilities if not has_capability(role, cap)]
    return len(missing) == 0, missing


def can_decide_approval(role: Role) -> bool:
    """Return True if the role is authorized to approve or reject sensitive HITL actions."""
    policy = ROLE_POLICIES.get(role)
    return bool(policy and policy.can_approve_actions)


def get_rbac_matrix() -> list[dict[str, object]]:
    """Serialize RBAC policies for governance dashboards and API inspection."""
    return [
        {
            "role": policy.role.value,
            "description": policy.description,
            "capabilities": sorted(policy.capabilities),
            "can_approve_actions": policy.can_approve_actions,
            "max_risk_tier": policy.max_risk_tier,
        }
        for policy in ROLE_POLICIES.values()
    ]
