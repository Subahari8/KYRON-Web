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
they can contain the conversation (ADR-011 D16). Starting Ollama is not this
module's job: since AI-011 the owned server is started only by
``integrations/ollama`` (M9-D4 superseded within that scope).

AI-011 (FR-RM-03, FR-RM-08 to FR-RM-10, FR-RM-15, FR-RM-30): ``chat`` takes an
optional ``keep_alive``; ``RawHttpClient`` and ``OllamaRuntimeApi`` carry the
runtime's own requests (identification, model presence, load, keep-alive
change, unload, ``/api/ps``) over a raw socket the runtime owns, so that a
request can be abandoned at once with ``socket.close()`` from another thread
(Q-C4; probe P-5b). No ``makefile()``, ``http.client`` or ``urllib`` is used in
that path.

Reworked from KYRON ``services/application/providers/ollama_provider.py``
(commit ``7485b60``): ``/api/generate`` → ``/api/chat`` with messages; the
model per call (per-task configuration); typed failures instead of error
strings; streaming removed (M9-D6); responses always closed. The injectable
``urlopen`` and the JSON handling are kept.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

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

    def chat(self, messages: list[Message], model: str, timeout: float,
             keep_alive: int | str | None = None) -> ChatReply:
        """Answer ``messages`` with ``model``; never raises for transport or decoding errors.

        ``keep_alive`` (AI-011 FR-RM-10) is sent only when given.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
        }
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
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


# -- AI-011: the runtime's own requests over a raw socket (FR-RM-30) -----------------------------------------

MAX_RESPONSE_BYTES = 1_048_576  # bounded responses (identification, tags, ps and load answers are small)
IDENT_OLLAMA, IDENT_ABSENT, IDENT_OTHER, IDENT_NO_ANSWER = "ollama", "absent", "other", "no_answer"


class RequestAbandoned(Exception):
    """The request's socket was closed by another thread (the window was hidden, or KYRON is stopping)."""


class SocketSlot:
    """The one in-flight runtime socket, which another thread may close at once (non-blocking, Q-C4).

    ``close()`` also blocks the slot until ``open()``: a request that connects after
    the close (in the gap before it registers its socket) is abandoned at once.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._socket: socket.socket | None = None
        self._closed = False
        self._blocked = False

    def hold(self, sock: socket.socket) -> bool:
        """Register ``sock`` as in flight; False when the slot is blocked (the caller abandons the request)."""
        with self._lock:
            if self._blocked:
                return False
            self._socket, self._closed = sock, False
            return True

    def open(self) -> None:
        """Allow requests again (the window is shown, or shutdown's own requests begin)."""
        with self._lock:
            self._blocked = False

    def release(self) -> bool:
        """Forget the socket; return whether it was closed by ``close()`` meanwhile."""
        with self._lock:
            closed, self._socket, self._closed = self._closed, None, False
            return closed

    def close(self) -> None:
        """Close the in-flight socket, if any, and block new ones. Returns at once; safe from any thread."""
        with self._lock:
            self._blocked = True
            sock, self._socket = self._socket, None
            if sock is not None:
                self._closed = True
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


class RawHttpClient:
    """A minimal HTTP/1.1 client on a raw socket to the local ``base_url`` (FR-RM-30).

    One request per connection (``Connection: close``); the response is read to EOF
    under one deadline, with ``Content-Length`` or ``chunked`` bodies, at most
    ``MAX_RESPONSE_BYTES``. Errors: ``ConnectionRefusedError`` (nothing listening),
    ``TimeoutError`` (no complete answer in time), ``RequestAbandoned`` (closed by
    another thread), ``ValueError`` (not HTTP or not a JSON object).
    """

    def __init__(self, base_url: str, slot: SocketSlot | None = None) -> None:
        parts = urlsplit(base_url)
        if parts.scheme != "http" or not parts.hostname:
            raise ValueError("base_url must be http.")
        self._host = parts.hostname
        self._port = parts.port or 80
        self._slot = slot

    def request(self, method: str, path: str, body: dict[str, Any] | None, timeout: float) -> tuple[int, dict[str, Any]]:
        deadline = time.monotonic() + max(timeout, 0.0)
        data = b"" if body is None else json.dumps(body).encode("utf-8")
        head = (f"{method} {path} HTTP/1.1\r\nHost: {self._host}:{self._port}\r\nConnection: close\r\n"
                f"Accept: application/json\r\nContent-Length: {len(data)}\r\n")
        if body is not None:
            head += "Content-Type: application/json\r\n"
        sock = self._connect(max(timeout, 0.001))
        if self._slot is not None and not self._slot.hold(sock):
            sock.close()
            raise RequestAbandoned()
        chunks: list[bytes] = []
        try:
            sock.sendall(head.encode("ascii") + b"\r\n" + data)
            size = 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("deadline")
                sock.settimeout(remaining)
                chunk = sock.recv(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    raise ValueError("response too large")
                chunks.append(chunk)
        except (socket.timeout, TimeoutError):
            abandoned = self._slot is not None and self._slot.release()
            sock.close()
            if abandoned:
                raise RequestAbandoned() from None
            raise TimeoutError("deadline") from None
        except OSError:
            abandoned = self._slot is not None and self._slot.release()
            try:
                sock.close()
            except OSError:
                pass
            if abandoned:
                raise RequestAbandoned() from None
            raise
        if self._slot is not None and self._slot.release():
            sock.close()
            raise RequestAbandoned()
        sock.close()
        return _parse_response(b"".join(chunks))

    def _connect(self, timeout: float) -> socket.socket:
        """Open the connection (separate method so tests can guard or replace it).

        On Windows a refused connection is retried by the system for about 2 s,
        which is the whole request limit, so "nothing is listening" would read as
        "no answer". SYN retransmissions are turned off for this socket so a
        refusal is seen at once (FR-RM-03: refused = absent).
        """
        error: OSError | None = None
        for family, kind, proto, _, address in socket.getaddrinfo(self._host, self._port, type=socket.SOCK_STREAM):
            sock = socket.socket(family, kind, proto)
            try:
                _no_syn_retransmissions(sock)
                sock.settimeout(timeout)
                sock.connect(address)
                return sock
            except OSError as failure:
                sock.close()
                error = failure
        raise error if error is not None else OSError("no address")


_SIO_TCP_INITIAL_RTO = 0x98000011  # Winsock: _WSAIOW(IOC_VENDOR, 17)
_RTO_UNSPECIFIED_RTT = 0xFFFF
_RTO_NO_SYN_RETRANSMISSIONS = 0xFE


def _no_syn_retransmissions(sock: socket.socket) -> None:
    """Best effort: make a refused connection fail at once on Windows; nothing elsewhere."""
    if not hasattr(socket, "SIO_LOOPBACK_FAST_PATH"):  # Windows only
        return
    import ctypes
    from ctypes import wintypes

    class _InitialRto(ctypes.Structure):
        _fields_ = [("Rtt", ctypes.c_ushort), ("MaxSynRetransmissions", ctypes.c_ubyte)]

    params = _InitialRto(_RTO_UNSPECIFIED_RTT, _RTO_NO_SYN_RETRANSMISSIONS)
    returned = wintypes.DWORD()
    try:
        ctypes.WinDLL("ws2_32").WSAIoctl(ctypes.c_size_t(sock.fileno()), wintypes.DWORD(_SIO_TCP_INITIAL_RTO),
                                         ctypes.byref(params), ctypes.sizeof(params), None, 0,
                                         ctypes.byref(returned), None, None)
    except (OSError, AttributeError):
        return


def _parse_response(raw: bytes) -> tuple[int, dict[str, Any]]:
    head, separator, body = raw.partition(b"\r\n\r\n")
    if not separator:
        raise ValueError("no HTTP header")
    lines = head.decode("latin-1").split("\r\n")
    status_parts = lines[0].split(" ", 2)
    if len(status_parts) < 2 or not status_parts[0].startswith("HTTP/") or not status_parts[1].isdigit():
        raise ValueError("not HTTP")
    headers = {name.strip().lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
    if headers.get("transfer-encoding", "").lower() == "chunked":
        body = _dechunk(body)
    elif "content-length" in headers:
        length = int(headers["content-length"])
        if len(body) < length:
            raise ValueError("incomplete body")
        body = body[:length]
    data = json.loads(body.decode("utf-8")) if body.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    return int(status_parts[1]), data


def _dechunk(body: bytes) -> bytes:
    out, rest = [], body
    while True:
        size_line, separator, rest = rest.partition(b"\r\n")
        if not separator:
            raise ValueError("bad chunk")
        size = int(size_line.split(b";")[0].strip() or b"0", 16)
        if size == 0:
            return b"".join(out)
        if len(rest) < size + 2:
            raise ValueError("bad chunk")
        out.append(rest[:size])
        rest = rest[size + 2:]


def model_matches(wanted: str, name: str) -> bool:
    """Whether Ollama's model ``name`` is the configured ``wanted`` (an untagged name means ``:latest``)."""
    full = wanted if ":" in wanted else wanted + ":latest"
    return name == wanted or name == full


class OllamaRuntimeApi:
    """The runtime's requests to the local Ollama (FR-RM-03, FR-RM-08, FR-RM-09, FR-RM-15)."""

    def __init__(self, client: RawHttpClient) -> None:
        self._client = client

    def identify(self, timeout: float) -> str:
        """Return ``ollama``, ``absent`` (nothing listening), ``other`` (a different service) or ``no_answer``.

        Raises:
            RequestAbandoned: If the socket was closed by another thread.
        """
        half = max(timeout, 0.0)
        try:
            status, version = self._client.request("GET", "/api/version", None, half)
            if status != 200 or not isinstance(version.get("version"), str) or not version["version"].strip():
                return IDENT_OTHER
            status, tags = self._client.request("GET", "/api/tags", None, half)
            if status != 200 or not isinstance(tags.get("models"), list):
                return IDENT_OTHER
        except ConnectionRefusedError:
            return IDENT_ABSENT
        except TimeoutError:
            return IDENT_NO_ANSWER
        except RequestAbandoned:
            raise
        except (ValueError, UnicodeDecodeError, ConnectionResetError, ConnectionAbortedError):
            return IDENT_OTHER
        except OSError:
            return IDENT_ABSENT
        return IDENT_OLLAMA

    def has_model(self, model: str, timeout: float) -> bool:
        status, tags = self._client.request("GET", "/api/tags", None, timeout)
        names = [m.get("name") for m in tags.get("models", []) if isinstance(m, dict)]
        return status == 200 and any(isinstance(n, str) and model_matches(model, n) for n in names)

    def loaded(self, model: str, timeout: float) -> bool:
        status, ps = self._client.request("GET", "/api/ps", None, timeout)
        names = [m.get("name") or m.get("model") for m in ps.get("models", []) if isinstance(m, dict)]
        return status == 200 and any(isinstance(n, str) and model_matches(model, n) for n in names)

    def load(self, model: str, keep_alive: int | str, timeout: float) -> bool:
        """Load ``model`` without a prompt; True only when Ollama answers ``done_reason: load``."""
        status, data = self._client.request("POST", "/api/generate", {"model": model, "keep_alive": keep_alive},
                                            timeout)
        return status == 200 and data.get("done") is True and data.get("done_reason") == "load"

    def set_keep_alive(self, model: str, keep_alive: int | str, timeout: float) -> bool:
        status, data = self._client.request("POST", "/api/generate", {"model": model, "keep_alive": keep_alive},
                                            timeout)
        return status == 200 and data.get("done") is True

    def unload(self, model: str, timeout: float) -> bool:
        """Ask Ollama to unload ``model`` (``keep_alive: 0``); True when Ollama accepted the request."""
        status, data = self._client.request("POST", "/api/generate", {"model": model, "keep_alive": 0}, timeout)
        return status == 200 and data.get("done") is True
