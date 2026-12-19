"""SY-004 source limits (AC-22, AC-24, AC-31, AC-32), read with ``ast`` and never executed."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTINUITY = "eren/conversation/continuity.py"
HISTORY = "eren/execution/history.py"
MANAGER = "eren/execution/mission_manager.py"
FACADE = "eren/core/facade.py"


def tree(name: str) -> ast.Module:
    return ast.parse((REPO_ROOT / name).read_text(encoding="utf-8"))


def imports(name: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree(name)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def attributes(node: ast.AST) -> set[str]:
    return {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}


def strings(name: str) -> set[str]:
    """Return every string in the code, without docstrings."""
    module = tree(name)
    docs = {id(n.body[0].value) for n in ast.walk(module)
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
    return {n.value for n in ast.walk(module) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs}


def log_calls(name: str) -> list[ast.Call]:
    return [n for n in ast.walk(tree(name)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == "_LOGGER"]


def method(name: str, function: str) -> ast.FunctionDef:
    (found,) = [n for n in ast.walk(tree(name)) if isinstance(n, ast.FunctionDef) and n.name == function]
    return found


# -- AC-22 logs ------------------------------------------------------------------------------------


def test_ac22_continuity_logs_error_types_only() -> None:
    calls = log_calls(CONTINUITY)
    assert [ast.unparse(c) for c in calls] == [
        "_LOGGER.warning('Briefing date unreadable (%s); replaced.', type(error).__name__)",
        "_LOGGER.warning('Briefing date not saved: %s.', type(error).__name__)"]


@pytest.mark.parametrize("function", ["start_briefing", "_yesterday", "_answer_summary"])
def test_ac22_the_facade_logs_no_summary_text_or_title(function: str) -> None:
    logged = [a for c in ast.walk(method(FACADE, function)) if isinstance(c, ast.Call)
              and ast.unparse(c.func).startswith("_LOGGER.") for a in [*c.args[1:], *c.keywords]]
    assert {ast.unparse(a) for a in logged} <= {"request_id", "type(error).__name__"}


# -- AC-24 no AI, network, threads, timers, polling or new dependency ------------------------------


def test_ac24_continuity_uses_only_the_standard_library_and_mission_values() -> None:
    used = imports(CONTINUITY)
    assert {m for m in used if m.startswith("eren.")} == {
        "eren.execution.history.HISTORY_LIMIT", "eren.execution.history.HistoryLoadStatus",
        "eren.execution.models.MissionSnapshot", "eren.execution.models.MissionStatus"}
    roots = {m.split(".")[0] for m in used} - {"eren"}
    assert roots <= set(sys.stdlib_module_names)
    assert roots.isdisjoint({"threading", "asyncio", "concurrent", "multiprocessing", "subprocess", "socket", "ssl", "urllib",
                             "http", "sched", "signal", "queue", "time", "webbrowser", "ctypes", "winreg"})
    assert not any(isinstance(n, (ast.While, ast.AsyncFunctionDef)) for n in ast.walk(tree(CONTINUITY)))


def test_ac24_the_facade_still_has_one_thread_and_the_summary_uses_no_ai() -> None:
    calls = [ast.unparse(n.func) for n in ast.walk(tree(FACADE)) if isinstance(n, ast.Call)]
    assert [c for c in calls if c.endswith(("Thread", "Timer"))] == ["threading.Thread"]  # the request worker, as before
    for function in ("start_briefing", "_yesterday", "_mission_record", "_answer_summary"):
        assert attributes(method(FACADE, function)).isdisjoint({"_chat", "_runtime", "_session", "_memory", "_web", "_files"})


# -- AC-31 the status comes from the Mission Manager and is read-only ------------------------------


def test_ac31_the_status_is_assigned_only_before_and_in_start() -> None:
    writers = [f.name for f in ast.walk(tree(MANAGER)) if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
               if isinstance(n, (ast.Assign, ast.AnnAssign))
               and "self._history_load_status" in {ast.unparse(t) for t in (n.targets if isinstance(n, ast.Assign) else [n.target])}]
    assert writers == ["__init__", "start"]
    decorated = [ast.unparse(d) for d in method(MANAGER, "history_load_status").decorator_list]
    assert decorated == ["property"]  # and only one definition, so no setter


def test_ac31_only_the_facade_reads_the_status_and_adds_no_public_method_for_it() -> None:
    readers = [p.relative_to(REPO_ROOT).as_posix() for root in ("eren", "desktop", "integrations", "shared")
               for p in (REPO_ROOT / root).rglob("*.py") if "history_load_status" in attributes(ast.parse(p.read_text(encoding="utf-8")))]
    assert readers == [FACADE]
    using = [f.name for f in ast.walk(tree(FACADE)) if isinstance(f, ast.FunctionDef) and "history_load_status" in attributes(f)]
    assert using == ["_mission_record"]


# -- AC-32 and AC-23 no direct file access, parsing or recovery; read-only calls -------------------


@pytest.mark.parametrize("name", [CONTINUITY, "eren/conversation/daily.py", "eren/conversation/handler.py", FACADE])
def test_ac32_no_mission_file_or_mission_parsing_outside_execution(name: str) -> None:
    assert not any(part in text for text in strings(name) for part in ("missions.json", "kyron-missions", ".corrupt"))
    assert imports(name).isdisjoint({"eren.execution.history._decode", "eren.execution.history.default_store_path",
                                     "eren.execution.mission_manager.interrupt"})


def test_ac32_the_facade_opens_no_file_and_loads_no_history() -> None:
    assert "json" not in imports(FACADE)
    assert attributes(tree(FACADE)).isdisjoint({"read_text", "read_bytes", "open", "load", "save"})


def test_ac23_summaries_only_read_the_mission_manager() -> None:
    reader = method(FACADE, "_mission_record")
    used = {n.attr for n in ast.walk(reader) if isinstance(n, ast.Attribute) and ast.unparse(n.value) == "self._missions"}
    assert used == {"view", "history_load_status"}
    for function in ("start_briefing", "_yesterday", "_answer_summary"):
        assert "_missions" not in attributes(method(FACADE, function))
