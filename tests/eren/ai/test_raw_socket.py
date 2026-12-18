"""AI-011 raw-socket client and source checks (T-31, T-21). Local sockets on free ports only."""

from __future__ import annotations

import inspect
import re
import socket
import threading
import time
from pathlib import Path

import pytest

from eren.ai import ollama_provider
from eren.ai.ollama_provider import (
    IDENT_ABSENT,
    IDENT_OLLAMA,
    OllamaRuntimeApi,
    RawHttpClient,
    RequestAbandoned,
    SocketSlot,
    _parse_response,
    model_matches,
)
from tests.eren.ai.fake_ollama_server import FakeOllama

REPO_ROOT = Path(__file__).resolve().parents[3]


class Silent:
    """Accepts connections and never answers."""

    def __init__(self) -> None:
        self._listener = socket.socket()
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(32)
        self.port = self._listener.getsockname()[1]
        self.accepted = threading.Event()
        self._held: list[socket.socket] = []
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            try:
                conn, _ = self._listener.accept()
            except OSError:
                return
            self._held.append(conn)
            self.accepted.set()

    def close(self) -> None:
        self._listener.close()
        for conn in self._held:
            conn.close()


@pytest.fixture
def silent():  # type: ignore[no-untyped-def]
    server = Silent()
    yield server
    server.close()


# -- T-31 cancellation ----------------------------------------------------------------------------------------------

def test_t31_close_from_another_thread_releases_the_blocked_read_within_50_ms_20_of_20(silent: Silent) -> None:
    times: list[float] = []
    for _ in range(20):
        slot = SocketSlot()
        client = RawHttpClient(f"http://127.0.0.1:{silent.port}", slot)
        outcome: list[BaseException] = []
        silent.accepted.clear()

        def run() -> None:
            try:
                client.request("POST", "/api/generate", {"model": "m"}, 10.0)
            except BaseException as error:  # noqa: BLE001 - recorded for the assertion
                outcome.append(error)

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        assert silent.accepted.wait(2)
        time.sleep(0.05)  # now blocked in recv
        began = time.perf_counter()
        slot.close()
        assert time.perf_counter() - began < 0.005  # the close itself never blocks (Q-C4)
        worker.join(1)
        times.append(time.perf_counter() - began)
        assert not worker.is_alive() and outcome and isinstance(outcome[0], RequestAbandoned)
    assert max(times) < 0.05, times


def test_t31_deadline_is_kept_with_settimeout(silent: Silent) -> None:
    client = RawHttpClient(f"http://127.0.0.1:{silent.port}", SocketSlot())
    began = time.perf_counter()
    with pytest.raises(TimeoutError):
        client.request("GET", "/api/version", None, 0.2)
    assert 0.15 <= time.perf_counter() - began < 0.8


def test_t31_a_closed_slot_abandons_a_request_that_starts_afterwards(silent: Silent) -> None:
    slot = SocketSlot()
    slot.close()
    client = RawHttpClient(f"http://127.0.0.1:{silent.port}", slot)
    with pytest.raises(RequestAbandoned):
        client.request("GET", "/api/version", None, 2.0)
    slot.open()
    with pytest.raises(TimeoutError):
        client.request("GET", "/api/version", None, 0.05)


def test_t31_refused_is_seen_at_once_and_means_absent() -> None:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    api = OllamaRuntimeApi(RawHttpClient(f"http://127.0.0.1:{port}", SocketSlot()))
    began = time.perf_counter()
    assert api.identify(2.0) == IDENT_ABSENT
    assert time.perf_counter() - began < 0.5  # Windows would otherwise retry for about 2 s


@pytest.mark.parametrize("chunked", [False, True])
def test_t31_content_length_and_chunked_answers_are_parsed(chunked: bool) -> None:
    fake = FakeOllama()
    fake.chunked = chunked
    try:
        api = OllamaRuntimeApi(RawHttpClient(fake.base_url, SocketSlot()))
        assert api.identify(2.0) == IDENT_OLLAMA
        assert api.has_model("llama3.2:3b", 2.0)
    finally:
        fake.stop()


def test_t31_parser_cases() -> None:
    assert _parse_response(b"HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\n{\"a\": 1}") == (200, {"a": 1})
    assert _parse_response(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\n{\"a\"\r\n4\r\n: 1}\r\n0\r\n\r\n") \
        == (200, {"a": 1})
    for raw in (b"", b"garbage", b"HTTP/1.1 200 OK\r\n\r\n<html>", b"SSH-2.0\r\n\r\n"):
        with pytest.raises(ValueError):
            _parse_response(raw)
    assert model_matches("llama3.2", "llama3.2:latest") and not model_matches("llama3.2:3b", "llama3.2:1b")


def test_t31_runtime_requests_use_only_the_raw_socket_client() -> None:
    source = inspect.getsource(RawHttpClient) + inspect.getsource(OllamaRuntimeApi) + inspect.getsource(SocketSlot)
    for forbidden in ("makefile", "http.client", "urllib", "urlopen", "HTTPConnection"):
        assert forbidden not in source
    runtime_source = (REPO_ROOT / "eren" / "ai" / "runtime.py").read_text(encoding="utf-8")
    assert "import socket" not in runtime_source and "urllib" not in runtime_source


# -- T-21 source checks ----------------------------------------------------------------------------------------------

AI_011_FILES = [
    "eren/ai/runtime.py", "eren/ai/ollama_provider.py", "eren/ai/service.py", "eren/core/facade.py",
    "integrations/ollama/__init__.py", "integrations/ollama/server.py",
    "desktop/ui/eren_bridge.py", "desktop/ui/main_window.py", "desktop/ui/window_manager.py",
]


def _code(path: str) -> str:
    return (REPO_ROOT / path).read_text(encoding="utf-8")


def test_t21_subprocess_only_in_the_ollama_server_adapter() -> None:
    for path in AI_011_FILES:
        uses = re.search(r"^\s*(import subprocess|from subprocess import)", _code(path), re.MULTILINE)
        assert bool(uses) == (path == "integrations/ollama/server.py"), path


def test_t21_no_shell_by_name_ending_or_hard_exit() -> None:
    forbidden = ("taskkill", "shell=True", "os.system", "os._exit", "os.kill", "PROCESS_TERMINATE", "pkill",
                 "killall", "psutil", "Stop-Process", "wmic", "os.startfile", "CreateToolhelp32Snapshot")
    for path in AI_011_FILES:
        code = _code(path)
        for word in forbidden:
            assert word not in code, (path, word)


def test_t21_ending_only_through_the_job_or_our_own_handle() -> None:
    code = _code("integrations/ollama/server.py")
    assert "TerminateJobObject" in code and "process.kill()" in code
    assert code.count("process.kill()") == 1  # only after a failed assignment (FR-RM-05)
    assert ".TerminateProcess(" not in code and "OpenProcess(_SYNCHRONIZE" in code  # handles opened only to wait


def test_t21_no_pull_type_or_model_changing_path() -> None:
    for path in ("eren/ai/runtime.py", "eren/ai/ollama_provider.py", "eren/ai/service.py",
                 "integrations/ollama/server.py"):
        code = _code(path)
        for endpoint in ("/api/pull", "/api/push", "/api/create", "/api/copy", "/api/delete", "/api/blobs"):
            assert endpoint not in code, (path, endpoint)


def test_t21_requests_go_only_to_base_url() -> None:
    code = _code("eren/ai/ollama_provider.py")
    assert code.count("getaddrinfo(") == 1 and "create_connection" not in code
    source = code[code.index("    def _connect"):code.index("def _no_syn_retransmissions")]  # the real one
    assert "getaddrinfo(self._host, self._port" in source
    client = RawHttpClient("http://127.0.0.1:12345", SocketSlot())
    assert (client._host, client._port) == ("127.0.0.1", 12345)  # noqa: SLF001
    assert ollama_provider.MAX_RESPONSE_BYTES == 1_048_576
