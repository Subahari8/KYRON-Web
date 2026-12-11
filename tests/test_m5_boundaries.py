"""M5 boundaries: shared stays standard-library only, file code stays read-only and out of the desktop."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SHARED_NEW = [REPO_ROOT / "shared" / "contracts" / "files.py", REPO_ROOT / "shared" / "storage" / "file_index.py"]
EREN_FILES = sorted((REPO_ROOT / "eren" / "files").rglob("*.py"))


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    found |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    return found


@pytest.mark.parametrize("path", SHARED_NEW, ids=lambda p: p.name)
def test_shared_imports_only_the_standard_library_and_shared(path: Path) -> None:
    roots = {m.split(".")[0] for m in _imports(path)}

    assert all(r in sys.stdlib_module_names or r == "shared" for r in roots), roots


@pytest.mark.parametrize("path", EREN_FILES, ids=lambda p: p.name)
def test_eren_files_imports_no_qt_desktop_or_third_party(path: Path) -> None:
    roots = {m.split(".")[0] for m in _imports(path)}

    assert all(r in sys.stdlib_module_names or r in {"eren", "shared"} for r in roots), roots
    assert {"shutil", "subprocess", "ctypes", "PyQt6", "desktop", "integrations"}.isdisjoint(roots)


def test_no_new_third_party_dependency() -> None:
    requirements = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    dev = (REPO_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")

    for name in ("psutil", "send2trash", "watchdog", "pywin32"):
        assert name not in requirements.lower() and name not in dev.lower()


def test_no_file_watching_anywhere() -> None:
    for path in [*EREN_FILES, *SHARED_NEW, REPO_ROOT / "desktop" / "ui" / "file_search.py"]:
        text = path.read_text(encoding="utf-8")
        assert "QFileSystemWatcher" not in text and "ReadDirectoryChanges" not in text and "watchdog" not in text
