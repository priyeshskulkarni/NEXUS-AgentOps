"""Persistent SQLAlchemy 2.0 repository facade for memory, runs, approvals, traces, and audit logs."""

from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import create_engine, desc, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_settings
from backend.db_models import (
    ApprovalRow,
    AuditEventRow,
    Base,
    ConversationRow,
    MessageRow,
    TraceSpanRow,
    WorkflowRunRow,
    utcnow,
)
from backend.models import (
    ApprovalRequestRecord,
    ApprovalStatus,
    AuditEventRecord,
    ConversationSummary,
    MessageRecord,
    RiskTier,
    Role,
    TraceSpanRecord,
)


def _safe_json_loads(raw: str) -> dict[str, Any]:
    """Parse stored JSON safely with fallback on malformed payloads."""
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


class DatabaseStore:
    """Repository facade managing SQLAlchemy persistence for NEXUS-AgentOps."""

    def __init__(self, database_url: str | None = None) -> None:
        url = database_url or get_settings().database_url
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(url, connect_args=connect_args, future=True)
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False
        )
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        sess = self.session_factory()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()

    def ensure_conversation(
        self, conversation_id: str | None, user_id: str, role: Role, title: str
    ) -> str:
        cid = conversation_id or f"conv-{uuid.uuid4().hex[:10]}"
        now = utcnow()
        with self.session() as sess:
            existing = sess.get(ConversationRow, cid)
            if existing is None:
                sess.add(
                    ConversationRow(
                        conversation_id=cid,
                        user_id=user_id,
                        role=role.value,
                        title=title[:120],
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                existing.updated_at = now
        return cid

    def add_message(
        self, conversation_id: str, sender: str, content: str, run_id: str | None = None
    ) -> MessageRecord:
        msg_id = f"msg-{uuid.uuid4().hex[:10]}"
        now = utcnow()
        with self.session() as sess:
            sess.add(
                MessageRow(
                    message_id=msg_id,
                    conversation_id=conversation_id,
                    sender=sender,
                    content=content,
                    run_id=run_id,
                    created_at=now,
                )
            )
            conv = sess.get(ConversationRow, conversation_id)
            if conv is not None:
                conv.updated_at = now
        return MessageRecord(
            message_id=msg_id,
            conversation_id=conversation_id,
            sender=sender,
            content=content,
            run_id=run_id,
            created_at=now,
        )

    def get_conversation_messages(
        self, conversation_id: str, limit: int = 20
    ) -> list[MessageRecord]:
        with self.session() as sess:
            stmt = (
                select(MessageRow)
                .where(MessageRow.conversation_id == conversation_id)
                .order_by(MessageRow.created_at.asc())
                .limit(limit)
            )
            rows = sess.scalars(stmt).all()
            return [
                MessageRecord(
                    message_id=r.message_id,
                    conversation_id=r.conversation_id,
                    sender=r.sender,
                    content=r.content,
                    run_id=r.run_id,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    def list_conversations(self, limit: int = 30) -> list[ConversationSummary]:
        with self.session() as sess:
            stmt = (
                select(ConversationRow)
                .order_by(desc(ConversationRow.updated_at))
                .limit(limit)
            )
            rows = sess.scalars(stmt).all()
            summaries: list[ConversationSummary] = []
            for row in rows:
                count_stmt = select(MessageRow).where(
                    MessageRow.conversation_id == row.conversation_id
                )
                msg_count = len(sess.scalars(count_stmt).all())
                summaries.append(
                    ConversationSummary(
                        conversation_id=row.conversation_id,
                        user_id=row.user_id,
                        role=Role(row.role),
                        title=row.title,
                        message_count=msg_count,
                        updated_at=row.updated_at,
                    )
                )
            return summaries

    def save_run(
        self,
        run_payload: dict[str, Any],
        internal_state: dict[str, Any] | None = None,
    ) -> None:
        now = utcnow()
        run_id = run_payload["run_id"]
        encoded_payload = json.dumps(run_payload, default=str)
        encoded_state = json.dumps(internal_state or {}, default=str)
        with self.session() as sess:
            existing = sess.get(WorkflowRunRow, run_id)
            if existing is None:
                sess.add(
                    WorkflowRunRow(
                        run_id=run_id,
                        conversation_id=run_payload["conversation_id"],
                        user_id=run_payload["user_id"],
                        role=str(run_payload["role"]),
                        status=str(run_payload["status"]),
                        prompt=run_payload["prompt"],
                        provider_used=run_payload["provider_used"],
                        model_used=run_payload["model_used"],
                        trace_id=run_payload["trace_id"],
                        payload_json=encoded_payload,
                        state_json=encoded_state,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                existing.status = str(run_payload["status"])
                existing.provider_used = run_payload["provider_used"]
                existing.model_used = run_payload["model_used"]
                existing.payload_json = encoded_payload
                if internal_state is not None:
                    existing.state_json = encoded_state
                existing.updated_at = now

    def get_run(self, run_id: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
        with self.session() as sess:
            row = sess.get(WorkflowRunRow, run_id)
            if row is None:
                return None
            return _safe_json_loads(row.payload_json), _safe_json_loads(row.state_json)

    def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.session() as sess:
            stmt = (
                select(WorkflowRunRow)
                .order_by(desc(WorkflowRunRow.updated_at))
                .limit(limit)
            )
            rows = sess.scalars(stmt).all()
            return [_safe_json_loads(r.payload_json) for r in rows]

    def create_approval(self, record: ApprovalRequestRecord) -> ApprovalRequestRecord:
        with self.session() as sess:
            sess.add(
                ApprovalRow(
                    approval_id=record.approval_id,
                    run_id=record.run_id,
                    conversation_id=record.conversation_id,
                    requested_by=record.requested_by,
                    requester_role=record.requester_role.value,
                    agent_id=record.agent_id,
                    entra_agent_id=record.entra_agent_id,
                    tool_name=record.tool_name,
                    risk_tier=record.risk_tier.value,
                    reason=record.reason,
                    payload_json=json.dumps(record.payload, default=str),
                    adaptive_card_json=json.dumps(record.adaptive_card, default=str),
                    status=record.status.value,
                    created_at=record.created_at,
                )
            )
        return record

    def get_approval(self, approval_id: str) -> ApprovalRequestRecord | None:
        with self.session() as sess:
            row = sess.get(ApprovalRow, approval_id)
            return self._row_to_approval(row) if row is not None else None

    def list_approvals(
        self, status: ApprovalStatus | None = None, limit: int = 50
    ) -> list[ApprovalRequestRecord]:
        with self.session() as sess:
            stmt = select(ApprovalRow).order_by(desc(ApprovalRow.created_at)).limit(limit)
            if status is not None:
                stmt = (
                    select(ApprovalRow)
                    .where(ApprovalRow.status == status.value)
                    .order_by(desc(ApprovalRow.created_at))
                    .limit(limit)
                )
            return [self._row_to_approval(r) for r in sess.scalars(stmt).all()]

    def resolve_approval(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        decided_by: str,
        decider_role: Role,
        decision_note: str,
    ) -> ApprovalRequestRecord | None:
        now = utcnow()
        with self.session() as sess:
            row = sess.get(ApprovalRow, approval_id)
            if row is None:
                return None
            row.status = decision.value
            row.decided_by = decided_by
            row.decider_role = decider_role.value
            row.decision_note = decision_note
            row.decided_at = now
            sess.flush()
            return self._row_to_approval(row)

    def record_span(self, span: TraceSpanRecord) -> None:
        with self.session() as sess:
            sess.add(
                TraceSpanRow(
                    span_id=span.span_id,
                    trace_id=span.trace_id,
                    parent_span_id=span.parent_span_id,
                    run_id=span.run_id,
                    name=span.name,
                    status=span.status,
                    start_time=span.start_time,
                    end_time=span.end_time,
                    duration_ms=span.duration_ms,
                    attributes_json=json.dumps(span.attributes, default=str),
                )
            )

    def list_spans(
        self, run_id: str | None = None, limit: int = 100
    ) -> list[TraceSpanRecord]:
        with self.session() as sess:
            if run_id:
                stmt = (
                    select(TraceSpanRow)
                    .where(TraceSpanRow.run_id == run_id)
                    .order_by(TraceSpanRow.start_time.asc())
                    .limit(limit)
                )
            else:
                stmt = (
                    select(TraceSpanRow)
                    .order_by(desc(TraceSpanRow.start_time))
                    .limit(limit)
                )
            return [
                TraceSpanRecord(
                    span_id=r.span_id,
                    trace_id=r.trace_id,
                    parent_span_id=r.parent_span_id,
                    run_id=r.run_id,
                    name=r.name,
                    status=r.status,
                    start_time=r.start_time,
                    end_time=r.end_time,
                    duration_ms=r.duration_ms,
                    attributes=_safe_json_loads(r.attributes_json),
                )
                for r in sess.scalars(stmt).all()
            ]

    def add_audit_event(
        self,
        event_type: str,
        actor_id: str,
        actor_role: str,
        outcome: str,
        run_id: str | None = None,
        agent_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditEventRecord:
        event_id = f"aud-{uuid.uuid4().hex[:10]}"
        now = utcnow()
        with self.session() as sess:
            sess.add(
                AuditEventRow(
                    event_id=event_id,
                    event_type=event_type,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    run_id=run_id,
                    agent_id=agent_id,
                    outcome=outcome,
                    details_json=json.dumps(details or {}, default=str),
                    created_at=now,
                )
            )
        return AuditEventRecord(
            event_id=event_id,
            event_type=event_type,
            actor_id=actor_id,
            actor_role=actor_role,
            run_id=run_id,
            agent_id=agent_id,
            outcome=outcome,
            details=details or {},
            created_at=now,
        )

    def list_audit_events(self, limit: int = 100) -> list[AuditEventRecord]:
        with self.session() as sess:
            stmt = (
                select(AuditEventRow)
                .order_by(desc(AuditEventRow.created_at))
                .limit(limit)
            )
            return [
                AuditEventRecord(
                    event_id=r.event_id,
                    event_type=r.event_type,
                    actor_id=r.actor_id,
                    actor_role=r.actor_role,
                    run_id=r.run_id,
                    agent_id=r.agent_id,
                    outcome=r.outcome,
                    details=_safe_json_loads(r.details_json),
                    created_at=r.created_at,
                )
                for r in sess.scalars(stmt).all()
            ]

    @staticmethod
    def _row_to_approval(row: ApprovalRow) -> ApprovalRequestRecord:
        return ApprovalRequestRecord(
            approval_id=row.approval_id,
            run_id=row.run_id,
            conversation_id=row.conversation_id,
            requested_by=row.requested_by,
            requester_role=Role(row.requester_role),
            agent_id=row.agent_id,
            entra_agent_id=row.entra_agent_id,
            tool_name=row.tool_name,
            risk_tier=RiskTier(row.risk_tier),
            reason=row.reason,
            payload=_safe_json_loads(row.payload_json),
            status=ApprovalStatus(row.status),
            adaptive_card=_safe_json_loads(row.adaptive_card_json),
            decided_by=row.decided_by,
            decider_role=Role(row.decider_role) if row.decider_role else None,
            decision_note=row.decision_note,
            created_at=row.created_at,
            decided_at=row.decided_at,
        )


_STORE: DatabaseStore | None = None


def get_store() -> DatabaseStore:
    """Return singleton DatabaseStore instance."""
    global _STORE
    if _STORE is None:
        _STORE = DatabaseStore()
    return _STORE


def reset_store(database_url: str) -> DatabaseStore:
    """Re-initialize singleton store (used by isolated test fixtures)."""
    global _STORE
    _STORE = DatabaseStore(database_url=database_url)
    return _STORE
