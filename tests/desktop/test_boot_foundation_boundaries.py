"""Boundary and repository guards for Module 1 Boot & Foundation (RT-004).

M1-T-UI-013 (no splash), M1-T-BND-002 (excluded folders stay empty),
M1-T-BND-003 (AST criteria C-1 to C-7), M1-T-BND-005 (shipped settings
unchanged), plus import-correctness checks: every new module imports cleanly
in a fresh interpreter, in any order, without circular-import errors, and the
startup path starts no thread or process. Sources are parsed with ``ast``;
only the import checks execute code, in a subprocess.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTUP_PATH_FILES = (
    REPO_ROOT / "main.py",
    REPO_ROOT / "desktop" / "system" / "startup_manager.py",
    *sorted((REPO_ROOT / "desktop" / "ui").rglob("*.py")),
)
# desktop/workspaces was excluded in M1; M2 (Desktop UI Core) adds the workspace pages there.
# eren was excluded in M1 and M2; M3 (EREN Core / Facade) adds eren/core, eren/brain, eren/conversation.
# desktop/mission_manager was excluded until M3; M4 (Mission Manager) adds the Missions panel there.
# integrations was excluded until M5; M6 (Blender, experimental bypass OD-8) adds integrations/blender only.
# M7 (Godot, experimental bypass M7-D1) adds integrations/godot (the launcher).
# M8 (OBS, experimental bypass M8-D1) adds integrations/obs (client and credential reader).
# M11 (PR-003) adds integrations/video_editing/premiere_launcher.py: no excluded folder remains.
EXCLUDED_FOLDERS: tuple[str, ...] = ()
NEW_MODULES = (
    "desktop.ui.theme_manager",
    "desktop.ui.main_window",
    "desktop.ui.window_manager",
    "desktop.system.startup_manager",
    "main",
)


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _imported_modules(tree: ast.Module) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.append((node.module, node.lineno))
    return found


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def test_startup_path_files_exist() -> None:
    names = {_relative(path) for path in STARTUP_PATH_FILES}

    assert {
        "main.py",
        "desktop/system/startup_manager.py",
        "desktop/ui/theme_manager.py",
        "desktop/ui/window_manager.py",
        "desktop/ui/main_window.py",
    } <= names


# M1-T-UI-013 (M1-FR-004)


@pytest.mark.parametrize("path", STARTUP_PATH_FILES, ids=_relative)
def test_no_splash_in_the_startup_path(path: Path) -> None:
    tree = _tree(path)
    offending = [
        node.lineno
        for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and "splash" in node.id.lower())
        or (isinstance(node, ast.Attribute) and "splash" in node.attr.lower())
        or (isinstance(node, ast.alias) and "splash" in node.name.lower())
        or (isinstance(node, ast.ImportFrom) and "splash" in (node.module or "").lower())
        or (isinstance(node, ast.Constant) and isinstance(node.value, str)
            and "show_splash" in node.value)
    ]
    assert offending == [], f"{_relative(path)}: splash reference at lines {offending}"
    assert "splash" not in path.stem.lower()


def test_no_splash_module_exists() -> None:
    splash_files = [
        _relative(path)
        for folder in ("desktop", "shared")
        for path in (REPO_ROOT / folder).rglob("*.py")
        if "splash" in path.name.lower()
    ]
    assert splash_files == []


# M1-T-BND-002 (M1-FR-005)


def test_excluded_folders_hold_only_empty_package_markers() -> None:
    # M11 (PR-003): EXCLUDED_FOLDERS is empty; the check stays for any folder added later.
    for folder in EXCLUDED_FOLDERS:
        root = REPO_ROOT / folder
        files = [path for path in root.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
        assert files, f"{folder} has no package marker"
        assert all(path.name == "__init__.py" for path in files), [_relative(p) for p in files]
        assert all(path.read_bytes().strip() == b"" for path in files)


# M1-T-BND-003 (M1-FR-005), criteria C-1 to C-6 per file.
# M3 narrows C-5: EREN's one stop cleanup (ADR-011 D15 rule 8) is registered in StartupManager.


def _is_eren_stop_cleanup(where: str, node: ast.Call) -> bool:
    if where != "desktop/system/startup_manager.py" or len(node.args) != 1:
        return False
    argument = node.args[0]
    return (
        isinstance(argument, ast.Attribute)
        and argument.attr == "stop"
        and isinstance(argument.value, ast.Attribute)
        and argument.value.attr == "_assistant"
    )


def test_exactly_one_cleanup_is_registered_and_it_is_erens_stop() -> None:
    calls = [
        (_relative(path), node)
        for path in STARTUP_PATH_FILES
        for node in ast.walk(_tree(path))
        if isinstance(node, ast.Call) and _call_name(node) == "register_cleanup"
    ]

    assert len(calls) == 1
    assert _is_eren_stop_cleanup(*calls[0])


@pytest.mark.parametrize("path", STARTUP_PATH_FILES, ids=_relative)
def test_startup_path_ast_criteria(path: Path) -> None:
    tree = _tree(path)
    where = _relative(path)
    findings: list[str] = []

    for module, line in _imported_modules(tree):
        root = module.split(".")[0]
        # M3: desktop may import EREN only through the facade package eren.core (ADR-011 D5; V-2).
        if root == "integrations" or (root == "eren" and not module.startswith("eren.core.")):
            findings.append(f"C-1 {where}:{line} imports {module}")
        if root == "importlib":
            findings.append(f"C-3 {where}:{line} imports {module}")
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level > 0:
            findings.append(f"C-2 {where}:{node.lineno} relative import")
        if isinstance(node, ast.Call):
            name = _call_name(node)
            if isinstance(node.func, ast.Name) and name == "__import__":
                findings.append(f"C-3 {where}:{node.lineno} __import__ call")
            if isinstance(node.func, ast.Attribute) and name == "register":
                findings.append(f"C-4 {where}:{node.lineno} service registration")
            if isinstance(node.func, ast.Attribute) and name == "register_cleanup" and not _is_eren_stop_cleanup(
                where, node,
            ):
                findings.append(f"C-5 {where}:{node.lineno} cleanup registration")
            if name in {"ServiceContainer", "Runtime"}:
                findings.append(f"C-6 {where}:{node.lineno} constructs {name}")
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for sub in ast.walk(target):
                    name = sub.id if isinstance(sub, ast.Name) else getattr(sub, "attr", None)
                    if name in {"runtime_members", "_runtime_members"}:
                        findings.append(f"C-7 {where}:{node.lineno} assigns {name}")

    assert findings == []


# M1-T-BND-003, criterion C-7 across all scanned files.


def test_runtime_bootstrap_is_built_once_with_the_context_member_list() -> None:
    calls: list[tuple[str, ast.Call]] = []
    for path in STARTUP_PATH_FILES:
        for node in ast.walk(_tree(path)):
            if isinstance(node, ast.Call) and _call_name(node) == "RuntimeBootstrap":
                calls.append((_relative(path), node))

    assert [where for where, _ in calls] == ["desktop/system/startup_manager.py"]
    members = [keyword.value for keyword in calls[0][1].keywords if keyword.arg == "members"]
    assert len(members) == 1
    value = members[0]
    assert isinstance(value, ast.Call)
    assert isinstance(value.func, ast.Attribute) and value.func.attr == "runtime_members"
    assert value.args == [] and value.keywords == []


def test_startup_path_starts_no_thread_or_process() -> None:
    forbidden = {"threading", "multiprocessing", "subprocess", "concurrent", "asyncio"}
    findings = [
        f"{_relative(path)}:{line} {module}"
        for path in STARTUP_PATH_FILES
        for module, line in _imported_modules(_tree(path))
        if module.split(".")[0] in forbidden
    ]
    for path in STARTUP_PATH_FILES:
        for node in ast.walk(_tree(path)):
            if isinstance(node, (ast.Name, ast.Attribute, ast.alias)):
                name = getattr(node, "id", None) or getattr(node, "attr", None) or node.name
                if name in {"QThread", "QThreadPool", "QProcess", "QTimer"}:
                    findings.append(f"{_relative(path)}:{getattr(node, 'lineno', '?')} {name}")

    assert findings == []


# M1-T-BND-005 (M1-FR-004): the shipped settings file is unchanged.


def test_shipped_settings_are_unchanged() -> None:
    settings = json.loads(
        (REPO_ROOT / "config" / "settings" / "settings.json").read_text(encoding="utf-8"),
    )

    assert settings == {
        "application_name": "KYRON",
        "version": "0.0.2",
        "window": {"title": "KYRON", "width": 1400, "height": 850, "maximize": False},
        "theme": {"name": "Cyberpunk Neon", "mode": "Dark"},
        "startup": {"show_splash": True},
    }


# Import correctness and circular-import prevention.


@pytest.mark.parametrize(
    "order",
    [NEW_MODULES, tuple(reversed(NEW_MODULES))],
    ids=["forward", "reverse"],
)
def test_new_modules_import_cleanly_in_a_fresh_interpreter(order: tuple[str, ...]) -> None:
    script = (
        "import importlib, os, sys\n"
        "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
        f"for name in {list(order)!r}:\n"
        "    importlib.import_module(name)\n"
        # M3: the facade brings in eren.core, eren.brain and eren.conversation only.
        # M4: the facade also brings in eren.execution and eren.planning (missions); M5: eren.files.
        # M6: eren.engines (the Blender executor) and, through it, only the Blender Queue Client.
        # M7: the Godot executor and, through it, only the Godot launcher.
        # M8: the OBS executor and, through it, only the OBS client and its credential reader.
        # M9 (AI-010): eren.ai (the AI service and local Ollama provider) and eren.memory (the Session Cache).
        "allowed = ('eren', 'eren.core', 'eren.brain', 'eren.conversation', 'eren.execution', 'eren.planning', 'eren.files',"
        " 'eren.engines', 'eren.ai', 'eren.memory')\n"
        "eren = [m for m in sys.modules if m == 'eren' or m.startswith('eren.')]\n"
        "assert all(m in allowed or m.startswith(tuple(a + '.' for a in allowed[1:])) for m in eren), eren\n"
        "queue = {'integrations', 'integrations.blender', 'integrations.blender.queue_client',"
        " 'integrations.godot', 'integrations.godot.launcher',"
        " 'integrations.obs', 'integrations.obs.client', 'integrations.obs.credentials',"
        " 'integrations.video_editing', 'integrations.video_editing.premiere_launcher',"  # M11 (PR-003)
        " 'integrations.ollama', 'integrations.ollama.server'}\n"  # AI-011: the owned Ollama server only
        "assert not any((m == 'integrations' or m.startswith('integrations.')) and m not in queue for m in sys.modules)\n"
        "assert 'bpy' not in sys.modules and 'bmesh' not in sys.modules\n"
        "print('ok')\n"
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
    assert result.stdout.strip() == "ok"


@pytest.mark.parametrize("module", NEW_MODULES)
def test_each_new_module_imports_alone(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-B", "-c", f"import {module}"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 0, result.stderr
