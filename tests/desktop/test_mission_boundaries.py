"""M4 boundaries: the desktop Missions panel is presentation only (ADR-011 D10)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PANEL_FILES = sorted((REPO_ROOT / "desktop" / "mission_manager").rglob("*.py"))
DESKTOP_FILES = sorted((REPO_ROOT / "desktop").rglob("*.py")) + [REPO_ROOT / "main.py"]


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


@pytest.mark.parametrize("path", PANEL_FILES, ids=lambda p: p.name)
def test_panel_imports_only_qt_and_eren_core(path: Path) -> None:
    allowed = ("PyQt6", "eren.core", "__future__")

    assert [m for m in _imports(path) if not m.startswith(allowed)] == []


@pytest.mark.parametrize("path", PANEL_FILES, ids=lambda p: p.name)
def test_panel_calls_nothing_in_eren(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    calls = {
        node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    names = {getattr(node, "id", None) for node in ast.walk(tree)}

    assert calls.isdisjoint({"submit", "pause_mission", "resume_mission", "cancel_mission", "pause", "resume"})
    assert names.isdisjoint({"QThread", "QTimer", "threading"})


@pytest.mark.parametrize("path", DESKTOP_FILES, ids=lambda p: p.relative_to(REPO_ROOT).as_posix())
def test_desktop_never_imports_eren_internals(path: Path) -> None:
    bad = [m for m in _imports(path) if m.split(".")[0] == "eren" and not m.startswith("eren.core.")]

    assert bad == []
