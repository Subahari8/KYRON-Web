"""Web M5-A: the ON/OFF settings and the executor for approved applications, on a stand-in for Windows."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from eren.engines import apps as module
from eren.engines.apps import (APPS, ENGINE, FIRST, AppExecutor, Applications, AppSettings, Condition, SettingsProblem,
                               told)
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from integrations.windows.programs import PROGRAMS, Launch, LaunchResult
from tests.eren.fake_windows import applications, programs


@pytest.fixture
def settings(tmp_path: Path) -> AppSettings:
    """As after the first start: everything is OFF."""
    made = AppSettings(tmp_path / "apps.json")
    made.begin()
    return made


@pytest.fixture
def all_on(settings: AppSettings) -> AppSettings:
    for app in APPS:
        settings.set(app, True)
    return settings


def opening(app: object, what: str = "OPEN") -> Action:
    return Action(ENGINE, what, (("app", app),))  # type: ignore[arg-type]


def test_the_list_for_the_user_is_the_list_of_programs():
    assert list(APPS) and set(APPS) == set(PROGRAMS) and len(APPS) == 15 == len(set(APPS.values()))


# -- settings --------------------------------------------------------------------------------------------


def content(on: object = (), version: object = 2, **more: object) -> bytes:
    apps = {app: app in on for app in APPS} | more  # type: ignore[operator]
    return json.dumps({"format": "kyron-apps", "format_version": version, "apps": apps}).encode()


def test_everything_is_off_at_the_first_start(tmp_path):
    """Owner decision of 2026-12-25."""
    first = AppSettings(tmp_path / "apps.json")
    assert first.look() == (Condition.MISSING, frozenset()) and list(tmp_path.iterdir()) == []
    first.begin()
    condition, on = first.look()
    assert condition is Condition.GOOD and on == frozenset() and first.note(condition) == FIRST
    assert json.loads((tmp_path / "apps.json").read_bytes())["apps"] == dict.fromkeys(APPS, False)


@pytest.mark.parametrize("app", APPS)
def test_one_setting_changes_alone_and_survives_a_restart(settings, tmp_path, app):
    settings.set("steam", True)
    settings.set(app, True)
    again = AppSettings(tmp_path / "apps.json")
    again.begin()  # an existing file is never touched at the start
    assert again.look() == (Condition.GOOD, {app, "steam"}) and again.note(Condition.GOOD) == ""
    again.set(app, False)
    assert AppSettings(tmp_path / "apps.json").look()[1] == {"steam"} - {app}


def test_an_unknown_application_has_no_setting(settings, tmp_path):
    before = (tmp_path / "apps.json").read_bytes()
    with pytest.raises(KeyError):
        settings.set("photoshop", True)
    assert (tmp_path / "apps.json").read_bytes() == before and not settings.is_on("photoshop")


BAD = {
    "empty": b"", "half": content(["vlc"])[:60], "a list": b"[]", "null": b"null", "no text": b"\xff\xfe",
    "other format": content(["vlc"]).replace(b"kyron-apps", b"other"), "a later version": content(["vlc"], 3),
    "version as text": content(["vlc"], "2"), "one more": content(["vlc"], evil=True), "a number": content(vlc=1),
    "a word": content(vlc="true"), "one is missing": content().replace(b'"vlc": false, ', b""),
    "apps as a list": json.dumps({"format": "kyron-apps", "format_version": 2, "apps": list(APPS)}).encode(),
    "no apps": b'{"format": "kyron-apps", "format_version": 2}'}


@pytest.mark.parametrize("name", BAD)
def test_damaged_settings_give_no_permission_and_are_never_written_over(tmp_path, name):
    path = tmp_path / "apps.json"
    path.write_bytes(BAD[name])
    one = AppSettings(path)
    one.begin()
    assert one.look() == (Condition.DAMAGED, frozenset()) and "damaged" in one.note(Condition.DAMAGED)
    for on in (True, False):
        with pytest.raises(SettingsProblem, match="damaged"):
            one.set("vlc", on)
    assert path.read_bytes() == BAD[name]
    one.reset()  # only because the user wants it
    assert one.look() == (Condition.GOOD, frozenset())
    assert (tmp_path / "apps.unusable.json").read_bytes() == BAD[name]


def test_the_settings_of_the_first_test_version_give_no_permission(tmp_path):
    """It had turned everything ON without being asked."""
    path = tmp_path / "apps.json"
    path.write_bytes(content(APPS, 1))
    one = AppSettings(path)
    one.begin()
    assert one.look() == (Condition.OUTDATED, frozenset()) and path.read_bytes() == content(APPS, 1)
    one.reset()
    assert one.look() == (Condition.GOOD, frozenset())


def test_settings_that_disappear_are_not_made_again_by_themselves(settings, tmp_path):
    settings.set("vlc", True)
    (tmp_path / "apps.json").unlink()
    assert settings.look() == (Condition.MISSING, frozenset()) and "disappeared" in settings.note(Condition.MISSING)
    with pytest.raises(SettingsProblem):
        settings.set("steam", True)
    assert not (tmp_path / "apps.json").exists()
    settings.reset()
    assert settings.look() == (Condition.GOOD, frozenset())


def test_settings_that_cannot_be_read_for_a_moment_are_not_lost(settings, tmp_path, monkeypatch):
    """D6 of the audit: one change then turned all the others OFF for good."""
    for app in ("vlc", "steam", "brave"):
        settings.set(app, True)
    before = (tmp_path / "apps.json").read_bytes()

    def locked(_path: Path) -> bytes:
        raise PermissionError(13, "used by another program")
    with monkeypatch.context() as now:
        now.setattr(module.Path, "read_bytes", locked)
        assert settings.look() == (Condition.UNREADABLE, frozenset()) and not settings.is_on("vlc")
        for change in (lambda: settings.set("vlc", False), lambda: settings.set("obs", True), settings.reset, ):
            with pytest.raises(SettingsProblem):
                change()
        settings.begin()
    assert (tmp_path / "apps.json").read_bytes() == before and settings.look()[1] == {"vlc", "steam", "brave"}


def test_good_settings_cannot_be_started_again(settings):
    settings.set("vlc", True)
    with pytest.raises(SettingsProblem):
        settings.reset()
    assert settings.look()[1] == {"vlc"}


def test_a_setting_that_cannot_be_saved_does_not_change(settings, monkeypatch):
    def full(*_: object) -> None:
        raise OSError("disk full")
    monkeypatch.setattr(module, "write_safely", full)
    with pytest.raises(SettingsProblem):
        settings.set("notepad", True)
    assert not settings.is_on("notepad")


def test_a_start_without_a_place_for_the_file_goes_on_with_everything_off(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "write_safely", lambda *_: (_ for _ in ()).throw(OSError("full")))
    one = AppSettings(tmp_path / "apps.json")
    one.begin()
    assert one.look() == (Condition.MISSING, frozenset())


def test_changes_at_the_same_time_all_arrive(settings):
    """Several pages may change different applications in the same moment."""
    together = threading.Barrier(len(APPS))

    def change(app: str) -> None:
        together.wait(5)
        for on in (True, False, True):
            settings.set(app, on)
    threads = [threading.Thread(target=change, args=(app,)) for app in APPS]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    assert settings.look() == (Condition.GOOD, frozenset(APPS))


def test_the_page_sees_the_setting_and_the_presence_apart(tmp_path):
    made, _ = applications(tmp_path / "apps.json", tmp_path / "windows", "notepad", "vlc", on=False)
    made.begin()
    made.set_on("vlc", True)
    view = made.view()
    shown = {one.id: (one.on, one.presence) for one in view.apps}
    assert len(shown) == 15 and (view.usable, view.can_reset, view.note) == (True, False, "")
    assert (shown["notepad"], shown["vlc"], shown["blender"]) == ((False, "installed"), (True, "installed"), (False, "missing"))
    (tmp_path / "apps.json").write_bytes(b"{")
    view = made.view()
    assert not any(one.on for one in view.apps) and (view.usable, view.can_reset) == (False, True)
    assert "damaged" in view.note and "nothing was removed from Windows" in view.note
    assert {one.id for one in view.apps if one.presence == "installed"} == {"notepad", "vlc"}


# -- the executor: the last gate ---------------------------------------------------------------------------


def test_an_application_that_is_on_is_opened(settings, tmp_path):
    made, windows = programs(tmp_path / "windows", "vlc")
    settings.set("vlc", True)
    result = AppExecutor(made, settings).execute(opening("vlc"))
    assert result.completed and result.message == "VLC media player is open." and len(windows.started) == 1


@pytest.mark.parametrize("what", ["OPEN", "OPEN_ANOTHER", "SWITCH"])
def test_an_application_that_is_off_is_never_touched(settings, tmp_path, what):
    made, windows = programs(tmp_path / "windows", "brave")
    windows.open("brave")
    settings.set("steam", True)  # another one is
    result = AppExecutor(made, settings).execute(opening("brave", what))
    assert result.outcome is ActionOutcome.REFUSED and "OFF" in result.message
    assert windows.started == [] and windows.front == 0


@pytest.mark.parametrize("app", [
    "photoshop", "cmd.exe /c del *", r"C:\Windows\System32\cmd.exe", "notepad & calc", "", None, 7, "Notepad"])
def test_nothing_else_can_be_executed(all_on, tmp_path, app):
    """Whatever a model, a file or a saved mission might say."""
    made, windows = programs(tmp_path / "windows", *APPS)
    executor = AppExecutor(made, all_on)
    assert executor.execute(opening(app)).outcome is ActionOutcome.REFUSED
    assert executor.execute(Action(ENGINE, "OPEN", (("path", str(app)), ("name", "x")))).outcome is ActionOutcome.REFUSED
    assert windows.started == []


@pytest.mark.parametrize("what", ["RUN", "CLOSE", "DELETE", "open", "SHELL"])
def test_the_executor_can_only_open_and_switch(all_on, tmp_path, what):
    made, windows = programs(tmp_path / "windows", "notepad")
    registry = ExecutorRegistry()
    registry.add(AppExecutor(made, all_on))
    assert registry.refusal_for(opening("notepad", what)) is not None
    assert AppExecutor(made, all_on).execute(opening("notepad", what)).outcome is ActionOutcome.REFUSED
    assert windows.started == []


@pytest.mark.parametrize("kind", Launch)
def test_every_outcome_is_allowed_and_only_a_window_an_address_or_a_hidden_start_is_a_success(kind):
    result = told("Invented", LaunchResult(kind, 193))
    assert result.is_allowed() and "Invented" in result.message
    assert result.completed is (kind in (Launch.WINDOW, Launch.HANDED_OVER, Launch.HIDDEN))


def test_failures_are_told_apart():
    texts = [told("X", LaunchResult(kind, 193)).message for kind in Launch]
    assert len(set(texts)) == len(texts) and "193" in told("X", LaunchResult(Launch.FAILED, 193)).message
    assert "behind" in told("X", LaunchResult(Launch.WINDOW, in_front=False)).message


@pytest.mark.parametrize("app", ["vlc", "obs", "blender", "openshot", "taskmanager"])
def test_the_executor_starts_nothing_a_second_time(all_on, tmp_path, app):
    """The last look: it may have been opened after EREN looked."""
    made, windows = programs(tmp_path / "windows", app)
    executor = AppExecutor(made, all_on)
    windows.background.append(windows.install(app))
    assert "second time" in executor.execute(opening(app)).message
    windows.background.clear()
    windows.nameless = {Path(PROGRAMS[app].places[0][1]).name}
    assert "does not tell me which one" in executor.execute(opening(app)).message
    windows.nameless.clear()
    windows.open(app)
    result = executor.execute(opening(app))
    assert result.outcome is ActionOutcome.REFUSED and windows.started == []


@pytest.mark.parametrize("app", ["brave", "vscode", "steam", "epic", "ndm"])
def test_a_program_that_is_single_by_itself_only_shows_itself_again(all_on, tmp_path, app):
    made, windows = programs(tmp_path / "windows", app)
    windows.background.append(windows.install(app))
    assert AppExecutor(made, all_on).execute(opening(app)).completed and len(windows.started) == 1


def test_an_address_goes_only_to_brave_that_is_on(tmp_path):
    made, windows = applications(tmp_path / "apps.json", tmp_path / "windows", "brave", on=False)
    made.begin()
    assert "OFF" in made.open_address("https://www.google.com").message
    made.set_on("brave", True)
    for bad in ("http://www.google.com", "C:/x.exe", "https://127.0.0.1", "https://user@www.google.com", "", "--no-sandbox"):
        assert made.open_address(bad).outcome is ActionOutcome.REFUSED
    assert windows.started == [] and made.open_address("https://www.google.com").completed


def test_the_core_gets_no_launcher(tmp_path):
    """D3 of the audit: nothing public that ``Applications`` has or returns comes from the integrations."""
    made, _ = applications(tmp_path / "apps.json", tmp_path / "windows", "vlc")
    public = [getattr(made, name) for name in dir(Applications) if not name.startswith("_")]
    answers = [made.view(), made.now("vlc"), made.obstacle("vlc"), made.open_address(""), made.next_stop(), made.executor]
    assert not [one for one in (*public, *answers) if type(one).__module__.startswith("integrations")]
    assert not [name for name in dir(made.executor) if not name.startswith("_") and type(
        getattr(made.executor, name)).__module__.startswith("integrations")]


def test_a_switch_that_windows_refuses_is_no_success(all_on, tmp_path):
    made, windows = programs(tmp_path / "windows")
    windows.open("vlc")
    executor = AppExecutor(made, all_on)
    assert executor.execute(opening("vlc", "SWITCH")).message == "VLC media player is in front now."
    windows.may_come_to_front, windows.front = False, 0
    result = executor.execute(opening("vlc", "SWITCH"))
    assert result.outcome is ActionOutcome.FAILED and result.is_allowed() and "taskbar" in result.message
