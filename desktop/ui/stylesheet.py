"""Stylesheet for the M2 desktop shell, built from the KYRON Dark tokens.

Pure string generation: nothing here applies the stylesheet. ``MainWindow``
applies it to itself, so the M1 window stylesheet stays unchanged. Widgets
are selected by object name or by the ``kyronRole``, ``kyronSurface`` and
``kyronState`` dynamic properties defined below.
"""

from __future__ import annotations

from desktop.ui.theme_tokens import ThemeTokens

PROP_ROLE = "kyronRole"
PROP_SURFACE = "kyronSurface"
PROP_STATE = "kyronState"

ROLE_NAV = "nav"
ROLE_SECONDARY = "secondary"
ROLE_MUTED = "muted"
ROLE_HEADING = "heading"
SURFACE_PANEL = "panel"

SHELL = "kyronShell"
SIDEBAR = "kyronSidebar"
WORDMARK = "kyronWordmark"
WORKSPACE_TITLE = "kyronWorkspaceTitle"
INPUT_BAR = "kyronInputBar"
INPUT_FIELD = "kyronInput"
SUBMIT_BUTTON = "kyronSubmit"
FEEDBACK = "kyronFeedback"
AI_CORE_NAME = "kyronAiCoreName"


def build_stylesheet(tokens: ThemeTokens) -> str:
    """Return the shell stylesheet for ``tokens``.

    Args:
        tokens: The KYRON Dark values supplied by ``ThemeManager.tokens``.

    Returns:
        Qt stylesheet text.
    """
    t = tokens
    return f"""
QWidget {{
    color: {t.text_body};
    font-family: {t.font_body};
    font-size: {t.size_body1}px;
}}
#{SHELL} {{
    background-color: {t.background};
}}
#{SIDEBAR} {{
    background-color: {t.panel};
    border-right: 1px solid {t.border_sidebar};
}}
#{WORDMARK} {{
    color: {t.text_primary};
    font-family: {t.font_display};
    font-size: {t.size_heading1}px;
    font-weight: 600;
}}
QPushButton[{PROP_ROLE}="{ROLE_NAV}"] {{
    background-color: transparent;
    color: {t.text_secondary};
    border: 1px solid transparent;
    border-radius: {t.radius_xs}px;
    padding: 8px 12px;
    text-align: left;
}}
QPushButton[{PROP_ROLE}="{ROLE_NAV}"]:hover {{
    background-color: {t.hover_fill};
    border: 1px solid {t.hover_border};
    color: {t.text_primary};
}}
QPushButton[{PROP_ROLE}="{ROLE_NAV}"]:checked {{
    background-color: {t.tile};
    border: 1px solid {t.accent_primary};
    color: {t.text_primary};
}}
QPushButton[{PROP_ROLE}="{ROLE_NAV}"]:focus {{
    border: 2px solid {t.focus_ring};
}}
#{WORKSPACE_TITLE} {{
    color: {t.text_primary};
    font-family: {t.font_display};
    font-size: {t.size_display2}px;
    font-weight: 600;
}}
QLabel[{PROP_ROLE}="{ROLE_HEADING}"] {{
    color: {t.text_primary};
    font-family: {t.font_display};
    font-size: {t.size_heading2}px;
    font-weight: 500;
}}
QLabel[{PROP_ROLE}="{ROLE_SECONDARY}"] {{
    color: {t.text_secondary};
}}
QLabel[{PROP_ROLE}="{ROLE_MUTED}"] {{
    color: {t.text_muted};
    font-size: {t.size_caption}px;
}}
QFrame[{PROP_SURFACE}="{SURFACE_PANEL}"] {{
    background-color: {t.panel};
    border: 1px solid {t.border};
    border-radius: {t.radius_sm}px;
}}
#{INPUT_BAR} {{
    background-color: {t.panel};
    border-top: 1px solid {t.border};
}}
QLineEdit, QListWidget, QComboBox {{
    background-color: {t.inset};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: {t.radius_xs}px;
    padding: 4px 8px;
    selection-background-color: {t.accent_primary};
    selection-color: {t.text_primary};
}}
QLineEdit:focus, QListWidget:focus, QComboBox:focus {{
    border: 2px solid {t.focus_ring};
}}
QLineEdit:disabled, QComboBox:disabled {{
    color: {t.text_disabled};
}}
QScrollBar:vertical, QScrollBar:horizontal {{
    background: {t.background};
    border: none;
    width: 10px;
    height: 10px;
}}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {t.tile};
    border: 1px solid {t.border};
    border-radius: {t.radius_xs}px;
    min-height: 24px;
    min-width: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none;
    border: none;
    width: 0px;
    height: 0px;
}}
QComboBox QAbstractItemView {{
    background-color: {t.inset};
    color: {t.text_primary};
    selection-background-color: {t.accent_primary};
}}
QLineEdit#{INPUT_FIELD} {{
    background-color: {t.inset};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: {t.radius_xs}px;
    padding: 8px 12px;
    selection-background-color: {t.accent_primary};
}}
QLineEdit#{INPUT_FIELD}:focus {{
    border: 2px solid {t.focus_ring};
}}
QPushButton#{SUBMIT_BUTTON} {{
    background-color: {t.tile};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: {t.radius_xs}px;
    padding: 8px 16px;
}}
QPushButton#{SUBMIT_BUTTON}:hover {{
    background-color: {t.hover_fill};
    border: 1px solid {t.hover_border};
}}
QPushButton#{SUBMIT_BUTTON}:focus {{
    border: 2px solid {t.focus_ring};
}}
QPushButton[{PROP_ROLE}="action"] {{
    background-color: {t.tile};
    color: {t.text_primary};
    border: 1px solid {t.border};
    border-radius: {t.radius_xs}px;
    padding: 6px 12px;
}}
QPushButton[{PROP_ROLE}="action"]:hover {{
    background-color: {t.hover_fill};
    border: 1px solid {t.hover_border};
}}
QPushButton[{PROP_ROLE}="action"]:disabled {{
    color: {t.text_disabled};
    border: 1px solid {t.border_sidebar};
}}
QLabel#{FEEDBACK} {{
    color: {t.text_muted};
    font-size: {t.size_caption}px;
}}
QLabel#{FEEDBACK}[{PROP_STATE}="empty"] {{
    color: {t.warning};
}}
QLabel#{FEEDBACK}[{PROP_STATE}="submitted"] {{
    color: {t.text_secondary};
}}
QLabel#{FEEDBACK}[{PROP_STATE}="error"] {{
    color: {t.error};
}}
QLabel#{FEEDBACK}[{PROP_STATE}="processing"] {{
    color: {t.text_secondary};
}}
QLabel#{FEEDBACK}[{PROP_STATE}="completed"] {{
    color: {t.text_body};
}}
QLabel#{FEEDBACK}[{PROP_STATE}="unsupported"] {{
    color: {t.warning};
}}
#{AI_CORE_NAME} {{
    color: {t.text_primary};
    font-family: {t.font_display};
    font-size: {t.size_heading1}px;
    font-weight: 600;
}}
"""
