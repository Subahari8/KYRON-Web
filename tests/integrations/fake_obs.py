"""A fake OBS (obs-websocket 5 request subset) for the M8 tests. No network, no OBS."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from obsws_python.error import OBSSDKRequestError, OBSSDKTimeoutError


class FakeObs:
    """Answers ``send(request, data, raw=True)`` like obs-websocket; records every call."""

    def __init__(self, *, scenes: tuple[str, ...] = ("Gameplay", "Webcam"), directory: str = r"D:\Videos",
                 start_after_polls: int | None = 2) -> None:
        self.recording = False
        self.directory = directory  # OBS's own configured output folder; KYRON never changes it (M8-D12)
        self.start_after_polls = start_after_polls  # F-2: OBS starts its output after answering StartRecord
        self._starting: int | None = None
        self.duration_ms: int | None = 0  # outputDuration while recording (verified field, M8-D19); None = missing
        self.scenes = list(scenes)
        self.current = scenes[0] if scenes else ""
        self.calls: list[tuple[str, dict | None]] = []
        self.fail: dict[str, object] = {}  # request -> error code (int) or an exception instance
        self.disconnects = 0
        self.write_file = True  # StopRecord writes the recording into the record directory
        self.file_bytes = b"\x00" * 2048
        self.output_name = "2026-12-11 20-00-00.mkv"
        self.set_scene_effective = True

    def _maybe_fail(self, request: str) -> None:
        failure = self.fail.get(request)
        if isinstance(failure, int):
            raise OBSSDKRequestError(request, failure, "fake failure")
        if isinstance(failure, BaseException):
            raise failure

    def send(self, request: str, data: dict | None = None, raw: bool = False):
        assert raw is True, "the client must use obs-websocket field names"
        self.calls.append((request, data))
        self._maybe_fail(request)
        if request == "GetRecordStatus":
            if self._starting is not None and self.start_after_polls is not None:
                self._starting += 1
                if self._starting > self.start_after_polls:
                    self.recording, self._starting = True, None
            status = {"outputActive": self.recording, "outputPaused": False, "outputBytes": 0}
            if self.duration_ms is not None:
                ms = self.duration_ms if self.recording else 0
                status["outputDuration"] = ms
                status["outputTimecode"] = f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"
            return status
        if request == "StartRecord":
            if self.start_after_polls == 0:
                self.recording = True
            else:
                self._starting = 0  # becomes active only after some status reads, or never (None)
            return None
        if request == "StopRecord":
            self.recording = False
            path = Path(self.directory) / self.output_name
            if self.write_file:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(self.file_bytes)
            return {"outputPath": str(path)}
        if request == "GetSceneList":
            return {"currentProgramSceneName": self.current, "scenes": [{"sceneName": s} for s in self.scenes]}
        if request == "GetCurrentProgramScene":
            return {"currentProgramSceneName": self.current, "sceneName": self.current}
        if request == "SetCurrentProgramScene":
            if self.set_scene_effective:
                self.current = data["sceneName"]
            return None
        raise AssertionError(f"unexpected request {request}")

    def disconnect(self) -> None:
        self.disconnects += 1

    def stop_outside(self) -> None:
        """The user stops the recording with OBS's own button (KYRON is not told; F-1)."""
        self.recording = False

    def restart_outside(self) -> None:
        """The user starts a new recording with OBS's own button: its duration starts again at 0 (F-1)."""
        self.recording, self.duration_ms = True, 0


class FakeWall:
    """Local time tied to the fake OBS duration, so one recording keeps one timeline origin (F-1 tests).

    ``now = base + shift + duration``: moving ``duration_ms`` alone keeps the origin; ``shift`` moves it,
    as a restart in OBS (or a pause) does.
    """

    def __init__(self, obs: FakeObs) -> None:
        self.obs = obs
        self.base = datetime.now().astimezone()
        self.shift = timedelta(0)

    def __call__(self) -> datetime:
        return self.base + self.shift + timedelta(milliseconds=self.obs.duration_ms or 0)


TIMEOUT = OBSSDKTimeoutError("timeout")
