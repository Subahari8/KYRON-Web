"""Web M5-B1: which windows count, which one it is, and what happens to it. On a stand-in; no real window is touched."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from integrations.windows import desk as module
from integrations.windows.desk import Did, WindowsDesk
from tests.eren.fake_desk import desk

REPO_ROOT = Path(__file__).resolve().parents[2]
ACTIONS = ("minimise", "maximise", "restore", "switch", "close")


def never() -> bool:
    return False


def do(made, window, what: str, stopped=never) -> Did:
    identity = window.facts.identity
    if what == "close":
        return made.close(identity, window.facts.title, stopped)
    return getattr(made, what)(identity, stopped)


# -- which windows count -----------------------------------------------------------------------------------------


def test_visible_minimised_and_several_windows_are_found_in_the_order_of_use(tmp_path):
    made, windows = desk(tmp_path)
    first = windows.add(title="one", minimised=True, size=(160, 28))
    second = windows.add("notepad", "two")
    third = windows.add("notepad", "three")
    assert [facts.title for facts in made.open()] == ["three", "two", "one"]
    windows.user_works_in(second)
    assert made.in_front().title == "two" and first.facts.identity != third.facts.identity


@pytest.mark.parametrize("name, facts", {
    "the desktop": {"program": r"C:\Windows\explorer.exe", "kind": "Progman"},
    "the taskbar": {"program": r"C:\Windows\explorer.exe", "kind": "Shell_TrayWnd"},
    "another surface of Explorer": {"program": r"C:\Windows\explorer.exe", "kind": "Anything"},
    "start and search": {"kind": "Windows.UI.Core.CoreWindow"},
    "a prompt for rights": {"program": r"C:\Windows\System32\consent.exe"},
    "a prompt for a password": {"program": r"C:\Windows\System32\CredentialUIBroker.exe", "kind": "Credential Dialog Xaml Host"},
    "the lock screen": {"program": r"C:\Windows\SystemApps\LockApp.exe"},
    "the sign-in screen": {"program": r"C:\Windows\System32\LogonUI.exe"},
    "a security question": {"program": r"C:\Windows\System32\smartscreen.exe"},
    "a helper window": {"tool": True, "size": (16, 16)},
    "a tiny window": {"size": (16, 16)},
    "a window that belongs to another": {"owned": True},
    "a message box": {"kind": "#32770", "can_minimise": False},
    "a sleeping Store application": {"cloaked": True},
    "a window without a title": {"title": "  "}}.items())
def test_what_no_user_would_call_an_open_window_is_neither_offered_nor_touched(tmp_path, name, facts):
    made, windows = desk(tmp_path)
    window = windows.add(**facts)
    assert made.open() == [] and made.in_front() is None and made.again(window.facts.identity) is None
    for what in ACTIONS:
        assert do(made, window, what) is Did.PROTECTED, what
    assert windows.asked == []


def test_a_folder_window_and_a_dialog_that_is_a_program_do_count(tmp_path):
    made, windows = desk(tmp_path)
    windows.add("explorer", "Pictures")
    windows.add(title="An old tool", kind="#32770")
    windows.add(title="A palette", owned=True, in_taskbar=True)
    assert len(made.open()) == 3


def test_kyrons_own_console_is_never_offered_or_touched(tmp_path):
    made, windows = desk(tmp_path)
    own = windows.add(title="KYRON", program=r"C:\Program Files\WindowsApps\WindowsTerminal.exe",
                      kind="CASCADIA_HOSTING_WINDOW_CLASS")
    other = windows.add(title="PowerShell", program=r"C:\Windows\System32\conhost.exe", kind="ConsoleWindowClass")
    windows.consoles = (frozenset({own.facts.identity.window}), True)
    assert [facts.title for facts in made.open()] == ["PowerShell"]
    assert all(do(made, own, what) is Did.PROTECTED for what in ACTIONS) and windows.asked == []
    windows.consoles = (frozenset(), False)  # it is not certain which one is KYRON's: then none is touched
    assert made.open() == [] and do(made, other, "close") is Did.PROTECTED


def test_the_approved_application_is_known_by_its_exact_file(tmp_path):
    made, windows = desk(tmp_path)
    right, wrong, store = windows.add("vlc"), windows.add(program=r"C:\Elsewhere\vlc.exe"), windows.add("notepad")
    places = made.approved_places()
    assert [made.app_of(one.facts.identity, places) for one in (right, wrong, store)] == ["vlc", "", "notepad"]


# -- which window it is ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("what", ACTIONS)
@pytest.mark.parametrize("change", [
    {"process": 1}, {"began": 78}, {"program": Path(r"C:\Tools\other.exe")}, {"kind": "Other"}, {"store": "Other!App"}])
def test_a_number_that_windows_has_used_again_is_another_window(tmp_path, what, change):
    made, windows = desk(tmp_path)
    window = windows.add()
    old = replace(window, facts=window.facts)
    window.facts = replace(window.facts, identity=replace(window.facts.identity, **change))
    assert do(made, old, what) is Did.GONE and windows.asked == []


@pytest.mark.parametrize("what", ACTIONS)
def test_a_window_that_is_gone_is_not_looked_for_elsewhere(tmp_path, what):
    made, windows = desk(tmp_path)
    window, _ = windows.add(title="same"), windows.add(title="same")
    windows.remove(window)
    assert do(made, window, what) is Did.GONE and windows.asked == []


def test_a_window_that_shows_something_else_now_is_not_closed(tmp_path):
    made, windows = desk(tmp_path)
    window = windows.add("brave", "Holiday - Brave")
    window.facts = replace(window.facts, title="Bank - Brave")
    assert made.close(window.facts.identity, "Holiday - Brave", never) is Did.GONE and windows.asked == []


# -- the actions ---------------------------------------------------------------------------------------------------


def test_minimise_maximise_and_restore_are_seen(tmp_path):
    made, windows = desk(tmp_path)
    window = windows.add()
    for what, state in (("minimise", (True, False)), ("restore", (False, False)), ("maximise", (False, True)),
                        ("restore", (False, False))):
        assert do(made, window, what) is Did.DONE
        assert (window.facts.minimised, window.facts.maximised) == state
    assert do(made, window, "restore") is Did.ALREADY
    do(made, window, "minimise")
    assert do(made, window, "minimise") is Did.ALREADY and len(windows.asked) == 5


def test_what_a_window_cannot_do_is_told(tmp_path):
    made, windows = desk(tmp_path)
    window = windows.add(can_minimise=False, can_maximise=False)
    assert do(made, window, "minimise") is Did.UNSUPPORTED is do(made, window, "maximise") and windows.asked == []


def test_switching_in_the_way_of_m5_a(tmp_path):
    made, windows = desk(tmp_path)
    window, _ = windows.add(), windows.add()
    assert do(made, window, "switch") is Did.DONE and do(made, window, "switch") is Did.ALREADY
    windows.add()
    windows.plain_request_works = False
    assert do(made, window, "switch") is Did.DONE and windows.asked[-1][1] == "show again"
    windows.add()
    windows.keeps_front = True
    assert do(made, window, "switch") is Did.UNCHANGED


def test_closing_as_the_x_button(tmp_path):
    made, windows = desk(tmp_path)
    window, other = windows.add(title="one"), windows.add(title="two")
    assert do(made, window, "close") is Did.DONE
    assert windows.order == [other] and windows.asked == [(window.facts.identity.window, "close")]


@pytest.mark.parametrize("asks, did", [("dialog", Did.ASKS), ("blocked", Did.ASKS), ("inside", Did.STILL_OPEN)])
def test_unsaved_work_is_never_told_as_closed(tmp_path, asks, did):
    made, windows = desk(tmp_path)
    window = windows.add()
    window.asks = asks
    assert do(made, window, "close") is did and window in windows.order
    assert [what for _, what in windows.asked] == ["close"]  # asked once, and nothing was answered for the user


def test_a_window_that_already_shows_a_dialog_is_not_asked_to_close(tmp_path):
    made, windows = desk(tmp_path)
    assert do(made, windows.add(enabled=False), "close") is Did.ASKS and windows.asked == []


@pytest.mark.parametrize("what", ACTIONS)
def test_limits_of_windows_are_told_and_not_worked_around(tmp_path, what):
    made, windows = desk(tmp_path)
    window = windows.add()
    windows.add()
    for name, value, did in (("here", False, Did.ELSEWHERE), ("higher", True, Did.DENIED), ("hangs", True, Did.HANGS)):
        before = getattr(window, name)
        setattr(window, name, value)
        assert do(made, window, what) is did
        setattr(window, name, before)
    assert windows.asked == []


def test_a_refusal_and_a_silent_failure(tmp_path):
    made, windows = desk(tmp_path)
    window = windows.add()
    window.obeys = False
    assert do(made, window, "minimise") is Did.UNCHANGED and do(made, window, "close") is Did.STILL_OPEN
    window.error = 5
    assert do(made, window, "minimise") is Did.DENIED and do(made, window, "close") is Did.DENIED
    window.error = 1400
    assert do(made, window, "maximise") is Did.UNCHANGED


@pytest.mark.parametrize("what", ACTIONS)
def test_stopped_before_windows_is_asked_nothing_happens(tmp_path, what):
    made, windows = desk(tmp_path)
    window = windows.add(minimised=what == "restore")
    windows.add()
    assert do(made, window, what, lambda: True) is Did.STOPPED and windows.asked == []


def test_stopped_while_waiting(tmp_path):
    made, windows = desk(tmp_path)
    window = windows.add()
    window.obeys = False
    assert do(made, window, "minimise", lambda: bool(windows.asked)) is Did.STOPPED_LATER


# -- the real functions ----------------------------------------------------------------------------------------------


def test_nothing_here_can_type_click_end_or_start(tmp_path):
    source = (REPO_ROOT / "integrations" / "windows" / "desk.py").read_text(encoding="utf-8")
    for word in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos", "TerminateProcess", "subprocess", "Popen",
                 "SendMessage", "SetWindowText", "ShellExecute", "startfile", "AttachThreadInput", "WM_CHAR", "runas"):
        assert word not in source, word
    assert source.count("PostMessageW(window, 0x10, 0, 0)") == 1 == source.count("_user32.PostMessageW(")
    body = source.split("    def ask(self")[1].split("\n\n")[0]
    assert "base._refuse_in_tests()" in body and "PostMessageW" in body and "ShowWindowAsync" in body
    assert source.count("ShowWindowAsync(") == 1


def test_a_test_sees_no_real_window_and_can_change_none(tmp_path):
    real = WindowsDesk()
    assert real.windows() == [] and real.in_front() == 0 and module.Desk(real).open() == []
    script = ("from integrations.windows.desk import WindowsDesk\nd = WindowsDesk()\nassert d.windows() == []\n"
              "for what in ('minimise', 'maximise', 'restore', 'close'):\n"
              "    try:\n        d.ask(0, what)\n    except RuntimeError:\n        continue\n    raise SystemExit('open')\n"
              "print('LOCKED')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.strip() == "LOCKED", result.stderr


@pytest.mark.skipif(not os.environ.get("KYRON_REAL_WINDOWS"), reason="reads from the real Windows, only on request")
def test_the_real_windows_can_be_read(monkeypatch):
    """Reads only, and shows no title."""
    monkeypatch.delenv("KYRON_TEST_NO_PROGRAMS")
    real = WindowsDesk()
    for facts in module.Desk(real).open():
        assert module.Desk(real).again(facts.identity) is not None and facts.identity.began > 0
        assert isinstance(real.description(facts.identity.program), str)
        assert real.is_here(facts.identity.window) in (True, False, None)
