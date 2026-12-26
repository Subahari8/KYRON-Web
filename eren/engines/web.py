"""Web commands: open a listed site, or search Google or YouTube, in the default browser (M12 / EX-004).

V1 scope (A-4 R6 §3 row 8; Owner decisions Q-A4-5, M12-D1 to M12-D7): sites
from the user's list and two searches with the text URL-encoded. A web command
is a **direct request** (ADR-011 D10), not a mission and not an ADR-005
executor; the EREN facade calls ``WebCommands.answer`` on its request worker
after the Brain, and only when the request is not an application command
(Architecture Authority AA-W1, AA-W2).

The list is the per-user file ``%LOCALAPPDATA%\\KYRON\\web.json``, for example
``{"sites": {"YouTube": "https://www.youtube.com"}}``. It is read for every
open request and created once with ``DEFAULT_SITES``; an existing file is never
changed.

**Security (AA-W3, AA-W4).** On Windows the standard library's
``webbrowser.open`` hands its text to the system call that also opens files
and starts programs. Every address is therefore checked by ``address_allowed``
immediately before it is handed over: only ``https`` with a normal public-style
domain name passes. This is not complete protection: KYRON does no DNS lookup,
cannot see redirects, and trusts the Owner's list. KYRON makes no network
request and never reads a page.

A COMPLETED answer means the address was handed to the browser, never that a
page loaded (AA-W5). Logs never contain the search text, site, address or path
(D16). Combines ErenAI ``Engines/web_engine_next.py`` and
``Engines/web_engine.py`` (snapshot S-ERN-1).
"""

from __future__ import annotations

import json
import logging
import os
import re
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

_LOGGER = logging.getLogger(__name__)

CONFIG_NAME = "web.json"
DEFAULT_SITES = {
    "Google": "https://www.google.com",
    "YouTube": "https://www.youtube.com",
    "ChatGPT": "https://chatgpt.com",
    "Gmail": "https://mail.google.com",
    "Instagram": "https://www.instagram.com",
    "Facebook": "https://www.facebook.com",
}
SEARCH_ADDRESSES = {  # fixed here, never configurable (FR-WB-07)
    "Google": "https://www.google.com/search?q=",
    "YouTube": "https://www.youtube.com/results?search_query=",
}
HELP_PAGES = {  # official pages, fixed here (Web L2); by the name that EREN shows for a program
    "Python": "https://docs.python.org/3/",
    "Blender": "https://docs.blender.org/manual/en/latest/",
    "OBS Studio": "https://obsproject.com/kb",
    "OpenShot": "https://www.openshot.org/user-guide/",
    "Brave": "https://support.brave.app/hc/en-us",
    "VLC media player": "https://www.videolan.org/support/",
    "Windows": "https://support.microsoft.com/windows",
}
MAX_SITES = 100
MAX_NAME_LENGTH = 40
MAX_SEARCH_LENGTH = 200
MAX_ADDRESS_LENGTH = 2000
MAX_HOST_LENGTH = 253

_PLEASE = r"(?:please )?"
_ENGINE = r"(?P<engine>google|youtube)"
_OPEN = re.compile(rf"{_PLEASE}(?:open|launch|start) (?P<name>.+)", re.IGNORECASE)
_SEARCH = re.compile(rf"{_PLEASE}search {_ENGINE} for (?P<text>.+)", re.IGNORECASE)
_SEARCH_ON = re.compile(rf"{_PLEASE}search for (?P<text>.+) on {_ENGINE}", re.IGNORECASE)
_SEARCH_EMPTY = re.compile(rf"{_PLEASE}search {_ENGINE}(?: for)?", re.IGNORECASE)

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOST = re.compile(rf"(?:{_LABEL}\.)+[a-z](?:[a-z0-9-]{{0,61}}[a-z0-9])")  # the last label is never numeric
_LOCAL_ENDINGS = frozenset({"local", "localhost", "localdomain", "internal", "intranet", "private", "corp", "home",
                            "lan", "test"})

OPENED = "Asked your browser to open {site}."
SEARCHED = "Asked your browser to search {engine}."
HELP = "Tell me what to search for, for example: search youtube for blender tutorials."
TOO_LONG = f"That search is too long (up to {MAX_SEARCH_LENGTH} characters), so nothing was opened."
TYPED_ADDRESS = "I only open sites from your list, so nothing was opened. You can add a site to {path}."
ADDRESS_REFUSED = ("The address for {site} in your list is not allowed (only https websites), so nothing was opened. "
                   "Please check {path}.")
SETTINGS_UNUSABLE = "Your site list could not be read, so nothing was opened. Please check {path}."
BROWSER_FAILED = "Windows could not open your browser."


class WebAction(str, Enum):
    """Which supported form a request has."""

    OPEN = "open"
    SEARCH = "search"
    SEARCH_HELP = "search_help"  # a search form without any text
    TYPED_ADDRESS = "typed_address"  # an open form with an address instead of a name


class WebStatus(str, Enum):
    """The result status the facade reports (AA-W5)."""

    COMPLETED = "completed"  # handed to the browser; not evidence that a page loaded
    UNSUPPORTED = "unsupported"  # invalid, unsupported or refused; nothing was opened
    ERROR = "error"  # the browser-opening operation failed


@dataclass(frozen=True)
class WebRequest:
    """A parsed web command."""

    action: WebAction
    text: str = ""  # the site name or the search text
    engine: str = ""  # "Google" or "YouTube", for a search


@dataclass(frozen=True)
class WebAnswer:
    """The answer to one web command: a status, a code and the user's text."""

    status: WebStatus
    reason: str
    message: str
    kind: str  # "open" or "search", for the log


class _ListUnusable(Exception):
    """The site list cannot be read or is not valid."""


def default_config_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\web.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / CONFIG_NAME


def search_address(words: str) -> str:
    """Return the address of a Google search for ``words``."""
    return SEARCH_ADDRESSES["Google"] + quote_plus(words[:MAX_SEARCH_LENGTH], errors="replace")


def parse(text: str) -> WebRequest | None:
    """Return the web command that the **whole** ``text`` states, or ``None`` (FR-WB-01). Performs no I/O.

    An ``OPEN`` result is only a web command if its name is in the site list.
    """
    request = " ".join(text.split())
    trimmed = request.rstrip(".?! ")
    if _SEARCH_EMPTY.fullmatch(trimmed):
        return WebRequest(WebAction.SEARCH_HELP)
    match = _SEARCH.fullmatch(request) or _SEARCH_ON.fullmatch(request)
    if match:
        engine = next(name for name in SEARCH_ADDRESSES if name.lower() == match["engine"].lower())
        return WebRequest(WebAction.SEARCH, match["text"], engine)
    match = _OPEN.fullmatch(trimmed)
    if match is None:
        return None
    name = match["name"]
    if "://" in name or name.lower().startswith("www."):
        return WebRequest(WebAction.TYPED_ADDRESS)
    return WebRequest(WebAction.OPEN, name)


def address_allowed(address: object) -> bool:
    """Return whether ``address`` may be handed to the browser (FR-WB-06, rules a to e)."""
    if not isinstance(address, str) or not 1 <= len(address) <= MAX_ADDRESS_LENGTH:
        return False
    if "\\" in address or any(not "!" <= character <= "~" for character in address):
        return False
    try:
        parts = urlsplit(address)
    except ValueError:
        return False
    host = parts.netloc.lower()  # must be exactly a hostname: no user name, password, "@", ":" or port
    if parts.scheme != "https" or len(host) > MAX_HOST_LENGTH or not _HOST.fullmatch(host):
        return False
    return host.rsplit(".", 1)[-1] not in _LOCAL_ENDINGS and not host.endswith(".home.arpa")


def create_config(path: Path) -> None:
    """Create the site list once with ``DEFAULT_SITES`` (FR-WB-05).

    The rename never replaces an existing file on Windows, so an existing list is never overwritten.

    Raises:
        OSError: If the file cannot be created (including when it already exists).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes((json.dumps({"sites": DEFAULT_SITES}, indent=2) + "\n").encode("utf-8"))
        os.rename(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _normalize(name: str) -> str:
    return " ".join(name.split()).casefold()


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    names = [name for name, _ in pairs]
    if len(set(names)) != len(names):
        raise ValueError("duplicate name")
    return dict(pairs)


def _load_sites(path: Path) -> dict[str, tuple[str, object]]:
    """Return ``{normalized name: (name, address)}``; addresses are checked only when opened (FR-WB-04).

    Raises:
        FileNotFoundError: If there is no list yet.
        _ListUnusable: If the list cannot be read or is not valid.
    """
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"), object_pairs_hook=_unique)
    except FileNotFoundError:
        raise
    except (OSError, ValueError, RecursionError) as error:
        raise _ListUnusable from error
    sites = data.get("sites") if isinstance(data, dict) else None
    if not isinstance(sites, dict) or len(sites) > MAX_SITES:
        raise _ListUnusable
    found = {_normalize(name): (" ".join(name.split()), address) for name, address in sites.items()}
    if len(found) != len(sites) or any(not 1 <= len(name) <= MAX_NAME_LENGTH for name, _ in found.values()):
        raise _ListUnusable
    return found


def _open_in_browser(address: str) -> bool:
    return webbrowser.open(address)


class WebCommands:
    """Answer web commands. Used on EREN's request worker only."""

    def __init__(self, config_path: Path | None = None, *, opener: Callable[[str], bool] = _open_in_browser) -> None:
        """Use ``config_path`` (default: the per-user ``web.json``) and ``opener``; performs no I/O."""
        self._config_path = config_path
        self._opener = opener

    @property
    def config_path(self) -> Path:
        """The site list read for each open request."""
        return self._config_path if self._config_path is not None else default_config_path()

    def answer(self, text: str) -> WebAnswer | None:
        """Carry out the web command in ``text``, or return ``None`` if it is not one."""
        request = parse(text)
        if request is None:
            return None
        if request.action is WebAction.SEARCH_HELP:
            return WebAnswer(WebStatus.UNSUPPORTED, "help", HELP, "search")
        if request.action is WebAction.SEARCH:
            return self._search(request)
        if request.action is WebAction.TYPED_ADDRESS:
            self._create_list_if_missing()  # so that the file named in the answer exists
            return WebAnswer(WebStatus.UNSUPPORTED, "typed_address", TYPED_ADDRESS.format(path=self.config_path), "open")
        return self._open(request.text)

    def _search(self, request: WebRequest) -> WebAnswer:
        if len(request.text) > MAX_SEARCH_LENGTH:
            return WebAnswer(WebStatus.UNSUPPORTED, "too_long", TOO_LONG, "search")
        address = SEARCH_ADDRESSES[request.engine] + quote_plus(request.text, errors="replace")
        return self._hand_over(address, request.engine, WebAnswer(
            WebStatus.COMPLETED, "searched", SEARCHED.format(engine=request.engine), "search"))

    def _open(self, name: str) -> WebAnswer | None:
        wanted = _normalize(name)
        is_default = wanted in {_normalize(site) for site in DEFAULT_SITES}
        try:
            try:
                sites = _load_sites(self.config_path)
            except FileNotFoundError:
                if not is_default:
                    return None  # no list yet, and not one of the six sites: not a web command
                create_config(self.config_path)
                _LOGGER.info("Site list created on first use.")
                sites = _load_sites(self.config_path)
        except (OSError, _ListUnusable) as error:
            _LOGGER.warning("Site list not usable: %s.", type(error).__name__)
            if not is_default:
                return None
            return WebAnswer(WebStatus.UNSUPPORTED, "settings_unusable",
                             SETTINGS_UNUSABLE.format(path=self.config_path), "open")
        if wanted not in sites:
            return None
        site, address = sites[wanted]
        return self._hand_over(address, site, WebAnswer(
            WebStatus.COMPLETED, "opened", OPENED.format(site=site), "open"))

    def _hand_over(self, address: object, site: str, done: WebAnswer) -> WebAnswer:
        """Check ``address`` and, only if it is allowed, hand it to the browser at once."""
        if not address_allowed(address):
            return WebAnswer(WebStatus.UNSUPPORTED, "address_refused",
                             ADDRESS_REFUSED.format(site=site, path=self.config_path), done.kind)
        try:
            handed_over = self._opener(address)
        except (OSError, webbrowser.Error) as error:
            _LOGGER.warning("The browser could not be opened: %s.", type(error).__name__)
            handed_over = False
        return done if handed_over else WebAnswer(WebStatus.ERROR, "browser_failed", BROWSER_FAILED, done.kind)

    def _create_list_if_missing(self) -> None:
        try:
            if not self.config_path.exists():
                create_config(self.config_path)
                _LOGGER.info("Site list created on first use.")
        except OSError as error:
            _LOGGER.warning("Site list could not be created: %s.", type(error).__name__)
