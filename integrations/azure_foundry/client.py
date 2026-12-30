"""Azure AI Foundry / Azure OpenAI inference adapter with honest credential readiness status."""

from __future__ import annotations

from typing import Any

import httpx

from backend.config import Settings, get_settings
from integrations.ollama.client import LLMCompletionResult


class AzureFoundryClient:
    """Adapter for Azure AI Foundry / Azure OpenAI Chat Completions REST API."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.azure_foundry_configured

    def build_chat_endpoint(self, deployment: str | None = None) -> str:
        """Construct the versioned Azure AI Foundry / Azure OpenAI chat completions URL."""
        base = self.settings.azure_foundry_endpoint.rstrip("/")
        dep = deployment or self.settings.azure_foundry_deployment
        api_version = self.settings.azure_foundry_api_version
        return (
            f"{base}/openai/deployments/{dep}/chat/completions"
            f"?api-version={api_version}"
        )

    def build_request_payload(
        self,
        system_prompt: str,
        user_content: str,
        max_tokens: int | None = None,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Build a bounded Azure AI Foundry chat completions payload."""
        token_limit = max_tokens or self.settings.ollama_max_tokens
        return {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "max_tokens": token_limit,
            "temperature": temperature,
        }

    def health(self) -> dict[str, Any]:
        """Report honest configuration and cloud-readiness status without fabricating live access."""
        if not self.is_configured:
            return {
                "provider": "azure_foundry",
                "status": "unconfigured_credentials_required",
                "verification_tier": "adapter_unit_tested_cloud_credentials_required",
                "deployment": self.settings.azure_foundry_deployment,
                "api_version": self.settings.azure_foundry_api_version,
                "project_endpoint_configured": bool(
                    self.settings.azure_foundry_project_endpoint.strip()
                ),
                "note": (
                    "Set AZURE_FOUNDRY_ENDPOINT and AZURE_FOUNDRY_API_KEY in .env "
                    "to execute live cloud inference against Microsoft Foundry."
                ),
            }
        return {
            "provider": "azure_foundry",
            "status": "configured",
            "verification_tier": "credentials_present",
            "endpoint": self.settings.azure_foundry_endpoint,
            "deployment": self.settings.azure_foundry_deployment,
            "api_version": self.settings.azure_foundry_api_version,
        }

    def chat(
        self,
        system_prompt: str,
        user_content: str,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.2,
        http_client: httpx.Client | None = None,
    ) -> LLMCompletionResult:
        """Invoke Azure AI Foundry Chat Completions with explicit timeout and max_tokens."""
        if not self.is_configured:
            raise RuntimeError(
                "Azure AI Foundry credentials are not configured "
                "(AZURE_FOUNDRY_ENDPOINT / AZURE_FOUNDRY_API_KEY missing)."
            )

        deployment = model or self.settings.azure_foundry_deployment
        url = self.build_chat_endpoint(deployment=deployment)
        payload = self.build_request_payload(
            system_prompt=system_prompt,
            user_content=user_content,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        headers = {
            "Content-Type": "application/json",
            "api-key": self.settings.azure_foundry_api_key,
        }

        if http_client is not None:
            resp = http_client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.settings.ollama_timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
        else:
            with httpx.Client(timeout=self.settings.ollama_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Azure AI Foundry returned empty choices list.")
        text = str(choices[0].get("message", {}).get("content", "")).strip()
        usage = data.get("usage") or {}
        return LLMCompletionResult(
            text=text,
            provider="azure_foundry",
            model=deployment,
            input_tokens=int(usage.get("prompt_tokens", max(1, len(user_content) // 4))),
            output_tokens=int(usage.get("completion_tokens", max(1, len(text) // 4))),
            fallback_triggered=False,
        )
