"""M2 read-only Settings surface tests."""

from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtWidgets import QAbstractButton, QAbstractSpinBox, QComboBox, QLabel, QLineEdit

from desktop.ui.settings_panel import NOT_AVAILABLE, READ_ONLY_NOTE, SettingsPanel
from desktop.ui.theme_manager import ThemeManager
from shared.configuration.config_manager import ConfigManager
from tests.qt_app import APPLICATION


def _config(tmp_path: Path) -> ConfigManager:
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps({"version": "9.8.7", "window": {"title": "K", "width": 1280, "height": 720}}),
        encoding="utf-8",
    )
    config = ConfigManager(settings)
    config.load()
    return config


def test_shows_theme_and_settings_values(tmp_path: Path) -> None:
    theme = ThemeManager()
    theme.load()
    panel = SettingsPanel(theme, _config(tmp_path))

    assert panel.values == {
        "Theme": "KYRON Dark",
        "Mode": "Dark",
        "Background": "#000109",
        "Accent": "#7B5CFF",
        "Version": "9.8.7",
        "Window size": "1280 x 720",
    }
    texts = [label.text() for label in panel.findChildren(QLabel)]
    assert "KYRON Dark" in texts and "1280 x 720" in texts and READ_ONLY_NOTE in texts
    assert APPLICATION is not None


def test_has_no_editable_controls(tmp_path: Path) -> None:
    panel = SettingsPanel(ThemeManager(), _config(tmp_path))

    for kind in (QLineEdit, QComboBox, QAbstractButton, QAbstractSpinBox):
        assert panel.findChildren(kind) == []


def test_does_not_change_the_settings_file(tmp_path: Path) -> None:
    config = _config(tmp_path)
    before = (tmp_path / "settings.json").read_bytes()

    SettingsPanel(ThemeManager(), config)

    assert (tmp_path / "settings.json").read_bytes() == before


def test_without_configuration_shows_not_available() -> None:
    panel = SettingsPanel(ThemeManager(), None)

    assert panel.values["Version"] == NOT_AVAILABLE
    assert panel.values["Window size"] == NOT_AVAILABLE
