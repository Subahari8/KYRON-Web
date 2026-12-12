"""AI provider interface for EREN (AI-010 FR-AI-01, FR-AI-03; ADR-003).

A provider answers a list of chat messages with one model and reports every
failure as a typed ``ChatReply`` instead of raising. Nothing in a reply other
than ``text`` comes from the conversation: failure details carry only an
error type or a model name, never message content (ADR-011 D16).

Reworked from KYRON ``services/application/providers/base_ai_provider.py`` and
``models/ai_request.py`` / ``ai_response.py`` (commit ``7485b60``): the
single ``generate(AIRequest)`` call becomes ``chat(messages, model, timeout)``
with typed outcomes (AI-010 §10).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

ROLES = ("system", "user", "assistant")


@dataclass(frozen=True)
class Message:
    """One chat message: ``role`` is ``system``, ``user`` or ``assistant``."""

    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError("Unknown message role.")


class ChatStatus(str, Enum):
    """How a chat request ended (FR-AI-03)."""

    OK = "ok"
    UNAVAILABLE = "unavailable"  # Ollama not reachable
    TIMEOUT = "timeout"
    MODEL_MISSING = "model_missing"
    FAILED = "failed"


@dataclass(frozen=True)
class ChatReply:
    """The result of one chat request.

    ``text`` is the model's answer (only when ``status`` is ``OK``). ``model``
    names the model used. ``error`` names an error type, never content.
    """

    status: ChatStatus
    model: str
    text: str = ""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status is ChatStatus.OK


class ProviderUnavailableError(Exception):
    """The provider could not be reached to list its models."""


class AIProvider(ABC):
    """An AI provider (ADR-003). V1 has exactly one: the local Ollama provider."""

    @property
    @abstractmethod
    def name(self) -> str:
        """The provider's name, for example ``ollama``."""

    @abstractmethod
    def chat(self, messages: list[Message], model: str, timeout: float) -> ChatReply:
        """Answer ``messages`` with ``model`` within ``timeout`` seconds; never raises for transport errors."""

    @abstractmethod
    def available_models(self, timeout: float) -> list[str]:
        """Return the installed model names.

        Raises:
            ProviderUnavailableError: If the provider cannot be reached.
        """
