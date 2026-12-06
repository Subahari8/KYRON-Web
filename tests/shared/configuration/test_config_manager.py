"""Tests for KYRON's safe application configuration manager."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.configuration.config_manager import (
    DEFAULT_SETTINGS,
    ConfigManager,
    ConfigurationLoadError,
    ConfigurationValidationError,
)


def test_config_manager_loads_and_merges_default_values(tmp_path: Path) -> None:
    """Partial configuration preserves supplied values and fills safe defaults."""
    settings_file = tmp_path / "settings.json"
    settings_file.write_text(
        json.dumps({"application_name": "KYRON Test", "window": {"width": 900}}),
        encoding="utf-8",
    )
    manager = ConfigManager(settings_file)

    settings = manager.load()

    assert settings["application_name"] == "KYRON Test"
    assert settings["window"]["width"] == 900
    assert settings["window"]["height"] == DEFAULT_SETTINGS["window"]["height"]
    assert settings["theme"] == DEFAULT_SETTINGS["theme"]


def test_config_manager_uses_defaults_when_file_is_missing(tmp_path: Path) -> None:
    """A missing configuration file does not prevent a safe startup."""
    settings_file = tmp_path / "missing" / "settings.json"
    manager = ConfigManager(settings_file)

    settings = manager.load()

    assert settings == DEFAULT_SETTINGS
    assert settings_file.exists() is False


def test_config_manager_reports_invalid_json(tmp_path: Path) -> None:
    """Malformed JSON produces a clear configuration load error."""
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(ConfigurationLoadError):
        ConfigManager(settings_file).load()


def test_config_manager_reports_invalid_configuration_values(tmp_path: Path) -> None:
    """Invalid typed values are rejected after configuration loading."""
    settings_file = tmp_path / "settings.json"
    settings_file.write_text(
        json.dumps({"window": {"width": 0}}),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationValidationError, match="window.width"):
        ConfigManager(settings_file).load()


def test_config_manager_saves_and_reloads_validated_settings(tmp_path: Path) -> None:
    """Saving writes complete valid configuration and supports a fresh reload."""
    settings_file = tmp_path / "nested" / "settings.json"
    manager = ConfigManager(settings_file)
    manager.settings["application_name"] = "KYRON Saved"
    manager.settings["window"]["maximize"] = True

    manager.save()

    restored_manager = ConfigManager(settings_file)
    restored_settings = restored_manager.load()
    assert restored_settings["application_name"] == "KYRON Saved"
    assert restored_settings["window"]["maximize"] is True
