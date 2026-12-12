"""AI-010: provider, configuration, skills and service (FR-AI-01 to FR-AI-05, FR-AI-12; §5 unit tests).

Reworked from KYRON ``tests/test_ai_provider.py``, ``test_ai_service.py`` and
``test_ai_configuration_service.py`` (commit ``7485b60``): a fake transport
instead of ``unittest.mock`` patches, plus the M9 cases.
"""

from __future__ import annotations

import io
import json
import logging
import socket
import urllib.error
from pathlib import Path

import pytest

from eren.ai.config import AIConfig, DEFAULT_MODELS, default_config_path, load_ai_config
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.provider import ChatReply, ChatStatus, Message, ProviderUnavailableError
from eren.ai.service import AIService, refusal_text
from eren.ai.skills import CHAT, Skill
from tests.eren.ai.fake_ollama import PRIVATE_TEXT, FakeOllama

URL = "http://127.0.0.1:11434"


def provider(fake: FakeOllama) -> OllamaProvider:
    return OllamaProvider(URL, urlopen=fake)


def ask(p: OllamaProvider, text: str = "hi", model: str = "llama3.2:3b") -> ChatReply:
    return p.chat([Message("user", text)], model, 30)


# -- provider (FR-AI-02, FR-AI-03) ----------------------------------------------------------------


def test_chat_posts_messages_without_streaming_and_returns_the_answer() -> None:
    fake = FakeOllama()
    reply = provider(fake).chat([Message("system", "s"), Message("user", "hi")], "llama3.2:3b", 42)
    assert (reply.status, reply.text, reply.model) == (ChatStatus.OK, "Hello, I am EREN.", "llama3.2:3b")
    method, url, body, timeout = fake.requests[0]
    assert (method, url, timeout) == ("POST", f"{URL}/api/chat", 42)
    assert body == {"model": "llama3.2:3b", "stream": False,
                    "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]}
    assert all(r.closed for r in fake.responses)


@pytest.mark.parametrize("error, status", [
    (urllib.error.URLError(ConnectionRefusedError(10061, "refused")), ChatStatus.UNAVAILABLE),
    (ConnectionRefusedError(10061, "refused"), ChatStatus.UNAVAILABLE),
    (urllib.error.URLError(socket.gaierror("no host")), ChatStatus.UNAVAILABLE),
    (TimeoutError("timed out"), ChatStatus.TIMEOUT),
    (urllib.error.URLError(TimeoutError("timed out")), ChatStatus.TIMEOUT),
    (urllib.error.HTTPError(URL, 500, "Server Error", {}, io.BytesIO(b"{}")), ChatStatus.FAILED),  # type: ignore[arg-type]
])
def test_transport_failures_are_typed(error: BaseException, status: ChatStatus) -> None:
    fake = FakeOllama()
    fake.fail = error
    assert ask(provider(fake)).status is status


def test_missing_model_is_reported_by_name_only() -> None:
    reply = ask(provider(FakeOllama()), model="nonexistent:1b")
    assert (reply.status, reply.model, reply.text) == (ChatStatus.MODEL_MISSING, "nonexistent:1b", "")


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b'{"message": {"content": "   "}}', b'{"done": true}', b"\xff\xfe"])
def test_malformed_or_empty_answers_fail(raw: bytes) -> None:
    fake = FakeOllama()
    fake.raw = raw
    assert ask(provider(fake)).status is ChatStatus.FAILED


def test_ollama_error_field_is_typed_and_not_copied() -> None:
    fake = FakeOllama()
    fake.raw = json.dumps({"error": f"bad request near: {PRIVATE_TEXT}"}).encode()
    reply = ask(provider(fake), PRIVATE_TEXT)
    assert reply.status is ChatStatus.FAILED and PRIVATE_TEXT not in repr(reply)


def test_no_conversation_text_in_any_failure_reply() -> None:
    for error in (urllib.error.URLError(ConnectionRefusedError()), TimeoutError(PRIVATE_TEXT), ValueError(PRIVATE_TEXT)):
        fake = FakeOllama()
        fake.fail = error
        assert PRIVATE_TEXT not in repr(ask(provider(fake), PRIVATE_TEXT))


def test_available_models_and_unavailable() -> None:
    fake = FakeOllama()
    assert provider(fake).available_models(5) == ["llama3.2:3b", "qwen2.5-coder:7b", "qwen2.5vl:7b"]
    assert fake.requests[0][:2] == ("GET", f"{URL}/api/tags")
    fake.fail = urllib.error.URLError(ConnectionRefusedError())
    with pytest.raises(ProviderUnavailableError):
        provider(fake).available_models(5)


def test_base_url_trailing_slash_is_trimmed() -> None:
    fake = FakeOllama()
    OllamaProvider(URL + "/", urlopen=fake).chat([Message("user", "x")], "llama3.2:3b", 5)
    assert fake.requests[0][1] == f"{URL}/api/chat"


# -- configuration (FR-AI-04, AA-4) ---------------------------------------------------------------


def test_defaults_without_a_file(isolated_local_app_data: Path) -> None:
    assert default_config_path() == isolated_local_app_data / "KYRON" / "ai.json"
    config = load_ai_config()
    assert (config.base_url, config.models, config.timeout_seconds) == (URL, DEFAULT_MODELS, 60.0)
    assert config.models == {"chat": "llama3.2:3b", "code": "qwen2.5-coder:7b", "vision": "qwen2.5vl:7b"}


def test_valid_file_overrides(tmp_path: Path) -> None:
    path = tmp_path / "ai.json"
    path.write_text(json.dumps({"base_url": "http://localhost:11500", "models": {"chat": "qwen2.5-coder:7b"},
                                "timeout_seconds": 120}), encoding="utf-8")
    config = load_ai_config(path)
    assert (config.base_url, config.model_for("chat"), config.model_for("code"), config.timeout_seconds) == (
        "http://localhost:11500", "qwen2.5-coder:7b", "qwen2.5-coder:7b", 120.0)


@pytest.mark.parametrize("content", [
    "not json", "[1]", '{"timeout_seconds": 4}', '{"timeout_seconds": 301}', '{"timeout_seconds": true}',
    '{"timeout_seconds": "60"}', '{"models": {"chat": ""}}', '{"models": {"audio": "x"}}', '{"models": []}',
    '{"base_url": "https://127.0.0.1:11434"}', '{"base_url": "http://example.com:11434"}',
    '{"base_url": "http://192.168.1.5:11434"}', '{"base_url": "http://127.0.0.1:11434/api"}', '{"base_url": 5}',
])
def test_invalid_file_uses_defaults_and_warns_without_content(tmp_path: Path, content: str, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    path = tmp_path / "ai.json"
    path.write_text(content, encoding="utf-8")
    assert load_ai_config(path) == AIConfig()
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and content not in caplog.text


def test_unreadable_file_uses_defaults(tmp_path: Path) -> None:
    path = tmp_path / "ai.json"
    path.write_bytes(b"\xff\xfe\x00bad")
    assert load_ai_config(path) == AIConfig()


# -- skills (FR-AI-05, FR-AI-08) -------------------------------------------------------------------


def test_chat_skill_builds_system_history_user() -> None:
    history = [Message("user", "first"), Message("assistant", "answer")]
    messages = CHAT.messages(history, "second")
    assert [m.role for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[0].content == CHAT.system_prompt and messages[-1].content == "second"
    assert CHAT.task == "chat" and "EREN" in CHAT.system_prompt and "never claim" in CHAT.system_prompt


def test_skill_and_message_validation() -> None:
    with pytest.raises(ValueError):
        Skill("x", "audio", "p")
    with pytest.raises(ValueError):
        Message("tool", "x")


# -- service (FR-AI-01, FR-AI-12, AA-3) -----------------------------------------------------------


def service(fake: FakeOllama, config: AIConfig | None = None) -> AIService:
    return AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: config or AIConfig())


def test_service_uses_the_task_model_and_timeout() -> None:
    fake = FakeOllama()
    config = AIConfig(models={"chat": "qwen2.5-coder:7b", "code": "c", "vision": "v"}, timeout_seconds=90)
    answer = service(fake, config).chat("chat", [Message("user", "hi")])
    assert answer.ok and answer.text == "Hello, I am EREN."
    assert fake.requests[0][2]["model"] == "qwen2.5-coder:7b" and fake.requests[0][3] == 90


def test_service_reads_configuration_for_every_request() -> None:
    fake, loads = FakeOllama(), []
    svc = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: loads.append(1) or AIConfig())
    svc.chat("chat", [Message("user", "a")])
    svc.chat("chat", [Message("user", "b")])
    assert len(loads) == 2


@pytest.mark.parametrize("status, expected", [
    (ChatStatus.UNAVAILABLE, "EREN's AI model isn't available: Ollama is not running. Start Ollama and try again."),
    (ChatStatus.MODEL_MISSING, "The AI model 'llama3.2:3b' isn't installed in Ollama. Install it with: ollama pull llama3.2:3b"),
    (ChatStatus.TIMEOUT, "EREN's AI model did not answer within 60 seconds."),
    (ChatStatus.FAILED, "EREN's AI model could not answer (HTTP 500)."),
])
def test_refusal_texts(status: ChatStatus, expected: str) -> None:
    assert refusal_text(ChatReply(status, "llama3.2:3b", error="HTTP 500"), AIConfig()) == expected


def test_service_never_raises_and_returns_refusal_text() -> None:
    fake = FakeOllama()
    fake.fail = urllib.error.URLError(ConnectionRefusedError())
    answer = service(fake).chat("chat", [Message("user", PRIVATE_TEXT)])
    assert not answer.ok and answer.text.startswith("EREN's AI model isn't available") and PRIVATE_TEXT not in answer.text
