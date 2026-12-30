"""Live local Ollama client with strict timeouts, token budgets, and health inspection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from backend.config import Settings, get_settings


@dataclass
class LLMCompletionResult:
    """Normalized model completion payload returned across all providers."""

    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    fallback_triggered: bool = False
    fallback_reason: str | None = None


class OllamaClient:
    """HTTP client for local Ollama inference (tested against local open-weight models)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def base_url(self) -> str:
        return self.settings.ollama_base_url.rstrip("/")

    def health(self) -> dict[str, Any]:
        """Inspect local Ollama daemon availability and installed model tags."""
        url = f"{self.base_url}/api/tags"
        try:
            with httpx.Client(timeout=3.0) as client:
                resp = client.get(url)
                resp.raise_for_status()
                body = resp.json()
            models = [item.get("name", "") for item in body.get("models", [])]
            return {
                "provider": "ollama",
                "status": "online",
                "verification_tier": "locally_verified",
                "base_url": self.base_url,
                "default_model": self.settings.ollama_model,
                "available_models": models,
            }
        except Exception as exc:
            return {
                "provider": "ollama",
                "status": "offline",
                "verification_tier": "locally_verified",
                "base_url": self.base_url,
                "default_model": self.settings.ollama_model,
                "available_models": [],
                "error": str(exc),
            }

    def chat(
        self,
        system_prompt: str,
        user_content: str,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> LLMCompletionResult:
        """Execute a bounded chat completion against local Ollama with explicit timeout and token cap."""
        selected_model = model or self.settings.ollama_model
        token_limit = max_tokens or self.settings.ollama_max_tokens
        payload = {
            "model": selected_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "options": {
                "num_predict": token_limit,
                "temperature": temperature,
            },
        }
        with httpx.Client(timeout=self.settings.ollama_timeout_seconds) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        message = data.get("message") or {}
        text = str(message.get("content", "")).strip()
        if not text:
            raise RuntimeError("Ollama returned an empty message body.")

        return LLMCompletionResult(
            text=text,
            provider="ollama",
            model=selected_model,
            input_tokens=int(data.get("prompt_eval_count", max(1, len(user_content) // 4))),
            output_tokens=int(data.get("eval_count", max(1, len(text) // 4))),
            fallback_triggered=False,
        )
