"""OpenTelemetry instrumentation with local persistence and optional OTLP/HTTP export for Agent 365."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from backend.config import get_settings
from backend.db import get_store
from backend.models import TraceSpanRecord


class PersistentSpanProcessor(SpanProcessor):
    """Captures finished OpenTelemetry spans into the NEXUS-AgentOps store for live inspection."""

    def on_start(self, span: Any, parent_context: Any = None) -> None:
        return None

    def on_end(self, span: ReadableSpan) -> None:
        if span.context is None:
            return
        start_ns = span.start_time or 0
        end_ns = span.end_time or start_ns
        start_dt = datetime.fromtimestamp(start_ns / 1e9, tz=timezone.utc)
        end_dt = datetime.fromtimestamp(end_ns / 1e9, tz=timezone.utc)
        duration_ms = round((end_ns - start_ns) / 1e6, 2)

        attrs: dict[str, Any] = {}
        if span.attributes:
            for key, value in span.attributes.items():
                attrs[str(key)] = value

        parent_id = (
            f"{span.parent.span_id:016x}" if span.parent is not None else None
        )
        record = TraceSpanRecord(
            span_id=f"{span.context.span_id:016x}",
            trace_id=f"{span.context.trace_id:032x}",
            parent_span_id=parent_id,
            run_id=str(attrs["nexus.run_id"]) if "nexus.run_id" in attrs else None,
            name=span.name,
            status=span.status.status_code.name,
            start_time=start_dt,
            end_time=end_dt,
            duration_ms=duration_ms,
            attributes=attrs,
        )
        try:
            get_store().record_span(record)
        except Exception:
            # Never break request flow if span recording fails during teardown.
            return

    def shutdown(self) -> None:
        return None

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


_INITIALIZED = False


def init_telemetry() -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider with GenAI / Agent 365 attributes."""
    global _INITIALIZED
    settings = get_settings()
    if not _INITIALIZED:
        resource = Resource.create(
            {
                "service.name": settings.otel_service_name,
                "service.version": "1.0.0",
                "deployment.environment": settings.nexus_env,
                "agent365.tenant.id": settings.agent365_tenant_id,
                "agent365.environment": settings.agent365_environment,
            }
        )
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(PersistentSpanProcessor())

        if settings.otel_exporter_otlp_endpoint.strip():
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            exporter = OTLPSpanExporter(
                endpoint=settings.otel_exporter_otlp_endpoint.strip()
            )
            provider.add_span_processor(BatchSpanProcessor(exporter))

        trace.set_tracer_provider(provider)
        _INITIALIZED = True
    return trace.get_tracer("nexus.agentops", "1.0.0")


def get_tracer() -> trace.Tracer:
    """Return initialized NEXUS-AgentOps OpenTelemetry tracer."""
    return init_telemetry()
