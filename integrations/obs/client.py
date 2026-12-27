"""OBS client: the integration side of M8 (OBS-001; ADR-011 D11; Owner decisions M8-D2, M8-D3, M8-D5).

Talks to an **already running** OBS Studio (M8-D5) through obs-websocket 5
with the one approved library, ``obsws-python`` (M8-D2; ADR-011 open item B-5).
One connection is opened per action and always closed. The password comes from
Windows Credential Manager (M8-D3); host and port from the optional per-user
file ``%LOCALAPPDATA%\\KYRON\\obs.json`` (defaults ``localhost:4455``).

**Secret safety.** ``obsws-python`` logs its connection parameters, including
the password, at INFO level, and request details at DEBUG and ERROR level.
KYRON's LogManager writes the root logger at INFO, so this client **refuses to
connect** unless the library's loggers are silent up to and including ERROR
(:func:`library_logging_is_safe`). It only reads that state and never changes
logging configuration (ADR-011 D16). No message or exception raised here
contains the password, and the library client object is never formatted.

Responses are read in obs-websocket's own field names (``raw=True``):
``outputActive``, ``outputPath``, ``scenes[].sceneName``,
``currentProgramSceneName`` / ``sceneName``. OBS's recording folder is never
read or changed: OBS records to its own configured path (Owner decision M8-D12).

Reworked from ErenAI ``Engines/OBSBridge/Connection/*`` (snapshot S-ERN-1):
a hard-coded password, a new connection per call that was never closed, and
errors swallowed into ``False``/``None`` became one closed connection per
action with typed errors. Imports only the standard library, the credential
reader and ``obsws_python`` (validator V-4).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from integrations.obs.credentials import SETUP_COMMAND, read_password  # noqa: F401 - SETUP_COMMAND is re-exported

_LOGGER = logging.getLogger(__name__)

DEFAULT_HOST = "localhost"
DEFAULT_PORT = 4455
DEFAULT_RECORDING_ROOT = r"E:\Recorded_Projects"
TIMEOUT_SECONDS = 3.0
LIBRARY_LOGGERS = ("obsws_python", "obsws_python.baseclient.ObsClient", "obsws_python.reqs.ReqClient")


class ObsError(Exception):
    """Base class; messages never contain the password."""


class ObsLoggingUnsafe(ObsError):
    """The library's own logging would expose the password, so no connection is made."""


class ObsCredentialMissing(ObsError):
    """No password is stored in Windows Credential Manager."""


class ObsUnavailable(ObsError):
    """OBS is not running, not reachable, or the library is missing."""


class ObsAuthFailed(ObsError):
    """OBS rejected the stored password."""


class ObsConnectionLost(ObsError):
    """The connection failed after it was established."""


class ObsRequestFailed(ObsError):
    """OBS answered a request with an error status."""

    def __init__(self, request: str, code: int | None) -> None:
        super().__init__(f"OBS request {request} failed (code {code}).")
        self.request, self.code = request, code


@dataclass(frozen=True)
class ObsSettings:
    """Non-secret settings (M8-D6): where OBS listens and where sessions go."""

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    recording_root: Path = Path(DEFAULT_RECORDING_ROOT)


def default_settings_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\obs.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "obs.json"


def load_settings(path: Path) -> ObsSettings:
    """Read the optional settings file; missing, unreadable or invalid values fall back to the defaults."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ObsSettings()
    if not isinstance(data, dict):
        return ObsSettings()
    host = data.get("host")
    host = host if isinstance(host, str) and host.strip() else DEFAULT_HOST
    port = data.get("port")
    port = port if isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536 else DEFAULT_PORT
    root = data.get("recording_root")
    root = Path(root.strip()) if isinstance(root, str) and root.strip() else Path(DEFAULT_RECORDING_ROOT)
    return ObsSettings(host.strip(), port, root)


def library_logging_is_safe() -> bool:
    """Whether ``obsws-python`` is silent up to and including ERROR (it logs the password at INFO)."""
    return not any(logging.getLogger(name).isEnabledFor(logging.ERROR) for name in LIBRARY_LOGGERS)


class Requester(Protocol):
    """The part of ``obsws_python.ReqClient`` the client uses."""

    def send(self, param: str, data: dict | None = None, raw: bool = False) -> Any: ...

    def disconnect(self) -> None: ...


Connect = Callable[[str, int, str, float], Requester]


def connect_req_client(host: str, port: int, password: str, timeout: float) -> Requester:
    """Open and authenticate an ``obsws_python.ReqClient`` (imported here, so KYRON starts without it)."""
    from obsws_python import ReqClient

    return ReqClient(host=host, port=port, password=password, timeout=timeout)


def _library_errors() -> tuple[type[BaseException], type[BaseException], type[BaseException]]:
    try:
        from obsws_python.error import OBSSDKError, OBSSDKRequestError, OBSSDKTimeoutError
    except ImportError:  # the library is missing: nothing can be connected anyway
        class _Never(Exception):
            pass
        return _Never, _Never, _Never
    return OBSSDKError, OBSSDKRequestError, OBSSDKTimeoutError


class ObsConnection:
    """One authenticated connection; every request maps library errors to :class:`ObsError` types."""

    def __init__(self, requester: Requester) -> None:
        self._requester = requester
        self._errors = _library_errors()

    def _send(self, request: str, data: dict | None = None) -> dict:
        sdk_error, request_error, timeout_error = self._errors
        try:
            response = self._requester.send(request, data, raw=True)
        except request_error as error:
            raise ObsRequestFailed(request, getattr(error, "code", None)) from None
        except (timeout_error, OSError, sdk_error):
            raise ObsConnectionLost(f"The OBS connection was lost during {request}.") from None
        except Exception as error:  # noqa: BLE001 - websocket-client raises its own types
            if type(error).__module__.startswith("websocket"):
                raise ObsConnectionLost(f"The OBS connection was lost during {request}.") from None
            raise
        return response if isinstance(response, dict) else {}

    def ask(self, request: str) -> dict:
        """Send one request without values and return the answer; for ``integrations.obs.line``, which has the fixed list."""
        return self._send(request)

    def profile_value(self, category: str, name: str) -> object:
        """Return one setting of the present profile; it is only read."""
        return self._send("GetProfileParameter", {"parameterCategory": category, "parameterName": name}).get("parameterValue")

    def screenshot(self, scene: str, width: int, height: int) -> str:
        """Return a small picture of a scene as OBS gives it: a data address."""
        value = self._send("GetSourceScreenshot", {"sourceName": scene, "imageFormat": "jpg", "imageWidth": width, "imageHeight": height, "imageCompressionQuality": 60}).get("imageData")
        return value if isinstance(value, str) else ""

    def recording_active(self) -> bool:
        return bool(self._send("GetRecordStatus").get("outputActive"))

    def record_status(self) -> tuple[bool, int | None]:
        """Return (recording, OBS's recorded duration in ms) from ``GetRecordStatus`` (M8-D19).

        ``outputDuration`` (int, ms) was verified live on OBS 33.0.3; anything else is ``None``.
        """
        data = self._send("GetRecordStatus")
        duration = data.get("outputDuration")
        valid = isinstance(duration, int) and not isinstance(duration, bool) and duration >= 0
        return bool(data.get("outputActive")), duration if valid else None

    def start_record(self) -> None:
        self._send("StartRecord")

    def stop_record(self) -> str | None:
        value = self._send("StopRecord").get("outputPath")
        return value if isinstance(value, str) and value else None

    def scene_names(self) -> list[str]:
        scenes = self._send("GetSceneList").get("scenes")
        return [s["sceneName"] for s in scenes or [] if isinstance(s, dict) and isinstance(s.get("sceneName"), str)]

    def current_scene(self) -> str | None:
        data = self._send("GetCurrentProgramScene")
        value = data.get("sceneName") or data.get("currentProgramSceneName")
        return value if isinstance(value, str) else None

    def set_scene(self, name: str) -> None:
        self._send("SetCurrentProgramScene", {"sceneName": name})


class ObsClient:
    """Open one short-lived OBS connection per action."""

    def __init__(
        self,
        settings_path: Path | None = None,
        *,
        connect: Connect = connect_req_client,
        password: Callable[[], str | None] = read_password,
        logging_safe: Callable[[], bool] = library_logging_is_safe,
        timeout: float = TIMEOUT_SECONDS,
        settings: ObsSettings | None = None,
    ) -> None:
        """Use ``settings_path`` (default: the per-user ``obs.json``), or fixed ``settings`` without any file; construction performs no I/O."""
        self._settings_path, self._fixed = settings_path, settings
        self._connect, self._password, self._logging_safe, self._timeout = connect, password, logging_safe, timeout

    def settings(self) -> ObsSettings:
        """The current non-secret settings (read at every call)."""
        if self._fixed is not None:
            return self._fixed
        return load_settings(self._settings_path if self._settings_path is not None else default_settings_path())

    @contextmanager
    def connection(self) -> Iterator[ObsConnection]:
        """Connect, authenticate, yield the connection, and always disconnect."""
        if not self._logging_safe():
            _LOGGER.warning("OBS connection refused: the OBS library's logging would expose the password.")
            raise ObsLoggingUnsafe("The OBS library's logging is not silenced, so KYRON did not connect.")
        password = self._password()
        if not password:
            raise ObsCredentialMissing("No OBS password is stored in Windows Credential Manager.")
        settings = self.settings()
        sdk_error, _request_error, timeout_error = _library_errors()
        try:
            requester = self._connect(settings.host, settings.port, password, self._timeout)
        except ImportError:
            raise ObsUnavailable("The OBS library is not installed.") from None
        except timeout_error:
            raise ObsUnavailable("OBS did not answer in time.") from None
        except sdk_error:
            raise ObsAuthFailed("OBS rejected the stored password.") from None
        except (OSError, ValueError):
            raise ObsUnavailable("OBS is not running or not reachable.") from None
        except Exception as error:  # noqa: BLE001 - websocket-client raises its own types
            if type(error).__module__.startswith("websocket"):
                raise ObsUnavailable("OBS is not running or not reachable.") from None
            raise
        try:
            yield ObsConnection(requester)
        finally:
            try:
                requester.disconnect()
            except Exception:  # noqa: BLE001 - closing must never mask the action's result
                _LOGGER.debug("Closing the OBS connection failed.")
