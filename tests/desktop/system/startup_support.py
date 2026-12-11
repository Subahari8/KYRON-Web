"""Shared stand-ins for StartupManager and main.py tests."""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from pathlib import Path

from desktop.system.application_context import ApplicationContext
from shared.configuration.config_manager import ConfigManager
from desktop.system.log_manager import LogManager


class FakeSignal:
    """Minimal stand-in for a Qt signal."""

    def __init__(self) -> None:
        self.slots: list[Callable[[], None]] = []

    def connect(self, slot: Callable[[], None]) -> None:
        self.slots.append(slot)

    def emit(self) -> None:
        for slot in list(self.slots):
            slot()


class FakeApp:
    """Stand-in for QApplication: metadata setters, aboutToQuit and exec()."""

    def __init__(self, exit_code: int = 0) -> None:
        self.aboutToQuit = FakeSignal()
        self.exit_code = exit_code
        self.metadata: dict[str, str] = {}
        self.exec_calls = 0

    def setApplicationName(self, value: str) -> None:
        self.metadata["name"] = value

    def setOrganizationName(self, value: str) -> None:
        self.metadata["organization"] = value

    def setApplicationVersion(self, value: str) -> None:
        self.metadata["version"] = value

    def exec(self) -> int:
        self.exec_calls += 1
        return self.exit_code


class RecordingTheme:
    """Theme stand-in that records load() calls and a probe value."""

    def __init__(self, journal: list[str], probe: Callable[[], object]) -> None:
        self.journal = journal
        self.probe = probe
        self.loaded_with: list[object] = []
        self.observed: list[object] = []

    def load(self, config_manager: object = None) -> None:
        self.journal.append("theme.load")
        self.loaded_with.append(config_manager)
        self.observed.append(self.probe())


class RecordingWindows:
    """Window-manager stand-in that records create_main_window() calls."""

    def __init__(self, journal: list[str]) -> None:
        self.journal = journal

    def create_main_window(self, config: object, theme: object) -> None:
        self.journal.append("window.create")


def write_settings(tmp_path: Path, **values: object) -> Path:
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps(values), encoding="utf-8")
    return settings


def make_context(
    tmp_path: Path,
    app: object,
    settings: Path | None = None,
    logger_name: str = "kyron_test.startup",
) -> ApplicationContext:
    """A context with an isolated LogManager and a temporary settings file."""
    return ApplicationContext(
        app,  # type: ignore[arg-type]
        config_manager=ConfigManager(
            settings if settings is not None else write_settings(tmp_path),
        ),
        log_manager=LogManager(
            log_directory=tmp_path / "logs",
            logger_name=logger_name,
            stream=io.StringIO(),
        ),
    )
