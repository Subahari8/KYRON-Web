"""The AI service: the V1 Provider Manager (AI-010 FR-AI-01, FR-AI-12; ADR-003; Architecture Authority AA-3).

``AIService`` is EREN's only entry to an AI provider. It holds **one**
configured provider; there is no provider selection, switching or failover
(AA-3). It reads the per-user configuration for every request, so a changed
``ai.json`` applies to the next question, and it turns each provider outcome
into the user-facing text of FR-AI-12.

AI-011 (FR-RM-10, FR-RM-12, FR-RM-14, FR-RM-29): when an ``AIRuntime`` is
composed, a ``chat``-task request first reads the runtime's status snapshot and
never waits for the runtime: while it prepares, the request is refused at once
("still starting"); in a failure state it gets that state's text and asks for
one re-check; when READY it is sent with ``keep_alive: -1``; on an external
server not yet loaded (AVAILABLE) it is sent with ``keep_alive: "5m"`` and a
success asks the runtime to keep the model loaded. ``code`` and ``vision``
requests are unchanged. Starting Ollama is never done here.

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
from eren.ai.runtime import FAILURES, KEEP_LOADED, PREPARING, STAGED_KEEP_ALIVE, STILL_STARTING, AIRuntime, RuntimeState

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
        runtime: AIRuntime | None = None,
    ) -> None:
        """Use ``provider_factory`` (default: the local Ollama provider), ``config_loader`` and the
        optional AI-011 ``runtime``; no I/O here."""
        self._provider_factory = provider_factory or (lambda config: OllamaProvider(config.base_url))
        self._config_loader = config_loader
        self._runtime = runtime

    def chat(self, task: str, messages: list[Message]) -> AIAnswer:
        """Answer ``messages`` with the model configured for ``task``; never raises for provider failures."""
        config = self._config_loader()
        model = config.model_for(task)
        runtime = self._runtime
        if runtime is None or task != "chat":
            reply = self._provider_factory(config).chat(messages, model, config.timeout_seconds)
            return AIAnswer(reply, reply.text if reply.ok else refusal_text(reply, config))
        status = runtime.status()  # an immutable snapshot; never waits (FR-RM-12)
        if status.state in PREPARING:
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error="Starting"), STILL_STARTING)
        if status.state in FAILURES:
            runtime.request_recheck()
            missing = status.state is RuntimeState.MODEL_MISSING
            # §2.6: after later unavailability a chat gets AI-010's existing text; other failures their own.
            text = UNAVAILABLE_TEXT if status.state is RuntimeState.STOPPED_RUNNING else status.text
            return AIAnswer(ChatReply(ChatStatus.MODEL_MISSING if missing else ChatStatus.UNAVAILABLE, model,
                                      error=status.state.value), text)
        if status.state not in (RuntimeState.READY, RuntimeState.AVAILABLE):  # STOPPED: KYRON is ending
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error="Stopped"), UNAVAILABLE_TEXT)
        keep_alive = KEEP_LOADED if status.state is RuntimeState.READY else STAGED_KEEP_ALIVE
        provider = self._provider_factory(config)
        reply = provider.chat(messages, model, config.timeout_seconds, keep_alive=keep_alive)  # type: ignore[call-arg]
        if reply.status is ChatStatus.UNAVAILABLE:
            runtime.report_unavailable()
        elif reply.ok and status.state is RuntimeState.AVAILABLE:
            runtime.request_keep()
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
