"""M2 theme tests: approved token values, stylesheet content and application to the shell."""

from __future__ import annotations

import dataclasses

import pytest

from desktop.ui.main_window import MainWindow
from desktop.ui.stylesheet import build_stylesheet
from desktop.ui.theme_manager import WINDOW_BACKGROUND, ThemeManager
from desktop.ui.theme_tokens import KYRON_DARK, ThemeTokens
from tests.qt_app import APPLICATION

# Values of 7485b60:core/constants/design_tokens.py that the shell carries.
APPROVED = {
    "background": "#000109",
    "panel": "#030715",
    "inset": "#060917",
    "tile": "#101327",
    "border": "#283047",
    "border_sidebar": "#141634",
    "accent_primary": "#7B5CFF",
    "accent_secondary": "#00E5FF",
    "text_primary": "#F5F6F8",
    "text_body": "#CAD5E2",
    "text_secondary": "#95A1B7",
    "text_muted": "#747D98",
    "text_disabled": "#656F80",
    "focus_ring": "#05699E",
    "warning": "#FFB300",
    "error": "#FF4D4F",
    "hover_fill": "#0E0C34",
    "hover_border": "#432382",
    "radius_xs": 4,
    "radius_sm": 8,
    "radius_md": 12,
    "size_display2": 24,
    "size_heading1": 20,
    "size_heading2": 16,
    "size_body1": 14,
    "size_caption": 12,
}


@pytest.mark.parametrize(("field", "value"), sorted(APPROVED.items()))
def test_token_matches_the_approved_value(field: str, value: object) -> None:
    assert getattr(KYRON_DARK, field) == value


def test_tokens_are_immutable_and_match_the_m1_background() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        KYRON_DARK.background = "#FFFFFF"  # type: ignore[misc]
    assert KYRON_DARK.background == WINDOW_BACKGROUND


def test_theme_manager_exposes_the_tokens_and_mode() -> None:
    theme = ThemeManager()
    theme.load()

    assert theme.tokens is KYRON_DARK
    assert theme.mode == "Dark"


def test_stylesheet_uses_only_the_supplied_tokens() -> None:
    custom = ThemeTokens(background="#111111", accent_primary="#222222", focus_ring="#333333")

    sheet = build_stylesheet(custom)

    assert "#111111" in sheet and "#222222" in sheet and "#333333" in sheet
    assert "#000109" not in sheet and "#7B5CFF" not in sheet


def test_shell_applies_the_theme_stylesheet() -> None:
    window = MainWindow()

    assert window.styleSheet() == build_stylesheet(KYRON_DARK)
    assert "#000109" in window.styleSheet()
    assert APPLICATION is not None
