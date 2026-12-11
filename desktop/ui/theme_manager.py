"""Minimal KYRON Dark theme adapter for Module 1 (RT-004 M1-FR-001).

Loads and validates ``theme.name`` and ``theme.mode`` from the loaded
configuration and exposes the single window-background value the minimal
shell needs. ``KYRON Dark`` is the official theme; ``Cyberpunk Neon`` is the
documented legacy alias. Only Dark mode is supported.

``WINDOW_BACKGROUND`` is the baseline ``surface.background`` design-token
value (``7485b60:core/constants/design_tokens.py``). M2 adds ``tokens``, the
small set of approved KYRON Dark values the desktop shell uses
(``desktop.ui.theme_tokens``). The full design-token, icon and animation
systems are not part of this module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from desktop.ui.theme_tokens import KYRON_DARK, ThemeTokens

if TYPE_CHECKING:
    from shared.configuration.config_manager import ConfigManager


OFFICIAL_THEME_NAME = "KYRON Dark"
LEGACY_THEME_ALIASES = {"cyberpunk neon": OFFICIAL_THEME_NAME}
WINDOW_BACKGROUND = "#000109"
_DARK_MODE = "Dark"


class ThemeValidationError(ValueError):
    """Raised when configured theme values are unsupported or malformed."""


class ThemeManager:
    """Select the KYRON Dark theme and expose the minimal window values."""

    def __init__(self, config_manager: ConfigManager | None = None) -> None:
        """Store the optional configuration source; no I/O happens here (M1-TH-1).

        Args:
            config_manager: Loaded configuration used by ``load()`` when no
                other manager is passed to it.
        """
        self._config_manager = config_manager
        self.name: str = OFFICIAL_THEME_NAME
        self.mode: str = _DARK_MODE
        self.tokens: ThemeTokens = KYRON_DARK

    def load(self, config_manager: ConfigManager | None = None) -> None:
        """Load and validate the configured theme selection (M1-TH-2 to M1-TH-7).

        Args:
            config_manager: Optional configuration source that replaces the
                one supplied at construction.

        Raises:
            ThemeValidationError: If the ``theme`` value is not an object, if
                ``name`` or ``mode`` is empty or not a string, if the name is
                not ``KYRON Dark`` or a documented alias, or if the mode is
                not ``Dark``.
        """
        if config_manager is not None:
            self._config_manager = config_manager

        configured_name, configured_mode = self._configured_theme()
        name = self._normalize_theme_name(configured_name)
        if configured_mode.strip().lower() != _DARK_MODE.lower():
            raise ThemeValidationError("KYRON Desktop V1 supports Dark mode only.")
        self.name = name
        self.mode = _DARK_MODE

    def get(self, key: str, default: object = None) -> object:
        """Return a legacy top-level theme value (M1-TH-8).

        Args:
            key: ``"window"`` or ``"theme_name"``.
            default: Value returned for any other key.

        Returns:
            ``{"background": WINDOW_BACKGROUND}`` for ``"window"``, the active
            theme name for ``"theme_name"``, otherwise ``default``.
        """
        if key == "window":
            return {"background": WINDOW_BACKGROUND}
        if key == "theme_name":
            return self.name
        return default

    def _configured_theme(self) -> tuple[str, str]:
        """Read the configured name and mode, applying defaults when absent."""
        if self._config_manager is None:
            return OFFICIAL_THEME_NAME, _DARK_MODE

        configured_theme = self._config_manager.get("theme", {})
        if configured_theme is None:
            return OFFICIAL_THEME_NAME, _DARK_MODE
        if not isinstance(configured_theme, dict):
            raise ThemeValidationError("theme configuration must be an object.")

        name = configured_theme.get("name", OFFICIAL_THEME_NAME)
        mode = configured_theme.get("mode", _DARK_MODE)
        if not isinstance(name, str) or not name.strip():
            raise ThemeValidationError("theme.name must be a non-empty string.")
        if not isinstance(mode, str) or not mode.strip():
            raise ThemeValidationError("theme.mode must be a non-empty string.")
        return name, mode

    @staticmethod
    def _normalize_theme_name(name: str) -> str:
        """Resolve the official name or a documented legacy alias."""
        normalized_name = name.strip().lower()
        if normalized_name == OFFICIAL_THEME_NAME.lower():
            return OFFICIAL_THEME_NAME
        if normalized_name in LEGACY_THEME_ALIASES:
            return LEGACY_THEME_ALIASES[normalized_name]
        raise ThemeValidationError(f"Unsupported Desktop V1 theme: {name}.")
