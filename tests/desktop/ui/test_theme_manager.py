"""Minimal ThemeManager tests (RT-004 M1-FR-001; M1-T-UI-001 to M1-T-UI-007)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from desktop.ui.theme_manager import (
    OFFICIAL_THEME_NAME,
    WINDOW_BACKGROUND,
    ThemeManager,
    ThemeValidationError,
)
from shared.configuration.config_manager import ConfigManager


def _config_manager(settings_file: Path, **values: object) -> ConfigManager:
    """Create and load a configuration manager from the given top-level values."""
    settings_file.write_text(json.dumps(values), encoding="utf-8")
    manager = ConfigManager(settings_file)
    manager.load()
    return manager


class _ThemeOnlyConfig:
    """Stand-in exposing a raw ``theme`` value that ConfigManager would reject."""

    def __init__(self, theme: object) -> None:
        self.theme = theme

    def get(self, key: str, default: object = None) -> object:
        return self.theme if key == "theme" else default


# M1-T-UI-001


def test_official_theme_is_loaded_from_configuration(tmp_path: Path) -> None:
    config = _config_manager(
        tmp_path / "settings.json",
        theme={"name": "KYRON Dark", "mode": "Dark"},
    )
    theme = ThemeManager(config)

    theme.load()

    assert theme.name == OFFICIAL_THEME_NAME == "KYRON Dark"


# M1-T-UI-002


@pytest.mark.parametrize("name", ["Cyberpunk Neon", "  cyberpunk NEON  ", "kyron dark"])
def test_legacy_alias_and_case_are_normalized(tmp_path: Path, name: str) -> None:
    config = _config_manager(tmp_path / "settings.json", theme={"name": name, "mode": " dark "})
    theme = ThemeManager(config)

    theme.load()

    assert theme.name == "KYRON Dark"


# M1-T-UI-003


def test_unsupported_theme_name_is_rejected(tmp_path: Path) -> None:
    config = _config_manager(tmp_path / "settings.json", theme={"name": "Unknown", "mode": "Dark"})

    with pytest.raises(ThemeValidationError, match="Unsupported"):
        ThemeManager(config).load()


# M1-T-UI-004


def test_non_dark_mode_is_rejected(tmp_path: Path) -> None:
    config = _config_manager(
        tmp_path / "settings.json",
        theme={"name": "KYRON Dark", "mode": "Light"},
    )

    with pytest.raises(ThemeValidationError, match="Dark mode only"):
        ThemeManager(config).load()


# M1-T-UI-005


@pytest.mark.parametrize(
    "configured_theme",
    [
        "KYRON Dark",
        ["KYRON Dark"],
        {"name": "", "mode": "Dark"},
        {"name": "   ", "mode": "Dark"},
        {"name": "KYRON Dark", "mode": ""},
        {"name": 3, "mode": "Dark"},
    ],
)
def test_malformed_theme_is_rejected(configured_theme: object) -> None:
    theme = ThemeManager(_ThemeOnlyConfig(configured_theme))  # type: ignore[arg-type]

    with pytest.raises(ThemeValidationError):
        theme.load()


def test_failed_load_keeps_the_previous_name() -> None:
    theme = ThemeManager(_ThemeOnlyConfig({"name": "Cyberpunk Neon", "mode": "Light"}))  # type: ignore[arg-type]

    with pytest.raises(ThemeValidationError):
        theme.load()

    assert theme.name == OFFICIAL_THEME_NAME


# M1-T-UI-006


def test_defaults_without_configuration_manager() -> None:
    theme = ThemeManager()

    theme.load()

    assert theme.name == OFFICIAL_THEME_NAME


def test_defaults_without_theme_mapping() -> None:
    theme = ThemeManager(_ThemeOnlyConfig(None))  # type: ignore[arg-type]

    theme.load()

    assert theme.name == OFFICIAL_THEME_NAME


def test_load_argument_replaces_the_construction_manager(tmp_path: Path) -> None:
    bad = _ThemeOnlyConfig({"name": "Unknown", "mode": "Dark"})
    good = _config_manager(
        tmp_path / "settings.json",
        theme={"name": "Cyberpunk Neon", "mode": "Dark"},
    )
    theme = ThemeManager(bad)  # type: ignore[arg-type]

    theme.load(good)
    theme.load()

    assert theme.name == OFFICIAL_THEME_NAME


def test_construction_performs_no_validation() -> None:
    theme = ThemeManager(_ThemeOnlyConfig("not an object"))  # type: ignore[arg-type]

    assert theme.name == OFFICIAL_THEME_NAME


# M1-T-UI-007


def test_get_exposes_the_minimal_legacy_values() -> None:
    theme = ThemeManager()
    sentinel = object()

    assert theme.get("window") == {"background": "#000109"}
    assert WINDOW_BACKGROUND == "#000109"
    assert theme.get("theme_name") == OFFICIAL_THEME_NAME
    assert theme.get("unknown") is None
    assert theme.get("unknown", sentinel) is sentinel
