"""One lasting connection to OBS on this computer, for KYRON Web (CR-10 to CR-14).

It uses the client of the original KYRON, with its rules for the password: read from Windows' own safe at the moment of connecting, never kept, shown or
logged. Only the requests written here can be sent. None of them streams, reads the stream key, changes a setting or touches a file of the user.
"""

from __future__ import annotations

import base64
import json
import os
import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from integrations.obs.client import (ObsAuthFailed, ObsClient, ObsConnection, ObsConnectionLost, ObsCredentialMissing, ObsError, ObsLoggingUnsafe, ObsRequestFailed,
                                     ObsSettings, ObsUnavailable)
from integrations.obs.credentials import SETUP_COMMAND

__all__ = ["SETUP_COMMAND", "ObsAuthFailed", "ObsConnectionLost", "ObsCredentialMissing", "ObsError", "ObsLine", "ObsLoggingUnsafe", "ObsRequestFailed", "ObsUnavailable", "Status"]
TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"  # tests never reach the real OBS
HERE = "127.0.0.1"  # never another computer
_T = TypeVar("_T")


@dataclass(frozen=True)
class Status:
    """What OBS says about itself now; ``None``: it does not tell."""

    active: bool = False
    paused: bool = False
    milliseconds: int = 0  # of the recording, without the pauses
    size: int = 0  # bytes
    free: int | None = None  # bytes on the drive with the recordings
    lost: int | None = None  # pictures that are missing in the recording
    pictures: int | None = None  # all pictures of the recording
    rate: float | None = None  # pictures a second
    processor: float | None = None  # what OBS itself uses, in percent
    memory: int | None = None  # and in bytes
    width: int = 0
    height: int = 0
    scene: str = ""


@dataclass(frozen=True)
class Keys:
    """The keys that the user has set in OBS itself, as words such as "Ctrl + F10"; empty: none."""

    start: str = ""
    stop: str = ""
    stream: str = ""  # starts a live stream
    used: frozenset[str] = frozenset()  # every key of them


class ObsLine:
    """Safe to use from several threads: one request at a time. Every method may raise ``ObsError``."""

    def __init__(self, client: ObsClient | None = None) -> None:
        """Nothing is connected yet."""
        self._client = client if client is not None else ObsClient(settings=ObsSettings(HERE, recording_root=Path()))  # without the folder of the original KYRON
        self._locked = client is None and bool(os.environ.get(TEST_LOCK))
        self._guard = threading.RLock()
        self._open: AbstractContextManager[ObsConnection] | None = None
        self._line: ObsConnection | None = None

    @property
    def connected(self) -> bool:
        """Whether there is a connection, as far as is known."""
        return self._line is not None

    def close(self) -> None:
        """End the connection. OBS goes on with what it does."""
        with self._guard:
            opened, self._open, self._line = self._open, None, None
            if opened is not None:
                opened.__exit__(None, None, None)

    def status(self) -> Status:
        """Return everything that the page shows."""
        return self._ask(_status)

    def folder(self) -> str:
        """Return where OBS puts its recordings, or an empty text."""
        return self._ask(lambda line: _text(line.ask("GetRecordDirectory").get("recordDirectory")))

    def keys(self) -> Keys:
        """Return the user's own keys of the present profile of OBS."""
        def read(line: ObsConnection) -> Keys:
            found = {name: _key(line.profile_value("Hotkeys", f"OBSBasic.{name}")) for name in _HOTKEYS}
            return Keys(found["StartRecording"], found["StopRecording"], found["StartStreaming"], frozenset(filter(None, found.values())))
        return self._ask(read)

    def preview(self, scene: str, width: int, height: int) -> bytes:
        """Return a small picture (JPEG) of what the scene shows now; it is kept nowhere."""
        def read(line: ObsConnection) -> bytes:
            kind, _, data = line.screenshot(scene, width, height).partition(";base64,")
            return base64.b64decode(data, validate=True) if kind == "data:image/jpg" else b""
        return self._ask(read)

    def start(self) -> None:
        """Ask OBS to record; whether it does is seen with ``status``."""
        self._ask(lambda line: line.start_record())

    def pause(self, on: bool) -> None:
        """Pause the recording or go on with it."""
        self._ask(lambda line: line.ask("PauseRecord" if on else "ResumeRecord"))

    def stop(self) -> str:
        """End the recording; return the file that OBS names, or an empty text."""
        return self._ask(lambda line: line.stop_record() or "")

    def _ask(self, what: Callable[[ObsConnection], _T]) -> _T:
        with self._guard:
            if self._locked:
                raise ObsUnavailable("locked for tests")
            if self._line is None:
                opened = self._client.connection()
                self._line = opened.__enter__()
                self._open = opened
            try:
                return what(self._line)
            except ObsRequestFailed:
                raise  # the connection is good
            except ObsError:
                self.close()
                raise
            except ValueError:  # OBS was closed in the middle of an answer
                self.close()
                raise ObsConnectionLost("The answer of OBS was cut off.") from None


def _status(line: ObsConnection) -> Status:
    record, stats, video = line.ask("GetRecordStatus"), line.ask("GetStats"), line.ask("GetVideoSettings")
    free, used = _number(stats.get("availableDiskSpace")), _number(stats.get("memoryUsage"))  # OBS counts both in MB
    return Status(active=record.get("outputActive") is True, paused=record.get("outputPaused") is True, milliseconds=int(_number(record.get("outputDuration")) or 0),
                  size=int(_number(record.get("outputBytes")) or 0), free=None if free is None else int(free * 2 ** 20), lost=_whole(stats.get("outputSkippedFrames")),
                  pictures=_whole(stats.get("outputTotalFrames")), rate=_number(stats.get("activeFps")), processor=_number(stats.get("cpuUsage")),
                  memory=None if used is None else int(used * 2 ** 20), width=_whole(video.get("outputWidth")) or 0, height=_whole(video.get("outputHeight")) or 0,
                  scene=(line.current_scene() or "")[:80])


_HOTKEYS = ("StartRecording", "StopRecording", "PauseRecording", "UnpauseRecording", "SplitFile", "AddChapterMarker", "StartStreaming", "StopStreaming", "ForceStopStreaming", "StartReplayBuffer",
            "StopReplayBuffer", "SaveReplayBuffer", "StartVirtualCam", "StopVirtualCam", "Transition", "Screenshot", "SelectedSourceScreenshot")
_HELD = (("control", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("command", "Windows"))


def _key(value: object) -> str:
    """Return the first key in OBS' own words for it, for example ``{"bindings":[{"control":true,"key":"OBS_KEY_F10"}]}``."""
    try:
        one = json.loads(value)["bindings"][0] if isinstance(value, str) else {}
        name = one.get("key", "").removeprefix("OBS_KEY_")
        return " + ".join((*(word for held, word in _HELD if one.get(held) is True), name if len(name) < 4 else name.capitalize())) if name else ""
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return ""


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 2 ** 60 else None


def _whole(value: object) -> int | None:
    number = _number(value)
    return None if number is None else int(number)


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""
