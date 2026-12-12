"""The AI service: the V1 Provider Manager (AI-010 FR-AI-01, FR-AI-12; ADR-003; Architecture Authority AA-3).

``AIService`` is EREN's only entry to an AI provider. It holds **one**
configured provider; there is no provider selection, switching or failover
(AA-3). It reads the per-user configuration for every request, so a changed
``ai.json`` applies to the next question, and it turns each provider outcome
into the user-facing text of FR-AI-12. KYRON never starts Ollama (M9-D4).

Reworked from KYRON ``services/application/ai_service.py`` (commit
``7485b60``): ``set_provider`` (switching) is removed; the request is now a
task-bound chat; the refusal texts are added.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from eren.ai.config import AIConfig, load_ai_config
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.provider import AIProvider, ChatReply, ChatStatus, Message

UNAVAILABLE_TEXT = "EREN's AI model isn't available: Ollama is not running. Start Ollama and try again."
MODEL_MISSING_TEXT = "The AI model '{model}' isn't installed in Ollama. Install it with: ollama pull {model}"
TIMEOUT_TEXT = "EREN's AI model did not answer within {seconds} seconds."
FAILED_TEXT = "EREN's AI model could not answer ({error})."


@dataclass(frozen=True)
class AIAnswer:
    """The service's answer: ``text`` is the model's reply when ``ok``, otherwise the refusal text."""

    reply: ChatReply
    text: str

    @property
    def ok(self) -> bool:
        return self.reply.ok


class AIService:
    """Hold the one configured provider and answer task-bound chats."""

    def __init__(
        self,
        provider_factory: Callable[[AIConfig], AIProvider] | None = None,
        config_loader: Callable[[], AIConfig] = load_ai_config,
    ) -> None:
        """Use ``provider_factory`` (default: the local Ollama provider) and ``config_loader``; no I/O here."""
        self._provider_factory = provider_factory or (lambda config: OllamaProvider(config.base_url))
        self._config_loader = config_loader

    def chat(self, task: str, messages: list[Message]) -> AIAnswer:
        """Answer ``messages`` with the model configured for ``task``; never raises for provider failures."""
        config = self._config_loader()
        model = config.model_for(task)
        reply = self._provider_factory(config).chat(messages, model, config.timeout_seconds)
        return AIAnswer(reply, reply.text if reply.ok else refusal_text(reply, config))


def refusal_text(reply: ChatReply, config: AIConfig) -> str:
    """Return the FR-AI-12 message for a failed ``reply`` (model name or error type only)."""
    if reply.status is ChatStatus.UNAVAILABLE:
        return UNAVAILABLE_TEXT
    if reply.status is ChatStatus.MODEL_MISSING:
        return MODEL_MISSING_TEXT.format(model=reply.model)
    if reply.status is ChatStatus.TIMEOUT:
        return TIMEOUT_TEXT.format(seconds=f"{config.timeout_seconds:g}")
    return FAILED_TEXT.format(error=reply.error or "unknown error")
