"""Runtime boundary and error-model tests (FR-015, FR-024, E-1; T-016, T-042)."""

from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

import pytest

import desktop.system.runtime.exceptions as runtime_exceptions
from desktop.system.runtime.exceptions import (
    RuntimeDependencyError,
    RuntimeFoundationError,
    RuntimeLifecycleError,
    RuntimeStopError,
)
from desktop.system.runtime.interfaces import RuntimeMember

RUNTIME_PACKAGE = Path(__file__).resolve().parents[4] / "desktop" / "system" / "runtime"


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def _runtime_sources() -> list[Path]:
    sources = sorted(RUNTIME_PACKAGE.rglob("*.py"))
    assert sources, "desktop/system/runtime has no source files"
    return sources


@pytest.mark.parametrize("path", _runtime_sources(), ids=lambda path: path.name)
def test_runtime_imports_only_the_standard_library_and_itself(path: Path) -> None:
    for module in _imported_modules(path):
        top = module.split(".")[0]
        allowed = module.startswith("desktop.system.runtime") or top in sys.stdlib_module_names
        assert allowed, f"{path.name} imports {module}"
        assert top != "PyQt6"
        assert module != "desktop.system.application_context"


def test_error_hierarchy() -> None:
    for error in (RuntimeLifecycleError, RuntimeDependencyError, RuntimeStopError):
        assert issubclass(error, RuntimeFoundationError)
        assert error.__module__ == "desktop.system.runtime.exceptions"


def test_no_class_named_runtime_error_is_defined() -> None:
    for path in _runtime_sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        class_names = {
            node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
        }
        assert "RuntimeError" not in class_names, path.name
    defined = {
        name
        for name, value in inspect.getmembers(runtime_exceptions, inspect.isclass)
        if value.__module__ == runtime_exceptions.__name__
    }
    assert "RuntimeError" not in defined


def test_stop_error_carries_cleanup_errors() -> None:
    first = ValueError("one")
    second = KeyError("two")

    error = RuntimeStopError([first, second])

    assert error.cleanup_errors == (first, second)


def test_member_interface_is_synchronous_initialize_and_shutdown() -> None:
    class Member:
        def initialize(self) -> None:
            pass

        def shutdown(self) -> None:
            pass

    class NotAMember:
        def initialize(self) -> None:
            pass

    assert isinstance(Member(), RuntimeMember)
    assert not isinstance(NotAMember(), RuntimeMember)
