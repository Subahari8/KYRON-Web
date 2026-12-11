"""KYRON Dark token values used by the M2 desktop shell.

A subset of the approved design tokens of ``7485b60:core/constants/design_tokens.py``
(owner register entry Q1a and the decisions of 2026-11-03). Only the values the
shell actually uses are carried, unchanged. Gradients, glow, shadows, motion
and unresolved tokens stay out: they were reference-only in the source and no
M2 component needs them.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemeTokens:
    """Read-only KYRON Dark values consumed by the stylesheet builder."""

    # Approved surface, border and accent colours (high confidence).
    background: str = "#000109"
    panel: str = "#030715"
    inset: str = "#060917"
    tile: str = "#101327"
    border: str = "#283047"
    border_sidebar: str = "#141634"
    accent_primary: str = "#7B5CFF"
    accent_secondary: str = "#00E5FF"
    # Measured text colours, approved as the working baseline.
    text_primary: str = "#F5F6F8"
    text_body: str = "#CAD5E2"
    text_secondary: str = "#95A1B7"
    text_muted: str = "#747D98"
    text_disabled: str = "#656F80"
    focus_ring: str = "#05699E"
    # Labelled semantic colours.
    warning: str = "#FFB300"
    error: str = "#FF4D4F"
    # Measured secondary-button hover state (sheet 08).
    hover_fill: str = "#0E0C34"
    hover_border: str = "#432382"
    # Approved radii: buttons and tiles 4, cards and panels 8, docks 12.
    radius_xs: int = 4
    radius_sm: int = 8
    radius_md: int = 12
    # Font families with their proposed Windows 11 fallbacks.
    font_body: str = '"Inter", "Segoe UI Variable Text", "Segoe UI", sans-serif'
    font_display: str = '"Exo 2", "Segoe UI Variable Display", "Segoe UI", sans-serif'
    # Approved type scale sizes in pixels.
    size_display2: int = 24
    size_heading1: int = 20
    size_heading2: int = 16
    size_body1: int = 14
    size_caption: int = 12


KYRON_DARK = ThemeTokens()
