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
"""

from __future__ import annotations

from collections.abc import Iterator
import urllib.error
from pathlib import Path

import pytest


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
