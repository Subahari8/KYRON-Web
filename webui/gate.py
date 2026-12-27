"""Decide which requests to KYRON Web are allowed (M2 step 2). No network code: ``webui.server`` asks here.

``Gate.admit`` judges a request by its first lines, before anything of its content is read; ``Gate.value``
then checks the content. Whatever is not expressly allowed is refused:

- Host: only this address, so that a foreign web address that secretly points to this computer gets nothing.
- Origin: only KYRON's own page may send something; another website can neither read nor send.
- Key: needed for everything except the page files and the sign-in. It is sent in a header, never in a
  cookie, because browsers send cookies to every program on 127.0.0.1.

A refusal never contains anything that was sent. Programs running as the user are outside this protection.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import Enum

ADDRESS = "127.0.0.1"  # written here, not a setting
PORT = 4710
HOST = f"{ADDRESS}:{PORT}"
ORIGIN = f"http://{HOST}"
KEY_HEADER = "X-KYRON-Key"
CODE_SECONDS = 60.0
MAX_BODY = 16 * 1024  # bytes; EREN's longest message needs about half
MAX_CODE = 2_200_000  # bytes; a file of the largest size in JSON; only for ``Route.CODE``
MAX_NOTE = 400_000  # bytes; the longest note in JSON; only for ``Route.HOME``
MAX_FILE = 64 * 1024 * 1024  # bytes of one file that the user gives to a program; only for ``Route.GIVE``
MAX_NUMBER = 2**53  # the largest whole number that a page can count to safely

EDITOR = "/editor/"  # the code editor, a page of its own in a locked frame; its files follow behind this address
_EDITOR_FILE = re.compile(r"/editor/(?:[a-z-]+/){0,2}[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){1,3}", re.ASCII)
_LENGTH = re.compile("[0-9]+")
_FILE = re.compile(r"([1-9][0-9]{0,8}) ([^\n]{1,200})")
_NOT_TEXT = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")  # control characters, half characters


class Route(Enum):
    """Everything that can be asked for."""

    PAGE = "page"
    SCRIPT = "script"
    STYLE = "style"
    LOGO = "logo"
    SIGN_IN = "sign-in"
    MESSAGE = "message"
    UPDATES = "updates"
    CANCEL = "cancel"
    APPS = "apps"
    APP_ON = "app-on"
    APP_OFF = "app-off"
    APPS_RESET = "apps-reset"
    NOTES = "notes"
    NOTES_READ = "notes-read"
    NOTES_CLEAR = "notes-clear"
    NOTES_CLEAR_CRITICAL = "notes-clear-critical"
    QUIET = "quiet"
    MISSIONS = "missions"
    HEALTH = "health"
    STARS = "stars"
    KNOWLEDGE = "knowledge"
    PICTURE = "picture"
    OPEN_ITEM = "open-item"
    MAKE_FOLDERS = "make-folders"
    DESCRIBE = "describe"
    EXPERIENCE = "experience"
    SYSTEM = "system"
    SPEAKS = "speaks"
    SPEAK = "speak"
    SPEAKS_ALERTS = "speaks-alerts"
    CODE = "code"
    QUICK = "quick"
    HOME = "home"
    GIVE = "give"
    EDITOR = "editor"
    EDITOR_FILE = "editor-file"


_ROUTES = {  # compared exactly: no other spelling, no parameters, never a path on the disk
    "/": ("GET", Route.PAGE),
    "/app.js": ("GET", Route.SCRIPT),
    "/style.css": ("GET", Route.STYLE),
    "/logo.webp": ("GET", Route.LOGO),
    "/api/sign-in": ("POST", Route.SIGN_IN),
    "/api/message": ("POST", Route.MESSAGE),
    "/api/updates": ("POST", Route.UPDATES),
    "/api/cancel": ("POST", Route.CANCEL),
    "/api/apps": ("POST", Route.APPS),
    "/api/app-on": ("POST", Route.APP_ON),
    "/api/app-off": ("POST", Route.APP_OFF),
    "/api/apps-reset": ("POST", Route.APPS_RESET),
    "/api/notes": ("POST", Route.NOTES),
    "/api/notes-read": ("POST", Route.NOTES_READ),
    "/api/notes-clear": ("POST", Route.NOTES_CLEAR),
    "/api/notes-clear-critical": ("POST", Route.NOTES_CLEAR_CRITICAL),
    "/api/quiet": ("POST", Route.QUIET),
    "/api/missions": ("POST", Route.MISSIONS),
    "/api/health": ("POST", Route.HEALTH),
    "/api/stars": ("POST", Route.STARS),
    "/api/knowledge": ("POST", Route.KNOWLEDGE),
    "/api/picture": ("POST", Route.PICTURE),
    "/api/open-item": ("POST", Route.OPEN_ITEM),
    "/api/make-folders": ("POST", Route.MAKE_FOLDERS),
    "/api/describe": ("POST", Route.DESCRIBE),
    "/api/experience": ("POST", Route.EXPERIENCE),
    "/api/system": ("POST", Route.SYSTEM),
    "/api/speaks": ("POST", Route.SPEAKS),
    "/api/speak": ("POST", Route.SPEAK),
    "/api/speaks-alerts": ("POST", Route.SPEAKS_ALERTS),
    "/api/code": ("POST", Route.CODE),
    "/api/quick": ("POST", Route.QUICK),
    "/api/home": ("POST", Route.HOME),
    "/api/give": ("POST", Route.GIVE),
    EDITOR: ("GET", Route.EDITOR),
}
_MOST = {Route.CODE: MAX_CODE, Route.HOME: MAX_NOTE}
_FIELDS: dict[Route, tuple[str, type]] = {
    Route.SIGN_IN: ("code", str), Route.MESSAGE: ("text", str), Route.UPDATES: ("after", int),
    Route.CANCEL: ("request", int), Route.APPS: ("show", str), Route.APP_ON: ("app", str), Route.APP_OFF: ("app", str),
    Route.APPS_RESET: ("everything", str), Route.NOTES: ("show", str), Route.NOTES_READ: ("up_to", int),
    Route.NOTES_CLEAR: ("up_to", int), Route.NOTES_CLEAR_CRITICAL: ("up_to", int), Route.QUIET: ("mode", str),
    Route.MISSIONS: ("show", str), Route.HEALTH: ("do", str), Route.STARS: ("show", str),
    Route.KNOWLEDGE: ("open", str), Route.PICTURE: ("key", int), Route.OPEN_ITEM: ("item", str), Route.MAKE_FOLDERS: ("agreed", str), Route.DESCRIBE: ("item", str),
    Route.EXPERIENCE: ("do", str), Route.CODE: ("do", str), Route.QUICK: ("do", str), Route.HOME: ("do", str),
    Route.SYSTEM: ("show", str), Route.SPEAKS: ("mode", str), Route.SPEAK: ("piece", str),
    Route.SPEAKS_ALERTS: ("mode", str)}


class Refused(Exception):
    """The request is refused; the message is fixed text and safe to show and to log.

    ``slow``: the answer should be held back for a moment, because a code or key was wrong.
    """

    def __init__(self, status: int, message: str, *, slow: bool = False) -> None:
        super().__init__(message)
        self.status, self.slow = status, slow


@dataclass(frozen=True)
class Admitted:
    """An allowed request: what it asks for and how many bytes of content follow."""

    route: Route
    length: int
    file: str = ""  # only for ``Route.EDITOR_FILE``: a name to compare with the known ones, never a path on the disk


class SignIn:
    """The one-time code and the key of this run. Both exist only in memory."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._code: str | None = None
        self._ends = 0.0
        self._key = secrets.token_urlsafe(32)

    def new_code(self) -> str:
        """Return a code that works once within ``CODE_SECONDS``; an earlier one stops working."""
        with self._lock:
            self._code, self._ends = secrets.token_urlsafe(32), self._clock() + CODE_SECONDS
            return self._code

    def exchange(self, code: str) -> str:
        """Return the key for the right ``code``, which is then used up. A wrong one changes nothing.

        Raises:
            Refused: If the code is wrong, used or too old.
        """
        with self._lock:
            if self._code is None or self._clock() >= self._ends or not _same(code, self._code):
                raise Refused(401, "The code is wrong, used or too old.", slow=True)
            self._code = None
            return self._key

    def knows(self, key: str) -> bool:
        """Whether ``key`` is the key of this run."""
        return _same(key, self._key)


@dataclass(frozen=True)
class Gate:
    """The rules for every request."""

    _sign_in: SignIn = field(repr=False)

    def admit(self, method: str, target: str, headers: Iterable[tuple[str, str]]) -> Admitted:
        """Judge a request without its content. ``target`` and ``headers`` are taken exactly as they arrived.

        Raises:
            Refused: If it is not allowed.
        """
        found = _relevant(headers)
        if found.get("host") != HOST:
            raise Refused(403, "This address does not belong to KYRON Web.")
        origin = found.get("origin")
        is_file = _EDITOR_FILE.fullmatch(target) is not None
        # the locked frame has no origin and asks as "null"; it gets the editor's public files and nothing else
        if origin is not None and origin != ORIGIN and not (is_file and origin == "null"):
            raise Refused(403, "Only KYRON Web's own page may ask.")
        if target not in _ROUTES and not is_file:
            raise Refused(404, "There is nothing here.")
        expected, route = ("GET", Route.EDITOR_FILE) if is_file else _ROUTES[target]
        if method != expected:
            raise Refused(405, "This cannot be done here.")
        if "transfer-encoding" in found:
            raise Refused(400, "The content must have a plain length.")
        if route not in _FIELDS and route is not Route.GIVE:
            if found.get("content-length", "0") != "0":
                raise Refused(400, "No content is expected here.")
            return Admitted(route, 0, target if is_file else "")
        if origin is None:
            raise Refused(403, "Only KYRON Web's own page may ask.")
        if route is not Route.SIGN_IN and not self._sign_in.knows(found.get(KEY_HEADER.lower(), "")):
            raise Refused(401, "The page is not signed in.", slow=True)
        if route is Route.GIVE:
            if found.get("content-type") != "application/octet-stream":
                raise Refused(415, "The content must be a file.")
            return Admitted(route, _length(found.get("content-length"), MAX_FILE + MAX_BODY))
        if found.get("content-type") != "application/json":
            raise Refused(415, "The content must be JSON.")
        return Admitted(route, _length(found.get("content-length"), _MOST.get(route, MAX_BODY)))

    def file(self, body: bytes) -> tuple[int, str, bytes]:
        """Return the number of the program, the name and the content of a given file: a line ``12 photo.jpg`` and then the file as it is.

        Raises:
            Refused: If the content is not exactly that.
        """
        head, line, content = body[:MAX_BODY].partition(b"\n")
        try:
            named = _FILE.fullmatch(head.decode("utf-8")) if line else None
        except UnicodeDecodeError:
            named = None
        if named is None or _NOT_TEXT.search(named[2]):
            raise Refused(400, "The content is not as expected.")
        if len(body) - len(head) - 1 > MAX_FILE:
            raise _too_long()
        return int(named[1]), named[2], body[len(head) + 1:]

    def value(self, route: Route, body: bytes) -> str | int:
        """Return the one value that the content for ``route`` must hold, and nothing else.

        Raises:
            Refused: If the content is not exactly as expected.
            ValueError: If ``route`` takes no content.
        """
        if route not in _FIELDS:
            raise ValueError(f"{route} takes no content.")
        if len(body) > _MOST.get(route, MAX_BODY):
            raise _too_long()
        name, kind = _FIELDS[route]
        try:
            content = json.loads(body.decode("utf-8"), object_pairs_hook=_once)
        except (ValueError, RecursionError):
            content = None  # the error itself quotes the content, so it is not passed on
        value = content.get(name) if isinstance(content, dict) and len(content) == 1 else None
        if type(value) is not kind:  # True would pass as a whole number
            raise Refused(400, "The content is not as expected.")
        if isinstance(value, int) and not 0 <= value <= MAX_NUMBER:
            raise Refused(400, "The number is not possible.")
        if isinstance(value, str) and _NOT_TEXT.search(value):
            raise Refused(400, "The text contains characters that cannot be used.")
        return value


def _too_long() -> Refused:
    return Refused(413, "The content is too long.")


def _relevant(headers: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Return the headers that decide something; a repeated one could be read in two ways, so it is refused."""
    names = {"host", "origin", "content-type", "content-length", "transfer-encoding", KEY_HEADER.lower()}
    found: dict[str, str] = {}
    for name, value in headers:
        name = name.lower()
        if name in found:
            raise Refused(400, "A header was sent twice.")
        if name in names:
            found[name] = value
    return found


def _length(text: str | None, most: int = MAX_BODY) -> int:
    if text is None:
        raise Refused(411, "The length of the content is missing.")
    if not _LENGTH.fullmatch(text):
        raise Refused(400, "The length of the content is not a number.")
    if len(text) > 9 or int(text) > most:
        raise _too_long()
    return int(text)


def _once(pairs: list[tuple[str, object]]) -> dict[str, object]:
    if len({name for name, _ in pairs}) != len(pairs):
        raise ValueError("a name was used twice")
    return dict(pairs)


def _same(given: str, right: str) -> bool:
    """Compare in constant time, so that the time taken does not tell how much was right."""
    return hmac.compare_digest(given.encode("utf-8", "surrogatepass"), right.encode("utf-8"))
