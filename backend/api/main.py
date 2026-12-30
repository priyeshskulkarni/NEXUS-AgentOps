"""NEXUS-AgentOps FastAPI application entry point."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes_agents import router as agents_router
from backend.api.routes_governance import router as governance_router
from backend.api.routes_protocols import router as protocols_router
from backend.config import get_settings
from backend.db import get_store
from backend.telemetry import init_telemetry
from integrations.router import get_model_router


def create_app() -> FastAPI:
    """Create and configure the NEXUS-AgentOps FastAPI instance."""
    settings = get_settings()
    init_telemetry()
    get_store()

    application = FastAPI(
        title="NEXUS-AgentOps API",
        version="1.0.0",
        description=(
            "Enterprise Multi-Agent Intelligence & Orchestration Platform powered by LangGraph, "
            "Model Context Protocol (MCP), Zero-Trust RBAC, Human-in-the-Loop Approvals, "
            "OpenTelemetry, Ollama, and Microsoft AI Ecosystem integration."
        ),
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Nexus-Role", "X-Nexus-Approval-Granted"],
    )

    application.include_router(agents_router)
    application.include_router(governance_router)
    application.include_router(protocols_router)

    @application.get("/health", tags=["system"])
    def health_check() -> dict[str, Any]:
        return {
            "service": "nexus-agentops",
            "version": "1.0.0",
            "status": "healthy",
            "environment": settings.nexus_env,
            "database": "connected",
            "providers": get_model_router().provider_statuses(),
        }

    return application


app = create_app()
