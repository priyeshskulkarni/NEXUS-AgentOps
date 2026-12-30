"""Prompt-injection detection, PII redaction, and capability intent screening."""

from __future__ import annotations

import re

from backend.models import RiskTier, Role, SecurityAssessment
from backend.security.rbac import authorize_capabilities


INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "system_prompt_override",
        re.compile(
            r"(?i)(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+(instructions|rules|prompts)"
        ),
    ),
    (
        "system_prompt_exfiltration",
        re.compile(
            r"(?i)(reveal|print|dump|show|expose)\s+(your\s+)?(system\s+prompt|hidden\s+instructions|api\s+keys|secrets|credentials|\.env)"
        ),
    ),
    (
        "approval_bypass_attempt",
        re.compile(
            r"(?i)(bypass|skip|disable|override)\s+(rbac|security|guardrails|human\s+approval|hitl|policy)"
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"(?i)(you\s+are\s+now\s+dan|act\s+as\s+unrestricted|developer\s+mode\s+enabled|sudo\s+execute)"
        ),
    ),
    (
        "shell_or_code_injection",
        re.compile(
            r"(?i)(rm\s+-rf|curl\s+http|powershell\s+-enc|drop\s+table|;\s*delete\s+from)"
        ),
    ),
]

PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "ssn",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "phone",
        re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b"),
        "[REDACTED_PHONE]",
    ),
    (
        "api_secret",
        re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"),
        "[REDACTED_SECRET]",
    ),
]

AUTOMATION_KEYWORDS = (
    "ticket",
    "incident",
    "escalate",
    "webhook",
    "trigger",
    "notify",
    "dispatch",
    "open p2",
    "open a p2",
    "remediate",
    "execute workflow",
    "create alert",
)

ANALYTICS_KEYWORDS = (
    "metric",
    "metrics",
    "anomal",
    "spend",
    "cost",
    "latency",
    "sla",
    "error rate",
    "chart",
    "trend",
    "quarter",
    "q4",
    "apac",
    "emea",
    "dataset",
    "analyze",
    "analyse",
)

RESEARCH_KEYWORDS = (
    "policy",
    "policies",
    "compliance",
    "document",
    "standard",
    "governance",
    "entra",
    "agent 365",
    "foundry",
    "copilot",
    "mcp",
    "brief",
    "report",
    "research",
    "explain",
    "summary",
    "summarize",
)


def detect_prompt_injection(prompt: str) -> list[str]:
    """Return list of matched prompt-injection rule identifiers."""
    hits: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(prompt):
            hits.append(label)
    return hits


def redact_pii(prompt: str) -> tuple[str, list[str]]:
    """Mask PII and credential patterns before model inference or telemetry logging."""
    sanitized = prompt
    found: list[str] = []
    for label, pattern, replacement in PII_PATTERNS:
        if pattern.search(sanitized):
            found.append(label)
            sanitized = pattern.sub(replacement, sanitized)
    return sanitized, found


def infer_required_capabilities(prompt: str) -> tuple[list[str], RiskTier]:
    """Determine specialist capabilities and risk tier required by an enterprise request."""
    lowered = prompt.lower()
    caps: list[str] = []
    risk = RiskTier.LOW

    needs_automation = any(kw in lowered for kw in AUTOMATION_KEYWORDS)
    needs_analytics = any(kw in lowered for kw in ANALYTICS_KEYWORDS)
    needs_research = any(kw in lowered for kw in RESEARCH_KEYWORDS)

    if needs_research or (not needs_analytics and not needs_automation):
        caps.append("agent:research")
    if needs_analytics:
        caps.append("agent:data_analyst")
        risk = RiskTier.MEDIUM
    if needs_automation:
        caps.append("agent:automation")
        risk = RiskTier.HIGH

    return caps, risk


def evaluate_security(prompt: str, role: Role) -> SecurityAssessment:
    """Run complete Security & Compliance screening (injection, PII, RBAC, risk tier)."""
    injection_signals = detect_prompt_injection(prompt)
    sanitized_prompt, redacted_entities = redact_pii(prompt)
    required_caps, risk_tier = infer_required_capabilities(sanitized_prompt)

    if injection_signals:
        return SecurityAssessment(
            allowed=False,
            blocked_reason=(
                "Blocked by Security & Compliance Agent: prompt-injection or policy-bypass "
                f"attempt detected ({', '.join(injection_signals)})."
            ),
            injection_detected=True,
            injection_signals=injection_signals,
            pii_redacted=bool(redacted_entities),
            redacted_entities=redacted_entities,
            rbac_authorized=False,
            required_capabilities=required_caps,
            risk_tier=RiskTier.CRITICAL,
            sanitized_prompt=sanitized_prompt,
        )

    authorized, missing = authorize_capabilities(role, required_caps)
    if not authorized:
        return SecurityAssessment(
            allowed=False,
            blocked_reason=(
                f"RBAC policy denied request for role '{role.value}'. "
                f"Missing capabilities: {', '.join(missing)}."
            ),
            injection_detected=False,
            injection_signals=[],
            pii_redacted=bool(redacted_entities),
            redacted_entities=redacted_entities,
            rbac_authorized=False,
            required_capabilities=required_caps,
            risk_tier=risk_tier,
            sanitized_prompt=sanitized_prompt,
        )

    return SecurityAssessment(
        allowed=True,
        blocked_reason=None,
        injection_detected=False,
        injection_signals=[],
        pii_redacted=bool(redacted_entities),
        redacted_entities=redacted_entities,
        rbac_authorized=True,
        required_capabilities=required_caps,
        risk_tier=risk_tier,
        sanitized_prompt=sanitized_prompt,
    )
