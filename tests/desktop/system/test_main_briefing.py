"""SY-004: ``main.py`` reports every first-instance start, and nothing else does (AC-4 to AC-6)."""

from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import main as main_module
from desktop.system.single_instance import SingleInstance
from desktop.system.startup_manager import StartupManager
from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.continuity import BriefingDateStore
from eren.conversation.handler import RequestHandler
from eren.core.facade import ErenFacade
from tests.desktop.system.startup_support import FakeApp, make_context
from tests.desktop.system.test_application_bootstrap import _patch_main

REPO_ROOT = Path(__file__).resolve().parents[3]
IST = timezone(timedelta(hours=5, minutes=30))
STARTS = [["main.py"], ["main.py", "--at-login"]]


def record_briefings(monkeypatch: pytest.MonkeyPatch, order: list[str]) -> None:
    monkeypatch.setattr(main_module.StartupManager, "show_briefing", lambda self: order.append("briefing"), raising=False)


@pytest.mark.parametrize("arguments", STARTS, ids=["manual", "at-login"])
def test_ac4_ac5_every_first_instance_start_is_reported_once_after_startup(monkeypatch, tmp_path, arguments) -> None:
    recorded, app = _patch_main(monkeypatch, tmp_path)
    record_briefings(monkeypatch, recorded.order)
    assert main_module.main(arguments) == 0
    assert recorded.order == ["QApplication", "ApplicationContext", "StartupManager", "start", "briefing"]
    assert app.exec_calls == 1


def test_a_failed_start_is_not_reported(monkeypatch, tmp_path) -> None:
    recorded, _ = _patch_main(monkeypatch, tmp_path, fail_startup=True)
    record_briefings(monkeypatch, recorded.order)
    assert main_module.main(["main.py"]) == 1 and "briefing" not in recorded.order


@pytest.mark.parametrize("arguments", STARTS, ids=["manual", "at-login"])
def test_ac6_a_second_start_is_not_reported(monkeypatch, tmp_path, arguments) -> None:
    running = SingleInstance()
    try:
        assert running.acquire()
        monkeypatch.setattr(SingleInstance, "ask_running_to_show", lambda self: True)
        recorded, _ = _patch_main(monkeypatch, tmp_path)
        record_briefings(monkeypatch, recorded.order)
        assert main_module.main(arguments) == 0 and recorded.order == ["QApplication"]
    finally:
        running.release()


class Window:
    """Stands in for the window manager; keeps the briefings it is asked to show."""

    def __init__(self, shown: list[str]) -> None:
        self.show_briefing = shown.append


@pytest.mark.parametrize("first, second", [STARTS, STARTS[::-1]], ids=["manual-then-login", "login-then-manual"])
def test_ac4_ac5_the_once_a_day_rule_is_the_same_for_both_kinds_of_start(monkeypatch, tmp_path, first, second) -> None:
    """main.py, the real show_briefing and the real facade, with only the composition around them replaced."""
    shown: list[str] = []
    today = [datetime(2026, 12, 19, 8, 0, tzinfo=IST)]

    def start(arguments: list[str]) -> None:
        facade = ErenFacade(RequestHandler(Brain(KnowledgeBase())), briefings=BriefingDateStore(tmp_path / "briefing.json"),
                            clock=lambda: today[0], local_zone=IST)
        _patch_main(monkeypatch, tmp_path)

        def build(context: object) -> StartupManager:
            manager = StartupManager(make_context(tmp_path, FakeApp()), window_manager=Window(shown), assistant=facade)
            monkeypatch.setattr(manager, "start", facade.start)
            return manager

        monkeypatch.setattr(main_module, "StartupManager", build)
        try:
            assert main_module.main(arguments) == 0
        finally:
            facade.stop()

    start(first)
    start(second)
    assert len(shown) == 1 and shown[0].startswith("Good morning. KYRON is ready.")
    today[0] += timedelta(days=1)
    start(second)
    assert len(shown) == 2


def test_ac6_nothing_but_main_reports_a_start() -> None:
    """Showing, hiding, sleep and wake have no path to a briefing."""
    callers = {}
    for path in [REPO_ROOT / "main.py", *(REPO_ROOT / "desktop").rglob("*.py"), *(REPO_ROOT / "eren").rglob("*.py")]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        used = sorted(n.attr for n in ast.walk(tree)
                      if isinstance(n, ast.Attribute) and n.attr in ("show_briefing", "start_briefing"))
        if used:
            callers[path.relative_to(REPO_ROOT).as_posix()] = used
    assert callers.pop("main.py") == ["show_briefing"]
    assert callers.pop("desktop/system/startup_manager.py") == ["show_briefing", "start_briefing"]
    assert list(callers) == ["desktop/ui/window_manager.py"]  # only passes the text on to the window
