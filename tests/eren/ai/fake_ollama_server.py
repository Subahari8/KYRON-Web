"""Test helpers for AI-011: a fake Ollama HTTP server on a free local port, and a fake owned-server factory.

Never port 11434, never ``ollama.exe``. The fake records every request with the
window visibility at that moment (``visible`` callable), so tests can check
that nothing is requested while KYRON is hidden.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Callable, Iterable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MODEL = "llama3.2:3b"
HANG_SECONDS = 30.0  # at most; ``stop()`` ends it at once
STOP_SECONDS = 5.0  # for the request threads to end


class _Server(ThreadingHTTPServer):
    """Knows its request threads, so that ``stop()`` can wait for them."""

    daemon_threads = True

    def __init__(self, *arguments: Any) -> None:
        self.ending = threading.Event()  # what hangs on purpose waits for this
        self.request_threads: list[threading.Thread] = []
        super().__init__(*arguments)

    def process_request(self, request: Any, client_address: Any) -> None:
        thread = threading.Thread(target=self.process_request_thread, args=(request, client_address), daemon=True)
        self.request_threads.append(thread)
        thread.start()

    def hold(self, gate: threading.Event | None = None, seconds: float = HANG_SECONDS) -> bool:
        """Wait for ``gate``, or for ``seconds``; return whether the server has been stopped meanwhile."""
        end = time.monotonic() + seconds
        while not self.ending.is_set() and (left := end - time.monotonic()) > 0:
            if gate is None:
                self.ending.wait(left)
            elif gate.wait(min(left, 0.02)):
                break
        return self.ending.is_set()


class FakeOllama:
    """A minimal Ollama: /api/version, /api/tags, /api/ps, /api/generate, /api/chat."""

    def __init__(self, *, models: tuple[str, ...] = (MODEL,), visible: Callable[[], bool] = lambda: True,
                 listen: bool = True, port: int | None = None) -> None:
        """With ``listen=False`` the port is reserved but refuses connections until ``start()`` (Ollama absent)."""
        self.models = list(models)
        self.loaded: dict[str, Any] = {}
        self.slow_unloads: list[float] = []  # seconds in which one unload is not answered, and then one look at the models
        self._slow_look = 0.0
        self.requests: list[tuple[str, str, dict[str, Any], bool]] = []
        self.visible = visible
        self.load_delay = 0.0
        self.load_gate: threading.Event | None = None  # when given: loads wait for it
        self.load_ok = True
        self.on_load: Callable[[], None] | None = None  # called during a real (slow) load, e.g. to advance a clock
        self.chat_gate: threading.Event | None = None  # when given: /api/chat waits for it
        self.says: list[tuple[str, str]] = []  # the next chat answers with their ``done_reason``; then "hi" again
        self.version_status = 200
        self.version_body: Any = {"version": "0.40.24"}
        self.raw_version_reply: bytes | None = None
        self.hang_all = False
        self.chunked = False
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: object) -> None:
                return

            def _read(self) -> dict[str, Any]:
                length = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(length) if length else b""
                try:
                    return json.loads(data) if data else {}
                except ValueError:
                    return {}

            def _send(self, status: int, body: Any) -> None:
                payload = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Connection", "close")
                if fake.chunked:
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    half = len(payload) // 2
                    for part in (payload[:half], payload[half:]):
                        self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
                    self.wfile.write(b"0\r\n\r\n")
                else:
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                self.close_connection = True

            def do_GET(self) -> None:  # noqa: N802
                fake.requests.append(("GET", self.path, {}, fake.visible()))
                if fake.hang_all:
                    self.server.hold()
                    self.close_connection = True
                    return
                if self.path == "/api/version":
                    if fake.raw_version_reply is not None:
                        self.wfile.write(fake.raw_version_reply)
                        self.close_connection = True
                        return
                    self._send(fake.version_status, fake.version_body)
                elif self.path == "/api/tags":
                    self._send(200, {"models": [{"name": m} for m in fake.models]})
                elif self.path == "/api/ps":
                    seconds, fake._slow_look = fake._slow_look, 0.0
                    if seconds:
                        self.server.hold(seconds=seconds)
                    self._send(200, {"models": [{"name": m, "expires_at": str(v)} for m, v in fake.loaded.items()]})
                else:
                    self._send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                body = self._read()
                fake.requests.append(("POST", self.path, body, fake.visible()))
                if fake.hang_all:
                    self.server.hold()
                    self.close_connection = True
                    return
                if self.path == "/api/generate":
                    model, keep = body.get("model"), body.get("keep_alive")
                    loaded = fake.loaded  # that of this life; the next start has another one
                    if keep == 0:
                        if fake.slow_unloads:
                            fake._slow_look = fake.slow_unloads.pop(0)
                            self.server.hold(seconds=fake._slow_look)
                        fake.loaded.pop(model, None)
                        self._send(200, {"model": model, "done": True, "done_reason": "unload"})
                        return
                    if model not in fake.loaded:  # only a real load is slow; a keep-alive change is not
                        if fake.load_gate is not None:
                            self.server.hold(fake.load_gate)
                        if fake.load_delay:
                            self.server.hold(seconds=fake.load_delay)
                        if fake.on_load is not None:
                            fake.on_load()
                    if self.server.ending.is_set():  # this "process" ended meanwhile: its work is lost
                        self.close_connection = True
                        return
                    if not fake.load_ok:
                        self._send(500, {"error": "load failed"})
                        return
                    loaded[model] = keep
                    self._send(200, {"model": model, "done": True, "done_reason": "load"})
                elif self.path == "/api/chat":
                    loaded = fake.loaded
                    if "number" in (body.get("format") or {}).get("properties", {}):  # which command a message could mean: none (Web QM-2)
                        loaded[body.get("model")] = body.get("keep_alive")
                        self._send(200, {"message": {"role": "assistant", "content": '{"number": 0}'}, "done": True, "done_reason": "stop"})
                        return
                    if fake.chat_gate is not None:
                        self.server.hold(fake.chat_gate)
                    if self.server.ending.is_set():
                        self.close_connection = True
                        return
                    loaded[body.get("model")] = body.get("keep_alive")
                    if body.get("keep_alive") == 0:  # it leaves the memory right after the answer
                        loaded.pop(body.get("model"), None)
                    words, reason = fake.says.pop(0) if fake.says else ("hi", "stop")
                    self._send(200, {"message": {"role": "assistant", "content": words}, "done": True, "done_reason": reason})
                else:
                    self._send(404, {"error": "not found"})

        if port is None:
            probe = socket.socket()
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
            probe.close()
        self._handler = Handler
        self._server: _Server | None = None
        self._left: list[threading.Thread] = []  # request threads that an earlier stop could not end
        self.port = port
        if listen:
            self.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "FakeOllama":
        """Listen and answer (again, on the same port, after ``stop()``)."""
        if self._server is None:
            server = _Server(("127.0.0.1", self.port), self._handler)
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
            self._server = server
        return self

    def stop(self) -> None:
        """Stop listening: later connections are refused (as when the Ollama process has ended).

        Also ends what hangs on purpose and waits for every request thread; one that does not end is an error, now
        and at every later stop until it has ended.
        """
        server, self._server = self._server, None
        if server is not None:
            server.ending.set()  # before the next line: a late request then sees it and loads nothing
        self.loaded = {}
        if server is not None:
            server.shutdown()
            server.server_close()
            self._left += server.request_threads
        end = time.monotonic() + STOP_SECONDS
        for thread in self._left:
            thread.join(max(end - time.monotonic(), 0))
        self._left = [thread for thread in self._left if thread.is_alive()]
        assert not self._left, (f"{len(self._left)} request thread(s) of the Ollama stand-in did not end in "
                                f"{STOP_SECONDS} s")

    def paths(self, *, only_hidden: bool = False) -> list[str]:
        return [p for _, p, _, v in self.requests if not only_hidden or not v]

    def generates(self) -> list[dict[str, Any]]:
        return [b for _, p, b, _ in self.requests if p == "/api/generate"]


def stop_all(things: Iterable[Any]) -> None:
    """Stop every one, also if another one fails; then tell all errors."""
    errors = []
    for thing in things:
        try:
            thing.stop()
        except Exception as error:  # noqa: BLE001 - told below
            errors.append(error)
    if errors:
        raise ExceptionGroup("not everything was stopped", errors)


class FakeServer:
    """Stands in for ``OllamaServer``: starting it starts the FakeOllama (as ``ollama serve`` would)."""

    def __init__(self, factory: "FakeServerFactory") -> None:
        self._factory = factory
        self.running = False
        self.terminated = False

    def installed(self) -> bool:
        return self._factory.installed

    def start(self) -> None:
        self._factory.starts += 1
        if self._factory.start_gate is not None:
            self._factory.start_gate.wait(10)
        if self._factory.start_error is not None:
            raise self._factory.start_error
        self.running = True
        self._factory.live += 1
        self._factory.max_live = max(self._factory.max_live, self._factory.live)
        if self._factory.serve and self._factory.ollama is not None:
            self._factory.ollama.start()

    def alive(self) -> bool:
        return self.running and not self._factory.dies

    def terminate(self, timeout: float = 2.0) -> bool:
        if self.running:
            self._factory.live -= 1
            if self._factory.serve and self._factory.ollama is not None:
                self._factory.ollama.stop()  # the owned process tree ended: its port closes
        self.running = False
        self.terminated = True
        self._factory.terminations += 1
        return True


class FakeServerFactory:
    def __init__(self, ollama: FakeOllama | None = None, *, serve: bool = True) -> None:
        self.ollama = ollama
        self.serve = serve
        self.installed = True
        self.starts = 0
        self.terminations = 0
        self.live = 0
        self.max_live = 0
        self.dies = False
        self.start_error: Exception | None = None
        self.start_gate: threading.Event | None = None
        self.made: list[FakeServer] = []

    def __call__(self) -> FakeServer:
        server = FakeServer(self)
        self.made.append(server)
        return server


def wait_for(condition: Callable[[], bool], seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.005)
    return condition()
