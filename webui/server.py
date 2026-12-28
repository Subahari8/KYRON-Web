"""The local server of KYRON Web (M2 steps 3 and 4): the only file of ``webui`` that uses the network.

It listens on 127.0.0.1 and nowhere else, on one fixed port that it does not share. ``webui.gate`` decides what
is allowed, ``webui.messages`` talks to EREN; here are only connections, limits and answers. The page is four
files, read once at the start; no address in a request ever becomes a path.

The code editor (Monaco, foreign code) is a page of its own in a frame. Its rules lock it in: it cannot reach KYRON's page
or key, asks nothing of any server, and only passes text to KYRON's page. So the rules of KYRON's own page stay strict.

Python's own web server is not used: it shares its port, looks up the computer's name, changes some addresses
before anybody can check them, accepts odd requests, and limits only each pause, not the whole time.

One connection carries one request, on its own thread. Text, codes and keys are never logged.
"""

from __future__ import annotations

import json
import logging
import re
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from eren.core.contracts import ErenUnavailableError, InvalidRequestError
from eren.core.web_facade import SettingsProblem
from webui.diagnostics import describe
from webui import gate
from webui.gate import ADDRESS, EDITOR, MAX_BODY, PORT, Gate, Refused, Route, SignIn
from webui.messages import WAIT_SECONDS, Messages, Updates

_LOGGER = logging.getLogger(__name__)

MAX_HEAD = 16 * 1024  # bytes of the first line and all header lines
MAX_CONNECTIONS = 16  # Brave opens six for the page and six more for the editor in its frame
MAX_WAITING = 4  # pages waiting for news; the other places stay free for messages
REQUEST_SECONDS = 10.0  # until a request has arrived completely, and again until its answer is taken
SLOW_SECONDS = 1.0  # a wrong code or key is answered later
FINISH_SECONDS = 2.0  # at the stop, for requests in progress
CLOSE_SECONDS = 3.0  # then for their threads, which give up their connections
PIECE_SECONDS = 0.25  # nobody waits longer than this without looking whether it still may

_PIECE = re.compile(r"(a?)([0-9]{1,9})/([0-9]{1,2})", re.ASCII)
_KEY = re.compile(r"[1-9][0-9]{0,8}")
_DESCRIPTION = re.compile(r"([1-9][0-9]{0,8}) (.{0,300})", re.DOTALL)
_ITEM = re.compile(r"([1-9][0-9]{0,8})( yes)?")
_FIRST_LINE = re.compile(rb"([A-Z]{1,16}) ([\x21-\x7e]{1,2048}) HTTP/1\.1")
_HEADER_LINE = re.compile(rb"([!#$%&'*+\-.^_`|~0-9A-Za-z]+):[ \t]*+([\t\x20-\x7e\x80-\xff]*)")  # *+ never goes back
_WORDS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found",
          405: "Method Not Allowed", 411: "Length Required", 413: "Content Too Large", 415: "Unsupported Media Type",
          500: "Internal Server Error", 503: "Service Unavailable"}
_ALWAYS = ("Connection: close", "Cache-Control: no-store", "X-Content-Type-Options: nosniff", "Referrer-Policy: no-referrer",
           "Cross-Origin-Opener-Policy: same-origin", "Permissions-Policy: microphone=(), camera=()")
_HEADERS = (*_ALWAYS, "X-Frame-Options: DENY", "Cross-Origin-Resource-Policy: same-origin",
            "Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; "
            # the browser itself refuses foreign code and text that would become code
            "require-trusted-types-for 'script'; trusted-types 'none'")

# the editor's files hold nothing private; its frame has no origin of its own, so for the browser it is a foreign page
_EDITOR_FILE_HEADERS = (*_ALWAYS, "X-Frame-Options: DENY", "Cross-Origin-Resource-Policy: cross-origin",
                        "Content-Security-Policy: default-src 'none'; frame-ancestors 'none'")

STATIC = Path(__file__).resolve().parent / "static"
_FILES = {Route.PAGE: ("index.html", "text/html"), Route.SCRIPT: ("app.js", "text/javascript"),
          Route.STYLE: ("style.css", "text/css"), Route.LOGO: ("logo.webp", "image/webp")}


class PortUnavailable(RuntimeError):
    """The port cannot be used; the message is safe to show."""


class PageMissing(RuntimeError):
    """A file of the page cannot be read; the message is safe to show."""


@dataclass(frozen=True)
class _Content:
    """What an answer holds."""

    kind: str
    body: bytes
    headers: tuple[str, ...] = _HEADERS


class _Gone(Exception):
    """The other side went away, or was too slow; there is nobody to answer."""


class _Connection:
    """One connection. Every wait is made of short pieces, because on Windows nobody else can end a longer one."""

    def __init__(self, connection: socket.socket, stopping: threading.Event, given_up: threading.Event) -> None:
        self._socket, self._given_up = connection, given_up
        self._ends = stopping  # until something has arrived there is nothing to finish: it ends with the stop

    def receive(self, deadline: float) -> bytes:
        """Return the next bytes, at least one.

        Raises:
            _Gone: If nothing more comes, ``deadline`` has passed or the server gives up.
        """
        data = self._until(deadline, lambda: self._socket.recv(MAX_BODY))
        if not data:
            raise _Gone
        self._ends = self._given_up
        return data

    def send(self, data: bytes, deadline: float) -> None:
        """Send all of ``data``, or raise ``_Gone`` as ``receive`` does."""
        rest = memoryview(data)
        while rest:
            rest = rest[self._until(deadline, lambda: self._socket.send(rest[:65536])):]

    def finish(self) -> None:
        """Let the other side read the answer: closing while its own data is unread would discard it."""
        self._socket.shutdown(socket.SHUT_WR)
        end = time.monotonic() + 1.0
        while self._until(end, lambda: self._socket.recv(65536)):
            pass

    def has_gone(self) -> bool:
        """Whether the other side has closed the connection."""
        self._socket.setblocking(False)
        try:
            return not self._socket.recv(1, socket.MSG_PEEK)
        except BlockingIOError:
            return False

    def _until[T](self, deadline: float, action: Callable[[], T]) -> T:
        while not self._ends.is_set() and (left := deadline - time.monotonic()) > 0:
            self._socket.settimeout(min(left, PIECE_SECONDS))
            try:
                return action()
            except TimeoutError:
                pass
        raise _Gone


class LocalServer:
    """The server of one run. It takes ``messages`` over and closes them when it stops."""

    def __init__(self, messages: Messages, sign_in: SignIn, lost: Callable[[Exception], None],
                 port: int | None = None) -> None:
        """Nothing is opened yet.

        Args:
            messages: The hand-over to EREN.
            sign_in: The code and key of this run.
            lost: Called once, on the server's thread, if the server ends although nobody stopped it.
            port: For tests only; the fixed port otherwise.

        Raises:
            PageMissing: If a file of the page cannot be read.
        """
        self._files, self._editor = _files(), _editor_files()
        self._messages, self._gate, self._sign_in, self._lost = messages, Gate(sign_in), sign_in, lost
        self._port = PORT if port is None else port
        self._listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._stopping, self._given_up = threading.Event(), threading.Event()
        self._places = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._waiting = threading.BoundedSemaphore(MAX_WAITING)
        self._lock = threading.Lock()
        self._requests: set[threading.Thread] = set()
        self._accepting = threading.Thread(target=self._accept, name="webui-server", daemon=True)

    @property
    def address(self) -> tuple[str, int]:
        """Where the server really listens, as Windows says."""
        return self._listener.getsockname()

    def start(self) -> None:
        """Open the port, for this program alone, and begin to answer.

        Raises:
            PortUnavailable: If the port cannot be had. No other port is tried.
        """
        try:
            self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            self._listener.bind((ADDRESS, self._port))
            self._listener.listen(MAX_CONNECTIONS)
        except OSError as error:
            self._listener.close()
            _LOGGER.error("The local server was not started (Windows error %s).", error.winerror)
            raise PortUnavailable(f"Port {self._port} is used by another program or kept by Windows. "
                                  "KYRON Web uses no other port.") from error
        host, port = self.address
        if host != ADDRESS or (self._port and port != self._port):
            self._listener.close()
            raise PortUnavailable("Windows opened another address than the one asked for.")
        self._accepting.start()
        _LOGGER.info("The local server listens on %s:%d.", host, port)

    def stop(self) -> bool:
        """Close the port, free waiting pages, let requests finish and then give up the others.

        Returns whether every thread has ended. May be called again, and also if the server never started.
        """
        self._stopping.set()
        self._listener.close()
        self._messages.close()
        self._join(FINISH_SECONDS)
        self._given_up.set()
        self._join(CLOSE_SECONDS)
        left = [thread.name for thread in self._threads() if thread.is_alive()]
        if left:
            _LOGGER.error("The local server did not end completely (%d threads left).", len(left))
        return not left

    def _threads(self) -> list[threading.Thread]:
        with self._lock:
            return [self._accepting, *self._requests]

    def _join(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        for thread in self._threads():
            if thread.is_alive():
                thread.join(max(0.0, end - time.monotonic()))

    # -- connections -------------------------------------------------------------------------------

    def _accept(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except ConnectionError:
                continue  # that one client went away already
            except OSError as error:
                if not self._stopping.is_set():
                    self._lost(error)
                return
            if self._stopping.is_set():
                connection.close()
            elif not self._places.acquire(blocking=False):
                _refuse_at_once(connection)
            else:
                self._begin(connection)

    def _begin(self, connection: socket.socket) -> None:
        thread = threading.Thread(target=self._serve, args=(connection,), name="webui-request", daemon=True)
        with self._lock:
            self._requests.add(thread)
        try:
            thread.start()
        except RuntimeError:  # Windows gives no more threads
            self._end(thread, connection)

    def _end(self, thread: threading.Thread, connection: socket.socket) -> None:
        connection.close()
        with self._lock:
            self._requests.discard(thread)
        self._places.release()

    def _serve(self, connection: socket.socket) -> None:
        try:
            client = _Connection(connection, self._stopping, self._given_up)
            status, content = self._answer(client)
            client.send(_response(status, content), time.monotonic() + REQUEST_SECONDS)
            client.finish()
        except (_Gone, OSError):
            _LOGGER.debug("A connection ended early.")
        finally:
            self._end(threading.current_thread(), connection)

    # -- one request -------------------------------------------------------------------------------

    def _answer(self, client: _Connection) -> tuple[int, _Content]:
        name = "refused"
        try:
            deadline = time.monotonic() + REQUEST_SECONDS
            head, rest = _head(client, deadline)
            admitted = self._gate.admit(*_parsed(head))
            name = admitted.route.value
            body = _body(client, rest, admitted.length, deadline)
            status, content = 200, self._editor_part(admitted.file) if name.startswith("editor") else self._result(client, admitted.route, body)
        except Refused as refusal:
            if refusal.slow:
                self._stopping.wait(SLOW_SECONDS)
            status, content = refusal.status, _json({"error": str(refusal)})
        except (_Gone, OSError):
            raise
        except Exception as error:  # noqa: BLE001 - one broken request must not end the others
            _LOGGER.error("A request failed: %s.", describe(error))
            status, content = 500, _json({"error": "KYRON Web could not handle this. The log names the kind of error."})
        _LOGGER.log(logging.DEBUG if name in (Route.UPDATES.value, Route.SYSTEM.value, Route.MISSIONS.value, Route.PICTURE.value, Route.EDITOR_FILE.value) and status == 200 else logging.INFO,
                    "Request: %s %d.", name, status)
        return status, content

    def _result(self, client: _Connection, route: Route, body: bytes) -> _Content:
        if route in self._files:
            return self._files[route]
        if route is Route.GIVE:
            return _json(self._messages.give(*self._gate.file(body)))
        value = self._gate.value(route, body)
        if route is Route.CANCEL:
            return _json({"stopped": self._messages.cancel(value)})
        if route is Route.APPS:
            if value != "all":
                raise Refused(400, "The content is not as expected.")
            return _json(self._messages.apps())
        if route in (Route.APP_ON, Route.APP_OFF, Route.APPS_RESET):
            return self._change_apps(route, value)
        if route in (Route.NOTES, Route.NOTES_READ, Route.NOTES_CLEAR, Route.NOTES_CLEAR_CRITICAL, Route.QUIET):
            return self._notes(route, value)
        if route in (Route.SYSTEM, Route.MISSIONS):
            if value != "all":
                raise Refused(400, "The content is not as expected.")
            return _json(self._messages.system() if route is Route.SYSTEM else self._messages.missions())
        if route is Route.PICTURE:
            return _Content("image/jpeg" if value == 0 else "image/png", self._messages.picture(value))
        if route in (Route.STARS, Route.KNOWLEDGE, Route.OPEN_ITEM, Route.MAKE_FOLDERS, Route.DESCRIBE):
            return self._galaxy(route, value)
        if route is Route.EXPERIENCE:
            return self._experience(value)
        if route in (Route.CODE, Route.QUICK, Route.HOME):
            return self._do({Route.CODE: self._messages.code, Route.QUICK: self._messages.quick, Route.HOME: self._messages.home}[route], value)
        if route is Route.HEALTH:
            if value not in ("show", "check"):
                raise Refused(400, "The content is not as expected.")
            return _json(self._messages.health(value == "check"))
        if route in (Route.SPEAKS, Route.SPEAKS_ALERTS):
            if value not in ("on", "off"):
                raise Refused(400, "The content is not as expected.")
            return _json((self._messages.set_speaks if route is Route.SPEAKS else self._messages.set_alerts)(value == "on"))
        if route is Route.SPEAK:  # "12/0": the first sentence of the answer to message 12; "a3/0": of alert 3
            if not (piece := _PIECE.fullmatch(value)):
                raise Refused(400, "The content is not as expected.")
            return _Content("application/octet-stream", (self._messages.alert_sound if piece[1] else self._messages.sound)(int(piece[2]), int(piece[3])))
        if isinstance(value, int):
            return _json(asdict(self._updates(client, value)))
        if route is Route.SIGN_IN:
            return _json({"key": self._sign_in.exchange(value)})
        try:
            return _json({"request": self._messages.send(value)})
        except InvalidRequestError:
            raise Refused(400, "The message is empty or too long.") from None
        except ErenUnavailableError:
            raise Refused(503, "EREN takes no messages now.") from None

    def _editor_part(self, file: str) -> _Content:
        """Return the page of the editor, or one of its files if the name is exactly a known one."""
        found = self._editor.get(file or EDITOR)
        if found is None:
            raise Refused(404, "There is nothing here.")
        return found if file else _Content(found.kind, found.body, _editor_page_headers())

    def _do(self, do: Callable[[str], dict[str, object]], value: str) -> _Content:
        try:
            return _json(do(value))
        except ValueError:
            raise Refused(400, "The content is not as expected.") from None
        except ErenUnavailableError:  # a click while KYRON stops
            raise Refused(503, "EREN takes no messages now.") from None

    def _galaxy(self, route: Route, value: str) -> _Content:
        """Look behind the Knowledge Galaxy, or open or make something there. ``value`` is a fixed place or a number, never a path."""
        if route is Route.KNOWLEDGE:
            number = _KEY.fullmatch(value)
            return _json(self._messages.knowledge("", int(value)) if number else self._messages.knowledge(value, 0))
        if route is Route.STARS and value == "all":
            return _json(self._messages.stars())
        if route is Route.MAKE_FOLDERS and value == "yes":
            return _json(self._messages.make_folders())
        if route is Route.DESCRIBE and (item := _DESCRIPTION.fullmatch(value)):  # "12 fast cuts"; "12 " removes the words
            return _json(self._messages.describe(int(item[1]), item[2]))
        if route is Route.OPEN_ITEM and (item := _ITEM.fullmatch(value)):  # "12", or "12 yes" after the question
            return _json(self._messages.open_item(int(item[1]), item[2] is not None))
        raise Refused(400, "The content is not as expected.")

    def _experience(self, value: str) -> _Content:
        """Return the cards of what EREN has learned, after a change: ``eren.core.web_experience.changed_by_page`` knows which ones."""
        try:
            return _json(self._messages.experience() if value == "show" else self._messages.change_experience(value))
        except ValueError:
            raise Refused(400, "The content is not as expected.") from None

    def _notes(self, route: Route, value: str | int) -> _Content:
        """Return the notifications, after marking, clearing or changing Quiet Mode."""
        if route is Route.NOTES and value != "all" or route is Route.QUIET and value not in ("on", "off"):
            raise Refused(400, "The content is not as expected.")
        if route is Route.NOTES_READ:
            self._messages.read_notes(value)
        elif route in (Route.NOTES_CLEAR, Route.NOTES_CLEAR_CRITICAL):
            self._messages.clear_notes(value, critical=route is Route.NOTES_CLEAR_CRITICAL)
        elif route is Route.QUIET:
            self._messages.set_quiet(value == "on")
        return _json(self._messages.notes())

    def _change_apps(self, route: Route, value: str) -> _Content:
        """Change one permission, or start again with everything OFF; return the list as it is now."""
        try:
            if route is not Route.APPS_RESET:
                self._messages.set_app(value, route is Route.APP_ON)
            elif value == "off":
                self._messages.reset_apps()
            else:
                raise Refused(400, "The content is not as expected.")
        except KeyError:
            raise Refused(400, "This is not one of the approved applications.") from None
        except SettingsProblem as problem:  # its words are made for the user and hold no path
            raise Refused(503, str(problem)) from None
        return _json(self._messages.apps())

    def _updates(self, client: _Connection, after: int) -> Updates:
        """Wait for news in short pieces, so that a page that has gone frees its place soon."""
        if not self._waiting.acquire(blocking=False):
            raise Refused(503, "Too many pages are waiting.")
        try:
            end = time.monotonic() + WAIT_SECONDS
            while True:
                updates = self._messages.updates(after, timeout=PIECE_SECONDS)
                if updates.latest != after or updates.closing or time.monotonic() >= end:
                    return updates
                if client.has_gone():
                    raise _Gone
        finally:
            self._waiting.release()


# -- bytes -----------------------------------------------------------------------------------------


def _head(client: _Connection, deadline: float) -> tuple[bytes, bytes]:
    """Read up to the empty line; return the lines before it and what has already come after it."""
    data = b""
    while (end := data.find(b"\r\n\r\n")) < 0 and len(data) <= MAX_HEAD:
        data += client.receive(deadline)
    if end < 0 or end > MAX_HEAD:
        raise Refused(400, "The request is too long.")
    return data[:end], data[end + 4:]


def _body(client: _Connection, data: bytes, length: int, deadline: float) -> bytes:
    parts, there = [data], len(data)
    while there < length:
        parts.append(client.receive(deadline))
        there += len(parts[-1])
    return b"".join(parts)[:length]


def _parsed(head: bytes) -> tuple[str, str, list[tuple[str, str]]]:
    """Take the lines apart without repairing anything: what is not exactly right is refused."""
    first, *lines = head.split(b"\r\n")
    request = _FIRST_LINE.fullmatch(first)
    found = [_HEADER_LINE.fullmatch(line) for line in lines]
    if request is None or None in found:
        raise Refused(400, "The request is not understood.")
    headers = [(match[1].decode("ascii"), match[2].decode("latin-1")) for match in found if match]
    return request[1].decode("ascii"), request[2].decode("ascii"), headers


def _files() -> dict[Route, _Content]:
    """Read the four files of the page."""
    found = {}
    for route, (name, kind) in _FILES.items():
        try:
            found[route] = _Content(kind, (STATIC / name).read_bytes())
        except OSError as error:
            raise PageMissing(f"A part of KYRON Web's page is missing ({name}).") from error
    return found


def _editor_files() -> dict[str, _Content]:
    """Read the editor's page and files, each under the address that asks for it."""
    kinds, folder = {".js": "text/javascript", ".css": "text/css"}, STATIC / "editor"
    try:
        found = {EDITOR + path.relative_to(folder).as_posix(): _Content(kinds[path.suffix], path.read_bytes(), _EDITOR_FILE_HEADERS)
                 for path in folder.rglob("*") if path.suffix in kinds}
        return {EDITOR: _Content("text/html", (folder / "frame.html").read_bytes()), **found}
    except OSError as error:
        raise PageMissing("A part of KYRON Web's page is missing (the code editor).") from error


def _editor_page_headers() -> tuple[str, ...]:
    files = gate.ORIGIN + EDITOR
    return (*_ALWAYS, "X-Frame-Options: SAMEORIGIN", "Cross-Origin-Resource-Policy: same-origin",
            f"Content-Security-Policy: sandbox allow-scripts; default-src 'none'; script-src {files} blob:; worker-src blob:; "
            f"style-src {files} 'unsafe-inline'; font-src data:; img-src data:; connect-src 'none'; "
            "frame-ancestors 'self'; base-uri 'none'; form-action 'none'")


def _json(content: dict[str, object]) -> _Content:
    return _Content("application/json", json.dumps(content).encode("ascii"))


def _response(status: int, content: _Content) -> bytes:
    kind = content.kind if content.kind.startswith(("image/", "application/octet")) else f"{content.kind}; charset=utf-8"
    lines = (f"HTTP/1.1 {status} {_WORDS[status]}", f"Content-Type: {kind}", *content.headers,
             f"Content-Length: {len(content.body)}")
    return "\r\n".join(lines).encode("ascii") + b"\r\n\r\n" + content.body


def _refuse_at_once(connection: socket.socket) -> None:
    """All places are taken; this must not hold up the thread that accepts."""
    try:
        connection.setblocking(False)
        connection.sendall(_response(503, _json({"error": "KYRON Web is busy."})))
        connection.shutdown(socket.SHUT_WR)
    except OSError:
        pass
    finally:
        connection.close()
