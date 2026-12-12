"""A fake ``urlopen`` for the Ollama provider tests (AI-010 §5). No network."""

from __future__ import annotations

import io
import json
import urllib.error
from typing import Any

PRIVATE_TEXT = "my private question about my bank"


class _Response(io.BytesIO):
    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class FakeOllama:
    """Answers ``/api/chat`` and ``/api/tags`` like Ollama; records requests; can fail on demand."""

    def __init__(self, models: tuple[str, ...] = ("llama3.2:3b", "qwen2.5-coder:7b", "qwen2.5vl:7b")) -> None:
        self.models = list(models)
        self.answer = "Hello, I am EREN."
        self.requests: list[tuple[str, str, dict[str, Any] | None, float]] = []
        self.fail: BaseException | None = None  # raised instead of answering
        self.raw: bytes | None = None  # returned instead of a JSON answer
        self.responses: list[_Response] = []

    def __call__(self, request: Any, timeout: float) -> _Response:
        body = json.loads(request.data.decode("utf-8")) if request.data else None
        self.requests.append((request.get_method(), request.full_url, body, timeout))
        if self.fail is not None:
            raise self.fail
        if self.raw is not None:
            response = _Response(self.raw)
        elif request.full_url.endswith("/api/tags"):
            response = _Response(json.dumps({"models": [{"name": m} for m in self.models]}).encode())
        elif body is not None and body.get("model") not in self.models:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {},  # type: ignore[arg-type]
                                         io.BytesIO(json.dumps({"error": f"model \"{body['model']}\" not found, try pulling it first"}).encode()))
        else:
            response = _Response(json.dumps({"model": body["model"], "message": {"role": "assistant", "content": self.answer}, "done": True}).encode())
        self.responses.append(response)
        return response
