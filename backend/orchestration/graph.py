"""Real LangGraph StateGraph orchestrating 5 specialist agents with HITL pause & resume."""

from __future__ import annotations

import uuid
from typing import Any

from langgraph.graph import END, START, StateGraph

from backend.agents.automation import AutomationAgent
from backend.agents.data_analyst import DataAnalystAgent
from backend.agents.orchestrator import OrchestratorAgent
from backend.agents.research import ResearchAgent
from backend.agents.security_compliance import SecurityComplianceAgent
from backend.config import get_settings
from backend.db import DatabaseStore, get_store, utcnow
from backend.models import (
    AgentStepRecord,
    ApprovalDecisionRequest,
    ApprovalRequestRecord,
    ApprovalStatus,
    ChartSpec,
    Role,
    SecurityAssessment,
    TaskRequest,
    TaskRunResponse,
    WorkflowStatus,
)
from backend.orchestration.state import NexusGraphState
from backend.security.approvals import validate_and_resolve_approval
from backend.telemetry import get_tracer
from integrations.router import ModelRouter, get_model_router


class NexusOrchestrationEngine:
    """Compiles and executes the NEXUS-AgentOps LangGraph multi-agent workflow."""

    def __init__(
        self,
        store: DatabaseStore | None = None,
        router: ModelRouter | None = None,
    ) -> None:
        self.store = store or get_store()
        self.router = router or get_model_router()
        self.security_agent = SecurityComplianceAgent()
        self.orchestrator_agent = OrchestratorAgent(router=self.router)
        self.research_agent = ResearchAgent()
        self.analyst_agent = DataAnalystAgent()
        self.automation_agent = AutomationAgent()
        self._graph = self._compile_graph()

    def _compile_graph(self) -> Any:
        builder: StateGraph = StateGraph(NexusGraphState)
        builder.add_node("security_gate", self._node_security_gate)
        builder.add_node("orchestrator_plan", self._node_orchestrator_plan)
        builder.add_node("specialist_research", self._node_research)
        builder.add_node("specialist_analyst", self._node_data_analyst)
        builder.add_node("specialist_automation", self._node_automation)
        builder.add_node("orchestrator_synthesize", self._node_synthesize)

        builder.add_edge(START, "security_gate")
        builder.add_conditional_edges(
            "security_gate",
            self._route_after_security,
            {"allowed": "orchestrator_plan", "blocked": END},
        )
        builder.add_edge("orchestrator_plan", "specialist_research")
        builder.add_edge("specialist_research", "specialist_analyst")
        builder.add_edge("specialist_analyst", "specialist_automation")
        builder.add_edge("specialist_automation", "orchestrator_synthesize")
        builder.add_edge("orchestrator_synthesize", END)
        return builder.compile()

    def run_task(self, request: TaskRequest) -> TaskRunResponse:
        """Execute a governed multi-agent workflow via LangGraph and persist all artifacts."""
        settings = get_settings()
        run_id = f"run-{uuid.uuid4().hex[:10]}"
        conversation_id = self.store.ensure_conversation(
            conversation_id=request.conversation_id,
            user_id=request.user_id,
            role=request.role,
            title=request.prompt,
        )
        history = self.store.get_conversation_messages(conversation_id, limit=10)
        memory_context = [f"{m.sender}: {m.content[:240]}" for m in history]
        self.store.add_message(conversation_id, "user", request.prompt, run_id=run_id)

        provider_req = (request.provider or settings.nexus_default_provider).lower()
        tracer = get_tracer()
        with tracer.start_as_current_span("nexus.workflow.run") as root_span:
            trace_id = f"{root_span.get_span_context().trace_id:032x}"
            root_span.set_attribute("nexus.run_id", run_id)
            root_span.set_attribute("nexus.conversation_id", conversation_id)
            root_span.set_attribute("nexus.user_id", request.user_id)
            root_span.set_attribute("nexus.rbac.role", request.role.value)
            root_span.set_attribute("nexus.provider.requested", provider_req)

            initial_state: NexusGraphState = {
                "run_id": run_id,
                "conversation_id": conversation_id,
                "trace_id": trace_id,
                "user_id": request.user_id,
                "role": request.role.value,
                "prompt": request.prompt,
                "sanitized_prompt": request.prompt,
                "provider_requested": provider_req,
                "model_requested": request.model,
                "memory_context": memory_context,
                "status": WorkflowStatus.RUNNING.value,
                "planned_agents": [],
                "steps": [],
                "research_result": None,
                "analytics_result": None,
                "automation_result": None,
                "charts": [],
                "citations": [],
                "pending_approval": None,
                "provider_used": "deterministic",
                "model_used": "policy-engine",
                "fallback_used": False,
                "final_response": "",
            }

            final_state: dict[str, Any] = self._graph.invoke(initial_state)
            root_span.set_attribute("nexus.workflow.status", final_state["status"])

        now = utcnow()
        response = self._state_to_response(final_state, created_at=now, updated_at=now)
        self.store.save_run(
            run_payload=response.model_dump(mode="json"),
            internal_state=final_state,
        )
        self.store.add_message(
            conversation_id, "assistant", response.final_response, run_id=run_id
        )
        self.store.add_audit_event(
            event_type="workflow_executed",
            actor_id=request.user_id,
            actor_role=request.role.value,
            run_id=run_id,
            agent_id="orchestrator",
            outcome=response.status.value,
            details={
                "planned_agents": response.planned_agents,
                "provider_used": response.provider_used,
                "fallback_used": response.fallback_used,
            },
        )
        return response

    def resume_after_approval(
        self, approval_id: str, decision_req: ApprovalDecisionRequest
    ) -> TaskRunResponse:
        """Resume a paused workflow once a human operator or admin approves/rejects it."""
        resolved = validate_and_resolve_approval(
            store=self.store,
            approval_id=approval_id,
            decision=decision_req.decision,
            actor_id=decision_req.actor_id,
            actor_role=decision_req.actor_role,
            note=decision_req.note,
        )
        loaded = self.store.get_run(resolved.run_id)
        if loaded is None:
            raise KeyError(f"Workflow run '{resolved.run_id}' not found.")
        run_payload, state = loaded

        steps = list(state.get("steps", []))
        next_idx = len(steps) + 1
        tracer = get_tracer()

        with tracer.start_as_current_span("nexus.workflow.resume_hitl") as span:
            span.set_attribute("nexus.run_id", resolved.run_id)
            span.set_attribute("nexus.hitl.approval_id", approval_id)
            span.set_attribute("nexus.hitl.decision", resolved.status.value)

            if resolved.status == ApprovalStatus.APPROVED:
                auto_output, exec_step = self.automation_agent.execute_approved(
                    approval=resolved,
                    approver_role=decision_req.actor_role,
                    step_index=next_idx,
                )
                steps.append(exec_step.model_dump(mode="json"))
                state["automation_result"] = auto_output
                state["status"] = WorkflowStatus.COMPLETED.value
            else:
                state["automation_result"] = {
                    "state": "rejected",
                    "approval_id": approval_id,
                    "tool_name": resolved.tool_name,
                    "decided_by": resolved.decided_by,
                    "note": resolved.decision_note,
                }
                state["status"] = WorkflowStatus.REJECTED.value

            final_text, synth_meta, synth_step = self.orchestrator_agent.synthesize(
                sanitized_prompt=state["sanitized_prompt"],
                memory_context=state.get("memory_context", []),
                research_result=state.get("research_result"),
                analytics_result=state.get("analytics_result"),
                automation_result=state.get("automation_result"),
                preferred_provider=state.get("provider_requested"),
                model=state.get("model_requested"),
                run_id=resolved.run_id,
                step_index=len(steps) + 1,
            )
            steps.append(synth_step.model_dump(mode="json"))
            state["steps"] = steps
            state["pending_approval"] = resolved.model_dump(mode="json")
            state["final_response"] = final_text
            state["provider_used"] = synth_meta["provider_used"]
            state["model_used"] = synth_meta["model_used"]
            state["fallback_used"] = bool(synth_meta["fallback_triggered"])

        created_at = run_payload["created_at"]
        updated_at = utcnow()
        response = self._state_to_response(
            state, created_at=created_at, updated_at=updated_at
        )
        self.store.save_run(
            run_payload=response.model_dump(mode="json"),
            internal_state=state,
        )
        self.store.add_message(
            response.conversation_id,
            "assistant",
            f"[HITL {resolved.status.value.upper()}] {response.final_response}",
            run_id=response.run_id,
        )
        return response

    def _node_security_gate(self, state: NexusGraphState) -> dict[str, Any]:
        role = Role(state["role"])
        assessment, step = self.security_agent.inspect(
            prompt=state["prompt"],
            role=role,
            run_id=state["run_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        steps = [*state.get("steps", []), step.model_dump(mode="json")]
        update: dict[str, Any] = {
            "security": assessment.model_dump(mode="json"),
            "sanitized_prompt": assessment.sanitized_prompt,
            "steps": steps,
        }
        if not assessment.allowed:
            status = (
                WorkflowStatus.BLOCKED_SECURITY.value
                if assessment.injection_detected
                else WorkflowStatus.DENIED_RBAC.value
            )
            update["status"] = status
            update["final_response"] = assessment.blocked_reason or "Request blocked."
        return update

    @staticmethod
    def _route_after_security(state: NexusGraphState) -> str:
        security = state.get("security") or {}
        return "allowed" if security.get("allowed") else "blocked"

    def _node_orchestrator_plan(self, state: NexusGraphState) -> dict[str, Any]:
        assessment = SecurityAssessment.model_validate(state["security"])
        planned, step = self.orchestrator_agent.plan_delegation(
            assessment=assessment,
            run_id=state["run_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        return {
            "planned_agents": planned,
            "steps": [*state.get("steps", []), step.model_dump(mode="json")],
        }

    def _node_research(self, state: NexusGraphState) -> dict[str, Any]:
        if "research" not in state.get("planned_agents", []):
            return {}
        result, step = self.research_agent.run(
            query=state["sanitized_prompt"],
            role=Role(state["role"]),
            run_id=state["run_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        return {
            "research_result": result,
            "citations": result.get("citations", []),
            "steps": [*state.get("steps", []), step.model_dump(mode="json")],
        }

    def _node_data_analyst(self, state: NexusGraphState) -> dict[str, Any]:
        if "data_analyst" not in state.get("planned_agents", []):
            return {}
        result, charts, step = self.analyst_agent.run(
            prompt=state["sanitized_prompt"],
            role=Role(state["role"]),
            run_id=state["run_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        return {
            "analytics_result": result,
            "charts": [c.model_dump(mode="json") for c in charts],
            "steps": [*state.get("steps", []), step.model_dump(mode="json")],
        }

    def _node_automation(self, state: NexusGraphState) -> dict[str, Any]:
        if "automation" not in state.get("planned_agents", []):
            return {}
        auto_output, approval, step = self.automation_agent.propose_action(
            store=self.store,
            prompt=state["sanitized_prompt"],
            analytics_result=state.get("analytics_result"),
            user_id=state["user_id"],
            role=Role(state["role"]),
            run_id=state["run_id"],
            conversation_id=state["conversation_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        return {
            "automation_result": auto_output,
            "pending_approval": approval.model_dump(mode="json"),
            "status": WorkflowStatus.AWAITING_APPROVAL.value,
            "steps": [*state.get("steps", []), step.model_dump(mode="json")],
        }

    def _node_synthesize(self, state: NexusGraphState) -> dict[str, Any]:
        final_text, meta, step = self.orchestrator_agent.synthesize(
            sanitized_prompt=state["sanitized_prompt"],
            memory_context=state.get("memory_context", []),
            research_result=state.get("research_result"),
            analytics_result=state.get("analytics_result"),
            automation_result=state.get("automation_result"),
            preferred_provider=state.get("provider_requested"),
            model=state.get("model_requested"),
            run_id=state["run_id"],
            step_index=len(state.get("steps", [])) + 1,
        )
        current_status = state.get("status", WorkflowStatus.RUNNING.value)
        next_status = (
            WorkflowStatus.AWAITING_APPROVAL.value
            if current_status == WorkflowStatus.AWAITING_APPROVAL.value
            else WorkflowStatus.COMPLETED.value
        )
        return {
            "final_response": final_text,
            "provider_used": meta["provider_used"],
            "model_used": meta["model_used"],
            "fallback_used": bool(meta["fallback_triggered"]),
            "status": next_status,
            "steps": [*state.get("steps", []), step.model_dump(mode="json")],
        }

    @staticmethod
    def _state_to_response(
        state: dict[str, Any], created_at: Any, updated_at: Any
    ) -> TaskRunResponse:
        pending_raw = state.get("pending_approval")
        return TaskRunResponse(
            run_id=state["run_id"],
            conversation_id=state["conversation_id"],
            status=WorkflowStatus(state["status"]),
            prompt=state["prompt"],
            sanitized_prompt=state["sanitized_prompt"],
            user_id=state["user_id"],
            role=Role(state["role"]),
            provider_requested=state["provider_requested"],
            provider_used=state["provider_used"],
            model_used=state["model_used"],
            fallback_used=bool(state.get("fallback_used", False)),
            planned_agents=list(state.get("planned_agents", [])),
            security=SecurityAssessment.model_validate(state["security"]),
            steps=[AgentStepRecord.model_validate(s) for s in state.get("steps", [])],
            charts=[ChartSpec.model_validate(c) for c in state.get("charts", [])],
            citations=list(state.get("citations", [])),
            pending_approval=(
                ApprovalRequestRecord.model_validate(pending_raw)
                if pending_raw
                else None
            ),
            final_response=state["final_response"],
            trace_id=state["trace_id"],
            created_at=created_at,
            updated_at=updated_at,
        )


_ENGINE: NexusOrchestrationEngine | None = None


def get_orchestration_engine() -> NexusOrchestrationEngine:
    """Return singleton LangGraph orchestration engine."""
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = NexusOrchestrationEngine()
    return _ENGINE


def reset_orchestration_engine(
    store: DatabaseStore | None = None, router: ModelRouter | None = None
) -> NexusOrchestrationEngine:
    """Re-initialize singleton orchestration engine (used in tests)."""
    global _ENGINE
    _ENGINE = NexusOrchestrationEngine(store=store, router=router)
    return _ENGINE
