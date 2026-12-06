"""Safe loading, validation, and persistence for KYRON configuration."""

from __future__ import annotations

from copy import deepcopy
import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


DEFAULT_SETTINGS: dict[str, Any] = {
    "application_name": "KYRON",
    "organization_name": "KYRON",
    "version": "0.0.0",
    "window": {
        "title": "KYRON",
        "width": 1400,
        "height": 850,
        "maximize": False,
    },
    "theme": {
        "name": "KYRON Dark",
        "mode": "Dark",
    },
    "startup": {
        "show_splash": True,
    },
    "logging": {
        "level": "INFO",
    },
}


class ConfigurationError(RuntimeError):
    """Base error for configuration operations."""


class ConfigurationLoadError(ConfigurationError):
    """Raised when a configuration file cannot be read as JSON."""


class ConfigurationValidationError(ConfigurationError, ValueError):
    """Raised when configuration data does not meet the required schema."""


class ConfigurationSaveError(ConfigurationError):
    """Raised when validated configuration cannot be persisted safely."""


class ConfigManager:
    """Maintain KYRON's validated application configuration."""

    def __init__(self, settings_file: Path | None = None) -> None:
        """Create a manager for the supplied or standard settings file."""
        root = Path(__file__).resolve().parents[2]
        self.settings_file = settings_file or (
            root / "config" / "settings" / "settings.json"
        )
        self.settings: dict[str, Any] = self._default_settings()

    def load(self) -> dict[str, Any]:
        """Load settings, using defaults when no settings file exists.

        Raises:
            ConfigurationLoadError: If the file cannot be read as JSON.
            ConfigurationValidationError: If the loaded values are invalid.
        """
        if not self.settings_file.exists():
            self.settings = self._default_settings()
            return self.settings

        try:
            with self.settings_file.open("r", encoding="utf-8") as file:
                loaded_settings = json.load(file)
        except (OSError, json.JSONDecodeError) as error:
            raise ConfigurationLoadError(
                f"Unable to load settings file: {self.settings_file}",
            ) from error

        self.settings = self._merge_defaults(loaded_settings)
        self.validate()
        return self.settings

    def save(self) -> None:
        """Validate and atomically persist the current configuration.

        Raises:
            ConfigurationValidationError: If the current values are invalid.
            ConfigurationSaveError: If settings cannot be written safely.
        """
        self.validate()
        temporary_file: Path | None = None
        try:
            self.settings_file.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.settings_file.parent,
                delete=False,
            ) as file:
                temporary_file = Path(file.name)
                json.dump(self.settings, file, indent=4)
                file.write("\n")
            temporary_file.replace(self.settings_file)
        except (OSError, TypeError, ValueError) as error:
            raise ConfigurationSaveError(
                f"Unable to save settings file: {self.settings_file}",
            ) from error
        finally:
            if temporary_file is not None and temporary_file.exists():
                try:
                    temporary_file.unlink(missing_ok=True)
                except OSError:
                    pass

    def validate(self) -> None:
        """Validate the current configuration against KYRON's required values.

        Raises:
            ConfigurationValidationError: If a required value has an invalid type.
        """
        self._validate_mapping(self.settings, "configuration")
        self._validate_string("application_name")
        self._validate_string("organization_name")
        self._validate_string("version")

        window = self._validate_mapping(self.settings.get("window"), "window")
        self._validate_string_value(window.get("title"), "window.title")
        self._validate_positive_integer(window.get("width"), "window.width")
        self._validate_positive_integer(window.get("height"), "window.height")
        self._validate_boolean(window.get("maximize"), "window.maximize")

        theme = self._validate_mapping(self.settings.get("theme"), "theme")
        self._validate_string_value(theme.get("name"), "theme.name")
        self._validate_string_value(theme.get("mode"), "theme.mode")

        startup = self._validate_mapping(self.settings.get("startup"), "startup")
        self._validate_boolean(startup.get("show_splash"), "startup.show_splash")

        logging_settings = self._validate_mapping(
            self.settings.get("logging"),
            "logging",
        )
        self._validate_log_level(logging_settings.get("level"))

    def get(self, key: str, default: Any = None) -> Any:
        """Return a top-level configuration value or the supplied default."""
        return self.settings.get(key, default)

    @staticmethod
    def _default_settings() -> dict[str, Any]:
        """Return an independent copy of KYRON's default configuration."""
        return deepcopy(DEFAULT_SETTINGS)

    def _merge_defaults(self, settings: object) -> dict[str, Any]:
        """Merge valid mapping-shaped settings with defaults without losing extras."""
        self._validate_mapping(settings, "configuration")
        return self._merge_mapping(self._default_settings(), settings)

    @classmethod
    def _merge_mapping(
        cls,
        defaults: dict[str, Any],
        supplied: dict[str, Any],
    ) -> dict[str, Any]:
        """Recursively merge supplied values over default values."""
        merged = deepcopy(defaults)
        for key, value in supplied.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = cls._merge_mapping(merged[key], value)
            else:
                merged[key] = value
        return merged

    @staticmethod
    def _validate_mapping(value: object, name: str) -> dict[str, Any]:
        """Return a mapping value or raise a configuration validation error."""
        if not isinstance(value, dict):
            raise ConfigurationValidationError(f"{name} must be an object.")
        return value

    def _validate_string(self, key: str) -> None:
        """Validate one required top-level string value."""
        self._validate_string_value(self.settings.get(key), key)

    @staticmethod
    def _validate_string_value(value: object, name: str) -> None:
        """Validate a non-empty string value."""
        if not isinstance(value, str) or not value.strip():
            raise ConfigurationValidationError(f"{name} must be a non-empty string.")

    @staticmethod
    def _validate_positive_integer(value: object, name: str) -> None:
        """Validate a positive integer value while excluding booleans."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ConfigurationValidationError(f"{name} must be a positive integer.")

    @staticmethod
    def _validate_boolean(value: object, name: str) -> None:
        """Validate a boolean value."""
        if not isinstance(value, bool):
            raise ConfigurationValidationError(f"{name} must be a boolean.")

    @staticmethod
    def _validate_log_level(value: object) -> None:
        """Validate a standard named logging level for the central logger."""
        if (
            not isinstance(value, str)
            or value.upper() not in logging.getLevelNamesMapping()
        ):
            raise ConfigurationValidationError(
                "logging.level must be a standard logging level name.",
            )
