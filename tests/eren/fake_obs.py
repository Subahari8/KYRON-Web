"""An OBS for tests: it answers the requests of ``integrations.obs`` as OBS 33 does, and writes its recordings into a folder."""

from __future__ import annotations

import base64
import time
from pathlib import Path

from integrations.obs.client import ObsClient, ObsSettings
from integrations.obs.line import ObsLine


class FakeObs:
    """``clock`` is the time of the recording in seconds, moved by the test."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder, self.asked = folder, []
        self.there, self.password, self.dead = True, "secret-zebra", False
        self.active = self.paused = False
        self.milliseconds, self.free, self.late, self.refuses, self.silent_stop = 0, 200 * 1024, 0, set(), False
        self.file: Path | None = None
        self.keys = {"StartRecording": "F10", "StopRecording": "F10", "StartStreaming": "F9", "StopStreaming": "F9"}
        self.cut_off = False  # OBS is closed in the middle of an answer
        self.connections = 0

    def line(self, password: str | None = "secret-zebra") -> ObsLine:
        return ObsLine(ObsClient(connect=self.connect, password=lambda: password, logging_safe=lambda: True, settings=ObsSettings("127.0.0.1")))

    def connect(self, host, port, password, timeout):
        from obsws_python.error import OBSSDKError
        assert (host, port) == ("127.0.0.1", 4455)
        if not self.there:
            raise ConnectionRefusedError
        if password != self.password:
            raise OBSSDKError("no")
        self.connections += 1
        self.dead = False
        return self

    def disconnect(self) -> None:
        self.connections -= 1

    def begin(self) -> None:
        self.active, self.paused, self.milliseconds = True, False, 0
        self.file = self.folder / f"zebra {time.monotonic_ns()}.mkv"
        self.file.write_bytes(b"x" * 3000)

    def end(self) -> None:
        self.active = self.paused = False

    def send(self, request, data=None, raw=False):
        from obsws_python.error import OBSSDKRequestError
        self.asked.append(request)
        if self.dead or not self.there:
            raise ConnectionResetError
        if self.cut_off:
            raise ValueError("Expecting value")
        if request in self.refuses:
            raise OBSSDKRequestError(request, 500, "no")
        if request == "GetProfileParameter":
            assert data["parameterCategory"] == "Hotkeys"
            key = self.keys.get(data["parameterName"].removeprefix("OBSBasic."), "")
            return {"parameterValue": '{"bindings":[{"key":"OBS_KEY_%s"}]}' % key if key else None}
        if request == "GetSourceScreenshot":
            assert data["sourceName"] == "Quokka scene" and (data["imageWidth"], data["imageHeight"]) == (960, 540)
            return {"imageData": "data:image/jpg;base64," + base64.b64encode(b"a picture").decode()}
        if request == "StartRecord":
            self.begin()
            return {}
        if request == "StopRecord":
            self.end()
            return {} if self.silent_stop else {"outputPath": str(self.file)}
        if request in ("PauseRecord", "ResumeRecord"):
            self.paused = request == "PauseRecord"
            return {}
        if request == "GetRecordStatus":
            if self.late:
                self.late -= 1
                return {"outputActive": False, "outputPaused": False, "outputDuration": 0, "outputBytes": 0}
            return {"outputActive": self.active, "outputPaused": self.paused, "outputDuration": self.milliseconds if self.active else 0, "outputBytes": 3000 if self.active else 0}
        return {"GetStats": {"availableDiskSpace": self.free, "memoryUsage": 300.0, "cpuUsage": 1.5, "activeFps": 60.0, "outputSkippedFrames": 2, "outputTotalFrames": 200},
                "GetVideoSettings": {"outputWidth": 1920, "outputHeight": 1080}, "GetCurrentProgramScene": {"sceneName": "Quokka scene"}, "GetRecordDirectory": {"recordDirectory": str(self.folder)}}[request]
