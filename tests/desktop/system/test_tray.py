"""SY-003 (M14): tray, hide, resume, rest, exit, briefing (FR-ST-01 to -06, -09, -11 to -14, -17; T-01 to T-04, T-07, T-09 to T-11, T-14, T-16).

A fake icon stands in for the tray; windows use Qt's offscreen platform.
"""

from __future__ import annotations

import ast
import json
import logging
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

import main as main_module
from desktop.system import tray as tray_module
from desktop.system.launch_at_login import LoginState
from desktop.system.startup_manager import StartupManager
from desktop.system.tray import (
    EXPLANATION, LOGIN_OTHER, LOGIN_SWITCHED_OFF, LOGIN_UNKNOWN, MISSION_QUESTION, TrayController,
)
from desktop.ui.main_window import REST_REFUSED
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.unified_input import InputState
from desktop.ui.window_manager import WindowManager
from eren.conversation.daily import PLAN_ANSWER, REST_ANSWER
from eren.conversation.handler import RequestHandler
from eren.core.facade import ErenFacade
from tests.desktop.system.startup_support import FakeApp, FakeSignal, RecordingTheme, RecordingWindows, make_context
from tests.desktop.system.test_application_bootstrap import _patch_main
from tests.desktop.ui.test_conversation import BRAIN, type_and_send
from tests.desktop.ui.test_eren_integration import _wait_for
from tests.desktop.ui.test_window_manager import _config
from tests.qt_app import APPLICATION

REPO_ROOT = Path(__file__).resolve().parents[3]


class FakeIcon:
    made: list[FakeIcon] = []

    def __init__(self, icon: object, menu: object, tooltip: str, on_click) -> None:
        self.icon, self.menu, self.tooltip, self.click = icon, menu, tooltip, on_click
        self.visible, self.messages = False, []
        FakeIcon.made.append(self)

    def show(self) -> None:
        self.visible = True

    def hide(self) -> None:
        self.visible = False

    def explain(self, text: str) -> None:
        self.messages.append(text)


class FakeLogin:
    def __init__(self) -> None:
        self.current, self.calls, self.after_on = LoginState.OFF, [], LoginState.ON

    def state(self) -> LoginState:
        return self.current

    def switch_on(self) -> LoginState:
        self.calls.append("on")
        self.current = self.after_on
        return self.current

    def switch_off(self) -> LoginState:
        self.calls.append("off")
        self.current = LoginState.OFF
        return self.current


class Setup:
    def __init__(self, tmp_path: Path, *, missions: object = None) -> None:
        self.windows = WindowManager()
        self.windows.create_main_window(_config(tmp_path), ThemeManager())
        self.login, self.told, self.asked, self.answer, self.quits = FakeLogin(), [], [], True, 0
        self.about_to_quit, self.active = FakeSignal(), missions
        assistant = SimpleNamespace(missions=lambda: SimpleNamespace(active=self.active))
        self.tray = TrayController(self.windows, assistant, self.about_to_quit, login=self.login, icon_type=FakeIcon,
                                   ask=self.ask, tell=self.told.append, quit_application=self.quit)

    def ask(self, text: str) -> bool:
        self.asked.append(text)
        return self.answer

    def quit(self) -> None:
        self.quits += 1
        self.about_to_quit.emit()

    @property
    def icon(self) -> FakeIcon:
        return FakeIcon.made[-1]

    def action(self, text: str):
        return next(a for a in self.icon.menu.actions() if a.text() == text)


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Setup]:
    monkeypatch.setattr(tray_module, "tray_available", lambda: True)
    FakeIcon.made.clear()
    made = Setup(tmp_path)
    assert made.tray.start()
    yield made
    made.about_to_quit.emit()
    made.windows.window.close()
    QApplication.setQuitOnLastWindowClosed(True)
    APPLICATION.processEvents()


# -- T-01 icon and menu ---------------------------------------------------------------------------


def test_t01_icon_tooltip_and_exact_menu(setup: Setup) -> None:
    assert setup.icon.visible and setup.icon.tooltip == "KYRON" and not setup.icon.icon.isNull()
    assert [a.text() for a in setup.icon.menu.actions()] == ["Open KYRON", "Start with Windows", "Exit KYRON"]
    assert [a.isCheckable() for a in setup.icon.menu.actions()] == [False, True, False]
    assert not QApplication.quitOnLastWindowClosed()


def test_t01_without_a_tray_everything_stays_as_today(tmp_path: Path) -> None:
    FakeIcon.made.clear()
    made = Setup(tmp_path)
    assert not made.tray.start() and FakeIcon.made == [] and QApplication.quitOnLastWindowClosed()
    assert not made.tray.rest()
    made.windows.window.close()
    assert not made.windows.window.isVisible()


# -- T-02, T-16 hide, explanation, resume ---------------------------------------------------------


def test_t02_t16_close_hides_and_explains_once_ever(setup: Setup, isolated_local_app_data: Path) -> None:
    window = setup.windows.window
    window.close()
    assert not window.isVisible() and setup.icon.visible and setup.quits == 0
    assert setup.icon.messages == [EXPLANATION] == ["KYRON is still running here. Use Exit KYRON to close it."]
    setup.icon.click()
    window.close()
    assert setup.icon.messages == [EXPLANATION]
    assert json.loads((isolated_local_app_data / "KYRON" / "tray.json").read_text(encoding="utf-8")) == {"explained": True}


def test_t02_t16_no_explanation_on_a_later_start_once_explained(setup: Setup, isolated_local_app_data: Path) -> None:
    marker = isolated_local_app_data / "KYRON" / "tray.json"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"explained": True}), encoding="utf-8")  # left by an earlier start
    setup.windows.window.close()
    assert not setup.windows.window.isVisible() and setup.icon.messages == []


def test_t16_rest_first_also_explains_only_once_and_survives_a_write_error(setup: Setup, isolated_local_app_data: Path) -> None:
    (isolated_local_app_data / "KYRON").write_bytes(b"not a folder")
    assert setup.tray.rest()
    setup.icon.click()
    assert setup.tray.rest()
    assert setup.icon.messages == [EXPLANATION]


def test_t02_resume_from_hidden_and_minimized(setup: Setup) -> None:
    window = setup.windows.window
    window.close()
    setup.action("Open KYRON").trigger()
    assert window.isVisible()
    window.showMinimized()
    setup.icon.click()
    assert window.isVisible() and not window.windowState() & Qt.WindowState.WindowMinimized


def test_t02_fifty_rounds_keep_one_window_one_icon_and_the_conversation(setup: Setup) -> None:
    window = setup.windows.window
    setup.windows.show_briefing("Good morning.")
    for _ in range(50):
        assert setup.tray.rest() and not window.isVisible()
        setup.icon.click()
        assert window.isVisible()
    assert setup.windows.window is window and len(FakeIcon.made) == 1


# -- T-03, T-04 exit and Windows shutdown ---------------------------------------------------------


def test_t03_exit_without_a_mission_quits_once_without_a_question(setup: Setup) -> None:
    setup.action("Exit KYRON").trigger()
    assert setup.quits == 1 and setup.asked == [] and not setup.icon.visible


def test_t03_exit_with_a_mission_asks_and_no_changes_nothing(setup: Setup) -> None:
    setup.active, setup.answer = object(), False
    setup.action("Exit KYRON").trigger()
    assert setup.asked == [MISSION_QUESTION] == ["A mission is still running. Exit anyway?"]
    assert setup.quits == 0 and setup.icon.visible and setup.windows.window.isVisible()
    setup.windows.window.close()
    assert setup.icon.visible and not setup.windows.window.isVisible()  # X still only hides
    setup.answer = True
    setup.action("Exit KYRON").trigger()
    assert setup.quits == 1


@pytest.mark.parametrize("state", ["open", "hidden", "minimized"])
def test_t04_windows_shutdown_is_never_blocked(setup: Setup, state: str) -> None:
    window = setup.windows.window
    setup.active = object()
    if state == "hidden":
        window.close()
        setup.icon.messages.clear()
    elif state == "minimized":
        window.showMinimized()
    setup.about_to_quit.emit()  # Windows ends the session: the quit signal comes first
    assert window.close() and not window.isVisible()  # accepted, not turned into hiding
    assert setup.asked == [] and setup.icon.messages == [] and not setup.icon.visible


def test_t03_t04_the_real_shutdown_sequence_runs_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tray_module, "tray_available", lambda: True)
    app, calls = FakeApp(), []
    context = make_context(tmp_path, app)
    windows = WindowManager()
    manager = StartupManager(context, theme_manager=ThemeManager(context.config_manager), window_manager=windows,
                             tray_factory=lambda *a: TrayController(*a, login=FakeLogin(), icon_type=FakeIcon,
                                                                    quit_application=app.aboutToQuit.emit))
    original = context.log_manager.shutdown
    monkeypatch.setattr(context.log_manager, "shutdown", lambda: (calls.append("logs"), original()))
    try:
        manager.start()
        windows.window.close()
        FakeIcon.made[-1].menu.actions()[2].trigger()
        app.aboutToQuit.emit()
        assert calls == ["logs"] and context.shutdown_manager.recorded_errors == ()
        assert manager.assistant.status().state.value == "stopped"
    finally:
        context.shutdown_manager.shutdown()
        QApplication.setQuitOnLastWindowClosed(True)


# -- start-up entry in the menu -------------------------------------------------------------------


def test_menu_shows_the_true_state_each_time_it_opens(setup: Setup) -> None:
    entry = setup.action("Start with Windows")
    for state, checked in ((LoginState.ON, True), (LoginState.OFF, False), (LoginState.OTHER, False),
                           (LoginState.SWITCHED_OFF_IN_WINDOWS, False), (LoginState.UNKNOWN, False)):
        setup.login.current = state
        setup.icon.menu.aboutToShow.emit()
        assert entry.isChecked() is checked
    assert setup.login.calls == [] and setup.told == []  # looking changes nothing


def test_menu_switches_on_and_off_and_explains_problems(setup: Setup) -> None:
    entry = setup.action("Start with Windows")
    entry.trigger()
    assert setup.login.calls == ["on"] and entry.isChecked() and setup.told == []
    entry.trigger()
    assert setup.login.calls == ["on", "off"] and not entry.isChecked()
    for state, text in ((LoginState.SWITCHED_OFF_IN_WINDOWS, LOGIN_SWITCHED_OFF), (LoginState.UNKNOWN, LOGIN_UNKNOWN),
                        (LoginState.OTHER, LOGIN_OTHER)):
        setup.login.current, setup.login.after_on = LoginState.OFF, state
        entry.trigger()
        assert setup.told[-1] == text and not entry.isChecked()
    assert LOGIN_SWITCHED_OFF == "Start-up is switched off in Task Manager."


# -- T-07, T-11, T-14 start, briefing and rest through the real shell -----------------------------


@pytest.fixture
def shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    monkeypatch.setattr(tray_module, "tray_available", lambda: True)
    app, facade = FakeApp(), ErenFacade(RequestHandler(BRAIN))
    context, windows = make_context(tmp_path, app), WindowManager(facade)
    manager = StartupManager(context, theme_manager=ThemeManager(context.config_manager), window_manager=windows,
                             assistant=facade, tray_factory=lambda *a: TrayController(*a, login=FakeLogin(), icon_type=FakeIcon))
    manager.start()
    shell_window = windows.window.centralWidget()
    yield SimpleNamespace(manager=manager, windows=windows, facade=facade, shell=shell_window, app=app)
    app.aboutToQuit.emit()
    windows.window.close()
    QApplication.setQuitOnLastWindowClosed(True)


def test_t07_t11_visible_start_and_one_briefing(shell: SimpleNamespace) -> None:
    assert shell.windows.window.isVisible() and shell.shell.conversation.entries() == []  # started by hand: none
    shell.manager.show_briefing(datetime(2026, 12, 18, 8, 0))
    text = "Good morning. KYRON is ready. What are your plans for today?"
    assert shell.windows.window.isVisible() and shell.shell.conversation.entries() == [("EREN", text)]
    shell.windows.window.close()
    shell.manager.show_window()
    assert shell.shell.conversation.entries() == [("EREN", text)]


def test_t11_no_briefing_when_eren_did_not_start(shell: SimpleNamespace) -> None:
    shell.facade.stop()
    shell.manager.show_briefing(datetime(2026, 12, 18, 8, 0))
    assert shell.shell.conversation.entries() == []


def test_t12_plan_answer_appears_in_the_conversation(shell: SimpleNamespace) -> None:
    shell.manager.show_briefing(datetime(2026, 12, 18, 8, 0))
    type_and_send(shell.shell, "I plan to run my Godot project tonight")
    assert _wait_for(lambda: len(shell.shell.conversation.entries()) == 3)
    assert shell.shell.conversation.entries()[1:] == [("You", "I plan to run my Godot project tonight"), ("EREN", PLAN_ANSWER)]
    assert shell.facade.missions().active is None


def test_t14_you_can_rest_hides_the_window(shell: SimpleNamespace) -> None:
    type_and_send(shell.shell, "You can rest.")
    assert _wait_for(lambda: not shell.windows.window.isVisible())
    assert shell.shell.unified_input.feedback.text() == REST_ANSWER and FakeIcon.made[-1].visible
    shell.manager.show_window()
    assert shell.windows.window.isVisible() and shell.shell.conversation.entries() == []


def test_t14_rest_without_a_tray_is_refused(tmp_path: Path) -> None:
    facade = ErenFacade(RequestHandler(BRAIN))
    facade.start()
    windows = WindowManager(facade)
    windows.create_main_window(_config(tmp_path), ThemeManager())
    try:
        page = windows.window.centralWidget()
        type_and_send(page, "you can rest")
        assert _wait_for(lambda: page.unified_input.state() is InputState.UNSUPPORTED)
        assert page.unified_input.feedback.text() == REST_REFUSED and windows.window.isVisible()
    finally:
        facade.stop()
        windows.window.close()


@pytest.mark.parametrize("arguments, briefings", [(["main.py"], 1), (["main.py", "--at-login"], 1)])
def test_t07_only_a_windows_start_asks_for_the_briefing(monkeypatch, tmp_path, arguments: list[str], briefings: int) -> None:
    _patch_main(monkeypatch, tmp_path)
    calls: list[str] = []
    monkeypatch.setattr(main_module.StartupManager, "show_briefing", lambda self: calls.append("briefing"), raising=False)
    assert main_module.main(arguments) == 0 and len(calls) == briefings


# -- T-09, T-10, T-16 limits ----------------------------------------------------------------------

NEW_FILES = {name: REPO_ROOT / "desktop" / "system" / f"{name}.py" for name in ("tray", "launch_at_login", "single_instance")}


def _names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = {getattr(n, "id", None) or getattr(n, "attr", None) for n in ast.walk(tree)}
    found |= {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    found |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    return {name for name in found if name}


def test_t09_source_limits() -> None:
    forbidden = {"threading", "subprocess", "socket", "urllib", "http", "requests", "_exit", "system", "popen", "startfile",
                 "QThread", "QProcess", "QTcpServer", "startTimer", "setInterval", "eren", "integrations"}
    for name, path in NEW_FILES.items():
        names = _names(path)
        assert not names & (forbidden - ({"eren"} if name == "tray" else set())), name
        assert ("winreg" in names) is (name == "launch_at_login")
        assert bool({"QLocalServer", "QLocalSocket"} & names) is (name == "single_instance")
        assert ("QTimer" in names) is (name == "single_instance")  # only the one-shot message limit
    assert "setSingleShot" in _names(NEW_FILES["single_instance"])
    everything = [p for folder in ("desktop", "eren", "integrations", "shared") for p in (REPO_ROOT / folder).rglob("*.py")]
    # since Web SY-3 (Owner decision of 2026-12-27) the second one: it writes only whether a startup entry of the user is on, see tests/integrations/test_windows_computer.py
    # since Web SY-6 the third one: it only reads what this computer is, see tests/integrations/test_windows_details.py
    assert [p.relative_to(REPO_ROOT).as_posix() for p in everything if "winreg" in _names(p)] == ["desktop/system/launch_at_login.py", "integrations/windows/computer.py", "integrations/windows/details.py"]
    assert [p.name for p in everything if "QLocalServer" in _names(p)] == ["single_instance.py"]


def test_t16_the_tray_message_call_exists_in_one_place() -> None:
    uses = [(p.name, p.read_text(encoding="utf-8").count("showMessage(")) for folder in ("desktop", "eren", "integrations", "shared")
            for p in (REPO_ROOT / folder).rglob("*.py") if "showMessage(" in p.read_text(encoding="utf-8")]
    assert uses == [("tray.py", 1)]


def test_t10_a_tray_error_does_not_stop_kyron(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    context = make_context(tmp_path, FakeApp(), logger_name="")

    def broken(*args: object) -> None:
        raise RuntimeError("C:\\secret path")

    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None), window_manager=RecordingWindows([]),
                             assistant=ErenFacade(RequestHandler(BRAIN)), tray_factory=broken)
    try:
        manager.start()
        assert context.startup_status().started and manager.assistant.status().state.value == "idle"
        assert "Tray not available: RuntimeError." in caplog.text and "secret" not in caplog.text
    finally:
        context.shutdown_manager.shutdown()
