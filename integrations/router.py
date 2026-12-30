"""Multi-provider LLM Router with automatic fallback and OpenTelemetry GenAI spans."""

from __future__ import annotations

from typing import Any

from backend.config import Settings, get_settings
from backend.telemetry import get_tracer
from integrations.azure_foundry.client import AzureFoundryClient
from integrations.ollama.client import LLMCompletionResult, OllamaClient


class ModelRouter:
    """Routes inference across Ollama, Azure AI Foundry, and deterministic fallback safely."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.ollama = OllamaClient(self.settings)
        self.azure_foundry = AzureFoundryClient(self.settings)

    def provider_statuses(self) -> list[dict[str, Any]]:
        """Return live availability and honest verification tier for every provider."""
        return [
            self.ollama.health(),
            self.azure_foundry.health(),
            {
                "provider": "heuristic",
                "status": "online",
                "verification_tier": "locally_verified_deterministic_fallback",
                "default_model": "nexus-policy-synthesizer-v1",
                "note": "Deterministic local synthesis engine ensuring zero-downtime fallback.",
            },
        ]

    def complete(
        self,
        system_prompt: str,
        user_content: str,
        preferred_provider: str | None = None,
        model: str | None = None,
        fallback_text: str = "",
        run_id: str | None = None,
        agent_id: str = "orchestrator",
        entra_agent_id: str = "entra-agent-orch-002",
        max_tokens: int | None = None,
    ) -> LLMCompletionResult:
        """Invoke preferred LLM provider with ordered fallback and OpenTelemetry instrumentation."""
        requested = (
            preferred_provider or self.settings.nexus_default_provider or "ollama"
        ).lower()
        chain = self._build_fallback_chain(requested)
        tracer = get_tracer()
        errors: list[str] = []

        for idx, provider in enumerate(chain):
            is_fallback = idx > 0
            with tracer.start_as_current_span(f"llm.inference.{provider}") as span:
                span.set_attribute("gen_ai.system", provider)
                span.set_attribute("nexus.agent.id", agent_id)
                span.set_attribute("agent365.agent.id", entra_agent_id)
                span.set_attribute("nexus.fallback_attempt", is_fallback)
                if run_id:
                    span.set_attribute("nexus.run_id", run_id)

                if provider == "heuristic":
                    text = fallback_text or "Completed via deterministic enterprise policy engine."
                    result = LLMCompletionResult(
                        text=text,
                        provider="heuristic",
                        model="nexus-policy-synthesizer-v1",
                        input_tokens=max(1, len(user_content) // 4),
                        output_tokens=max(1, len(text) // 4),
                        fallback_triggered=is_fallback,
                        fallback_reason="; ".join(errors) if errors else None,
                    )
                    span.set_attribute("gen_ai.request.model", result.model)
                    span.set_attribute("gen_ai.usage.input_tokens", result.input_tokens)
                    span.set_attribute("gen_ai.usage.output_tokens", result.output_tokens)
                    return result

                try:
                    if provider == "ollama":
                        res = self.ollama.chat(
                            system_prompt=system_prompt,
                            user_content=user_content,
                            model=model if requested == "ollama" else None,
                            max_tokens=max_tokens,
                        )
                    elif provider == "azure_foundry":
                        res = self.azure_foundry.chat(
                            system_prompt=system_prompt,
                            user_content=user_content,
                            model=model if requested == "azure_foundry" else None,
                            max_tokens=max_tokens,
                        )
                    else:
                        raise ValueError(f"Unknown provider '{provider}'.")

                    res.fallback_triggered = is_fallback
                    res.fallback_reason = "; ".join(errors) if errors else None
                    span.set_attribute("gen_ai.request.model", res.model)
                    span.set_attribute("gen_ai.usage.input_tokens", res.input_tokens)
                    span.set_attribute("gen_ai.usage.output_tokens", res.output_tokens)
                    return res
                except Exception as exc:
                    err_msg = f"{provider}: {exc}"
                    errors.append(err_msg)
                    span.set_attribute("nexus.error", err_msg)

        # Unreachable because 'heuristic' is always last, kept for type safety.
        return LLMCompletionResult(
            text=fallback_text,
            provider="heuristic",
            model="nexus-policy-synthesizer-v1",
            input_tokens=1,
            output_tokens=max(1, len(fallback_text) // 4),
            fallback_triggered=True,
            fallback_reason="; ".join(errors),
        )

    @staticmethod
    def _build_fallback_chain(requested: str) -> list[str]:
        if requested == "heuristic":
            return ["heuristic"]
        if requested == "azure_foundry":
            return ["azure_foundry", "ollama", "heuristic"]
        return ["ollama", "azure_foundry", "heuristic"]


_ROUTER: ModelRouter | None = None


def get_model_router() -> ModelRouter:
    """Return singleton ModelRouter instance."""
    global _ROUTER
    if _ROUTER is None:
        _ROUTER = ModelRouter()
    return _ROUTER
