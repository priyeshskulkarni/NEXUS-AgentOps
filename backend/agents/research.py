"""Research Agent: searches enterprise policy documents over governed MCP tools."""

from __future__ import annotations

import time
from typing import Any

from backend.agents.base import BaseSpecialistAgent
from backend.mcp.client import GovernedMCPClient
from backend.models import AgentStepRecord, Role
from backend.telemetry import get_tracer


class ResearchAgent(BaseSpecialistAgent):
    """Retrieves enterprise policy and architecture evidence via MCP."""

    agent_id = "research"

    def __init__(self, mcp_client: GovernedMCPClient | None = None) -> None:
        self.mcp = mcp_client or GovernedMCPClient()

    def run(
        self,
        query: str,
        role: Role,
        run_id: str,
        step_index: int,
    ) -> tuple[dict[str, Any], AgentStepRecord]:
        started = time.perf_counter()
        tracer = get_tracer()
        with tracer.start_as_current_span("agent.research.execute") as span:
            span.set_attribute("nexus.run_id", run_id)
            span.set_attribute("nexus.agent.id", self.agent_id)
            span.set_attribute("agent365.agent.id", self.blueprint.entra_agent_id)

            search_out = self.mcp.call_tool(
                tool_name="search_enterprise_docs",
                arguments={"query": query, "top_k": 3},
                role=role,
                run_id=run_id,
                entra_agent_id=self.blueprint.entra_agent_id,
            )
            matches = search_out.get("matches", [])
            doc_ids = [m["doc_id"] for m in matches]
            span.set_attribute("nexus.research.doc_count", len(matches))

            result = {
                "query": query,
                "citations": matches,
                "doc_ids": doc_ids,
            }
            step = self.build_step(
                step_index=step_index,
                action="mcp_document_research",
                status="completed",
                started_monotonic=started,
                summary=f"Retrieved {len(matches)} enterprise documents via MCP ({', '.join(doc_ids)}).",
                tool_calls=[
                    {
                        "protocol": "mcp-jsonrpc-2.0",
                        "tool_name": "search_enterprise_docs",
                        "arguments": {"query": query, "top_k": 3},
                        "result_count": len(matches),
                    }
                ],
                output=result,
            )
            return result, step
