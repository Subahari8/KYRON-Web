"""The local Ollama provider (AI-010 FR-AI-02, FR-AI-03; ADR-003; A-4 R6 row 7).

Standard library only. ``chat`` posts ``{base_url}/api/chat`` with
``"stream": false``; ``available_models`` reads ``{base_url}/api/tags``.
Every failure becomes a typed ``ChatReply``:

* connection refused or unreachable → ``UNAVAILABLE``;
* no answer within the timeout → ``TIMEOUT``;
* Ollama reports the model is not installed → ``MODEL_MISSING``;
* any other HTTP error, or a malformed or empty answer → ``FAILED``.

Error details are reduced to an error type: Ollama's error text and the
request body are never copied into a reply, a log or an exception, because
they can contain the conversation (ADR-011 D16). KYRON never starts Ollama
(Owner decision M9-D4).

Reworked from KYRON ``services/application/providers/ollama_provider.py``
(commit ``7485b60``): ``/api/generate`` → ``/api/chat`` with messages; the
model per call (per-task configuration); typed failures instead of error
strings; streaming removed (M9-D6); responses always closed. The injectable
``urlopen`` and the JSON handling are kept.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from eren.ai.provider import AIProvider, ChatReply, ChatStatus, Message, ProviderUnavailableError

PROVIDER_NAME = "ollama"
_MISSING_MODEL_MARKER = "not found"


class OllamaProvider(AIProvider):
    """Talk to a local Ollama server over HTTP."""

    def __init__(self, base_url: str, *, urlopen: Callable[..., Any] | None = None) -> None:
        """Use ``base_url`` (for example ``http://127.0.0.1:11434``); ``urlopen`` is injectable for tests."""
        self._base_url = base_url.rstrip("/")
        self._urlopen = urlopen

    @property
    def name(self) -> str:
        return PROVIDER_NAME

    def chat(self, messages: list[Message], model: str, timeout: float) -> ChatReply:
        """Answer ``messages`` with ``model``; never raises for transport or decoding errors."""
        payload = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
        }
        try:
            data = self._request_json("/api/chat", timeout, payload)
        except urllib.error.HTTPError as error:
            status = ChatStatus.MODEL_MISSING if _is_missing_model(error) else ChatStatus.FAILED
            return ChatReply(status, model, error=f"HTTP {error.code}")
        except (TimeoutError, socket.timeout):
            return ChatReply(ChatStatus.TIMEOUT, model, error="TimeoutError")
        except urllib.error.URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                return ChatReply(ChatStatus.TIMEOUT, model, error="TimeoutError")
            return ChatReply(ChatStatus.UNAVAILABLE, model, error=type(error.reason).__name__)
        except (ConnectionError, OSError) as error:
            return ChatReply(ChatStatus.UNAVAILABLE, model, error=type(error).__name__)
        except (ValueError, UnicodeDecodeError) as error:
            return ChatReply(ChatStatus.FAILED, model, error=type(error).__name__)
        if "error" in data:
            missing = _MISSING_MODEL_MARKER in str(data.get("error", "")).lower()
            return ChatReply(ChatStatus.MODEL_MISSING if missing else ChatStatus.FAILED, model, error="OllamaError")
        message = data.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text.strip():
            return ChatReply(ChatStatus.FAILED, model, error="EmptyAnswer")
        return ChatReply(ChatStatus.OK, model, text=text.strip())

    def available_models(self, timeout: float) -> list[str]:
        """Return the installed model names from ``/api/tags``.

        Raises:
            ProviderUnavailableError: If Ollama cannot be reached or answers badly.
        """
        try:
            data = self._request_json("/api/tags", timeout)
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, ValueError, UnicodeDecodeError) as error:
            raise ProviderUnavailableError(type(error).__name__) from None
        models = data.get("models", [])
        if not isinstance(models, list):
            return []
        return [m["name"] for m in models if isinstance(m, dict) and isinstance(m.get("name"), str)]

    def _request_json(self, path: str, timeout: float, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET (no payload) or POST JSON, decode one JSON object, and always close the response."""
        if payload is None:
            request = urllib.request.Request(f"{self._base_url}{path}", method="GET")
        else:
            request = urllib.request.Request(
                f"{self._base_url}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        opener = self._urlopen or urllib.request.urlopen
        with opener(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")
        return data


def _is_missing_model(error: urllib.error.HTTPError) -> bool:
    """Whether Ollama's HTTP error says the model is not installed (the body is read, never kept)."""
    if error.code != 404:
        return False
    try:
        body = error.read().decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return False
    finally:
        error.close()
    return _MISSING_MODEL_MARKER in body.lower()
