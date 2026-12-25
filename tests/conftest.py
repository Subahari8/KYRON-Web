"""Suite-wide test isolation (M4).

The default EREN facade persists missions under ``%LOCALAPPDATA%\\KYRON``
(ADR-011 D9). Every test gets its own temporary ``LOCALAPPDATA`` so no test
reads or writes the real per-user data folder.

M9 (AI-010): no automated test talks to a real Ollama server. The default
Ollama transport is replaced by one that refuses to connect, so a request
that reaches the chat path gets the "Ollama is not running" refusal unless
the test injects a fake transport. The live server is used only in the
Project Owner's manual test.

M12 (EX-004): no automated test opens a real browser. ``webbrowser.open``
fails the test unless the test replaces it.

M14 (SY-003): no automated test touches the real Windows start-up list, shows
a real tray icon or message box, or reaches a running KYRON. The registry is
replaced by one that fails the test, Windows offers no tray unless a test says
so, and the one-instance lock and channel follow the temporary ``LOCALAPPDATA``.

AI-011: no automated test reaches the Owner's Ollama or starts ``ollama.exe``.
The runtime's raw-socket client refuses port 11434 before any connection is
made, and launching any ``ollama.exe`` fails the test. (With the temporary
``LOCALAPPDATA`` the default install path does not exist either.) Runtime
tests use fake HTTP servers on free local ports and harmless helper processes.

Web M5-A: no automated test starts an application of this computer or changes its windows. The lock is in the
environment, so that the child processes that many tests start are locked as well, and each of them again. A trial with
real applications is never a part of the tests; those that only read from the real Windows run on request
(``KYRON_REAL_WINDOWS=1``).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
import urllib.error
from pathlib import Path

import pytest

os.environ["KYRON_TEST_NO_PROGRAMS"] = "1"  # integrations.windows.programs.TEST_LOCK, before anything is imported or started


@pytest.fixture(autouse=True)
def isolated_local_app_data(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point ``LOCALAPPDATA`` at a fresh temporary folder for the test."""
    folder = tmp_path_factory.mktemp("localappdata")
    monkeypatch.setenv("LOCALAPPDATA", str(folder))
    yield folder


@pytest.fixture(autouse=True)
def no_real_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the default Ollama transport refuse to connect (AI-010: tests never reach a live model)."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise urllib.error.URLError(ConnectionRefusedError(10061, "refused in tests"))

    monkeypatch.setattr("eren.ai.ollama_provider.urllib.request.urlopen", refuse)


@pytest.fixture(autouse=True)
def no_real_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any test that would open a real browser (EX-004)."""

    def refuse(*args: object, **kwargs: object) -> bool:
        raise AssertionError("a test tried to open a real browser")

    monkeypatch.setattr("webbrowser.open", refuse)


@pytest.fixture(autouse=True)
def no_real_windows_integration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests away from the real start-up list, tray and message boxes (SY-003)."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a test tried to use the real Windows registry or a real message box")

    for name in ("OpenKey", "CreateKeyEx", "SetValueEx", "DeleteValue", "QueryValueEx"):
        monkeypatch.setattr(f"desktop.system.launch_at_login.winreg.{name}", refuse)
    monkeypatch.setattr("desktop.system.tray.tray_available", lambda: False)
    monkeypatch.setattr("desktop.system.tray.ask_user", refuse)
    monkeypatch.setattr("desktop.system.tray.tell_user", refuse)
    monkeypatch.setattr("main.tell_user", refuse)


@pytest.fixture(autouse=True)
def no_real_program(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any test that would start a real application or bring a real window to the front (Web M5-A).

    A second lock beside the one in the environment, which also covers child processes.
    """
    monkeypatch.setenv("KYRON_TEST_NO_PROGRAMS", "1")

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a test tried to start a real application")

    for name in ("spawn", "activate", "bring", "show_again"):
        monkeypatch.setattr(f"integrations.windows.programs.WindowsApi.{name}", refuse)


@pytest.fixture(autouse=True)
def no_real_ollama_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the AI-011 runtime away from the real Ollama (port 11434) and from ``ollama.exe``."""
    from eren.ai.ollama_provider import RawHttpClient
    from integrations.ollama import server

    real_connect = RawHttpClient._connect
    real_launch = server._launch

    def connect(self: RawHttpClient, timeout: float):  # type: ignore[no-untyped-def]
        if self._port == 11434:
            raise ConnectionRefusedError(10061, "port 11434 refused in tests")
        return real_connect(self, timeout)

    def launch(args: list[str], cwd: str):  # type: ignore[no-untyped-def]
        if Path(args[0]).name.lower() == "ollama.exe":
            raise AssertionError("a test tried to start ollama.exe")
        return real_launch(args, cwd)

    monkeypatch.setattr(RawHttpClient, "_connect", connect)
    monkeypatch.setattr(server, "_launch", launch)
