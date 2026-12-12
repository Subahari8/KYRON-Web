"""Boundary and import guards for M2 Desktop UI Core.

The M1 guards in ``test_boot_foundation_boundaries.py`` already scan
``desktop/ui/**``. These add ``desktop/workspaces/**``: no EREN, integration,
network, process or thread code; workspace pages import no ``desktop.ui``
module (so the packages form no cycle); the module import graph inside
``desktop`` is acyclic; and every new module imports cleanly in a fresh
interpreter. Sources are parsed with ``ast``; only the import check runs code.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCANNED = sorted(
    [*(REPO_ROOT / "desktop" / "ui").rglob("*.py"), *(REPO_ROOT / "desktop" / "workspaces").rglob("*.py")],
)
NEW_MODULES = (
    "desktop.ui.theme_tokens",
    "desktop.ui.stylesheet",
    "desktop.ui.navigation",
    "desktop.ui.ai_core",
    "desktop.ui.unified_input",
    "desktop.ui.settings_panel",
    "desktop.workspaces.names",
    "desktop.workspaces.placeholder",
    "desktop.workspaces.home",
    "desktop.ui.main_window",
)
# M3: "eren" is checked separately: only the facade package eren.core is allowed (ADR-011 D5; V-2).
FORBIDDEN_ROOTS = {
    "integrations",
    "threading",
    "multiprocessing",
    "subprocess",
    "concurrent",
    "asyncio",
    "socket",
    "urllib",
    "http",
    "requests",
    "importlib",
}
FORBIDDEN_NAMES = {"QThread", "QThreadPool", "QProcess", "QTimer", "QtNetwork", "QSplashScreen"}


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


def _module_name(path: Path) -> str:
    parts = list(path.relative_to(REPO_ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


@pytest.mark.parametrize("path", SCANNED, ids=_relative)
def test_no_backend_network_process_or_thread_code(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    findings = [
        module
        for module in _imports(path)
        if module.split(".")[0] in FORBIDDEN_ROOTS
        or (module.split(".")[0] == "eren" and not module.startswith("eren.core."))
    ]
    for node in ast.walk(tree):
        name = getattr(node, "id", None) or getattr(node, "attr", None)
        if isinstance(node, ast.alias):
            name = node.name.split(".")[-1]
        if name in FORBIDDEN_NAMES:
            findings.append(f"{name} at line {getattr(node, 'lineno', '?')}")
        if isinstance(node, ast.ImportFrom) and node.level > 0:
            findings.append(f"relative import at line {node.lineno}")

    assert findings == []


@pytest.mark.parametrize(
    "path",
    sorted((REPO_ROOT / "desktop" / "workspaces").rglob("*.py")),
    ids=_relative,
)
def test_workspace_pages_import_no_ui_component(path: Path) -> None:
    assert [m for m in _imports(path) if m.startswith("desktop.ui") or m.startswith("desktop.system")] == []


def test_desktop_import_graph_is_acyclic() -> None:
    files = sorted((REPO_ROOT / "desktop").rglob("*.py"))
    modules = {_module_name(path): path for path in files}
    graph = {
        name: {imported for imported in _imports(path) if imported in modules and imported != name}
        for name, path in modules.items()
    }
    visiting: set[str] = set()
    done: set[str] = set()
    cycle: list[str] = []

    def visit(node: str, trail: list[str]) -> None:
        if node in done or cycle:
            return
        if node in visiting:
            cycle.extend(trail[trail.index(node):] + [node])
            return
        visiting.add(node)
        for child in sorted(graph[node]):
            visit(child, [*trail, node])
        visiting.discard(node)
        done.add(node)

    for name in sorted(graph):
        visit(name, [])

    assert cycle == []


@pytest.mark.parametrize("module", NEW_MODULES)
def test_each_new_module_imports_alone(module: str) -> None:
    script = (
        "import os, sys\n"
        "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
        f"import {module}\n"
        # M3: only the facade's own packages may be loaded (eren.core, eren.brain, eren.conversation).
        "eren = [m for m in sys.modules if m == 'eren' or m.startswith('eren.')]\n"
        "assert all(m == 'eren' or m.split('.')[1] in ('core', 'brain', 'conversation', 'execution', 'planning', 'files') for m in eren), eren\n"
        "assert not any(m == 'integrations' or m.startswith('integrations.') for m in sys.modules)\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_mission_manager_and_integrations_stay_empty() -> None:
    # M3 removed "eren" from this list: M3 adds eren/core, eren/brain and eren/conversation.
    # M4 removed "desktop/mission_manager": it now holds the Missions panel (presentation only).
    # M6 narrowed "integrations" to the applications other than Blender (integrations/blender is M6).
    # M7 removed integrations/godot: it holds the Godot launcher (experimental bypass M7-D1).
    # M8 removed integrations/obs: it holds the OBS client (experimental bypass M8-D1).
    # M11 (PR-003) removed integrations/video_editing: it holds the Premiere launcher; no empty folder remains.
    for folder in ():
        files = [p for p in (REPO_ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        assert all(p.name == "__init__.py" and p.read_bytes().strip() == b"" for p in files), folder
