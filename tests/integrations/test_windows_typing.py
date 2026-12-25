"""Web M5-B2: typing into a new tab of Notepad and scrolling, on a stand-in. Nothing is really typed."""

from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

import pytest

from integrations.windows.typing import Did, Notepad, WindowsNotepad
from tests.eren.fake_notepad import FakeNotepad, notepad

REPO_ROOT = Path(__file__).resolve().parents[2]
NOTES = ("my shopping list", "my diary")


def never() -> bool:
    return False


@pytest.fixture
def made(tmp_path) -> tuple[Notepad, FakeNotepad]:
    return notepad(tmp_path)


def type_(pad: Notepad, text: str = "hello", stopped=never) -> Did:
    return pad.type(text, threading.Event(), stopped)


def notes(fake: FakeNotepad, window: int) -> list[str]:
    return [tab.text for tab in fake.tabs[window]]


@pytest.mark.parametrize("text", ["a", "hello world", "  spaces  ", "one\ntwo\r\nthree", "\u0bb5\u0ba3 \U0001f600", "{ENTER}^%~",
                                  "x" * 5000])
def test_exactly_the_text_in_a_new_tab_and_the_notes_stay(made, text):
    pad, fake = made
    window = fake.window(*NOTES)
    assert type_(pad, text) is Did.DONE
    assert notes(fake, window) == [*NOTES, text] and fake.asked == ["new tab", "put"]
    assert set(fake.read_fields) == {fake.tabs[window][-1].field}  # no note of the user was read


def test_another_kind_of_line_end_is_the_same_text_and_nothing_else_is(made):
    pad, fake = made
    fake.window()
    fake.keeps = lambda text: text.replace("\n", "\r")
    assert type_(pad, "one\ntwo") is Did.DONE
    for keeps in (str.upper, str.strip, lambda text: text + " ", lambda text: ""):
        fake.keeps = keeps
        assert type_(pad, " one") is Did.DIFFERENT


def test_the_window_used_last(made):
    pad, fake = made
    first, second = fake.window("a"), fake.window("b")
    assert type_(pad) is Did.DONE and notes(fake, first) == ["a"] and notes(fake, second) == ["b", "hello"]


def test_notepad_is_opened_if_needed(made):
    pad, fake = made
    assert type_(pad) is Did.DONE and len(fake.desk.started) == 1
    assert fake.asked == ["new tab", "put"]  # a new tab also then: Notepad brings back old notes
    pad, fake.desk.shows = made[0], False
    fake.desk.order.clear()
    assert type_(pad) is Did.NO_NOTEPAD


@pytest.mark.parametrize("wrong", ["no tab", "two tabs", "not empty", "password", "button", "is free"])
def test_nothing_is_typed_if_the_new_tab_is_not_certain(made, wrong):
    pad, fake = made
    window = fake.window(*NOTES)
    if wrong == "button":
        fake.error = "new tab"
    elif wrong == "is free":
        fake.error = "is free"
    fake.adds = {"no tab": 0, "two tabs": 2}.get(wrong, 1)
    fake.new_text, fake.new_password = "old" if wrong == "not empty" else "", wrong == "password"
    assert type_(pad) is Did.UNCLEAR
    assert notes(fake, window)[:2] == list(NOTES) and "put" not in fake.asked


@pytest.mark.parametrize("does", ["shows a note", "shows a note never shown", "closes it"])
def test_what_the_user_does_meanwhile_harms_no_note(made, does):
    pad, fake = made
    window = fake.window(*NOTES)

    def user(_: int) -> None:
        if does == "closes it":
            fake.desk.order.clear()
        elif does == "shows a note":
            fake.shown[window] = fake.tabs[window][0]
        else:  # its field appears only now, so it looks new
            fake.next += 1
            fake.tabs[window][0].field = fake.next
            fake.shown[window] = fake.tabs[window][0]
    fake.after_tab = user
    assert type_(pad) is Did.UNCLEAR and notes(fake, window) == [*NOTES, ""] and "put" not in fake.asked


def test_an_empty_tab_that_was_there_before_is_not_used_either(made):
    pad, fake = made
    window = fake.window("", "my diary")
    fake.after_tab = lambda _: fake.shown.update({window: fake.tabs[window][0]})  # the user goes to it
    assert type_(pad) is Did.UNCLEAR and notes(fake, window) == ["", "my diary", ""] and "put" not in fake.asked


def test_a_field_of_another_window_is_never_used(made, monkeypatch):
    pad, fake = made
    fake.window(*NOTES)
    monkeypatch.setattr(fake, "shown_by", lambda field: 1)
    assert type_(pad) is Did.UNCLEAR and "put" not in fake.asked


@pytest.mark.parametrize("error", ["put", "read"])
def test_an_error_while_typing_is_never_a_success(made, error):
    pad, fake = made
    fake.window()
    fake.error = error
    assert type_(pad) is Did.DIFFERENT


def test_stopped_before_and_between(made):
    pad, fake = made
    fake.window()
    assert type_(pad, stopped=lambda: True) is Did.STOPPED and fake.asked == []
    assert type_(pad, stopped=lambda: bool(fake.asked)) is Did.STOPPED_LATER and fake.asked == ["new tab"]


def test_scrolling_with_proof(made):
    pad, fake = made
    window = fake.window("long note")
    tab = fake.tabs[window][0]
    tab.lines = 100
    assert pad.scroll(True, never) is Did.DONE and tab.first == 30
    assert pad.scroll(False, never) is Did.DONE and tab.first == 0
    assert pad.scroll(False, never) is Did.UNCHANGED  # at the beginning
    assert tab.text == "long note" and fake.read_fields == [] and set(fake.asked) == {"scroll"}
    fake.error = "scroll"
    assert pad.scroll(True, never) is Did.UNCLEAR and pad.scroll(True, lambda: True) is Did.STOPPED


def test_scrolling_opens_nothing(made):
    pad, fake = made
    assert pad.scroll(True, never) is Did.NO_NOTEPAD and fake.desk.started == []


def test_the_real_functions_are_locked_also_in_child_processes():
    real = WindowsNotepad()
    assert real.look(1) is None
    for change in (lambda: real.new_tab(1), lambda: real.put(1, "x"), lambda: real.scroll(1, True)):
        with pytest.raises(RuntimeError, match="automated test"):
            change()
    script = ("import threading\nfrom integrations.windows.typing import Did, Notepad, WindowsNotepad\n"
              "assert Notepad().scroll(True, lambda: False) is Did.NO_NOTEPAD\n"
              "try:\n    WindowsNotepad().put(1, 'x')\nexcept RuntimeError:\n    print('LOCKED')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.strip() == "LOCKED", result.stderr


def test_the_source_has_no_simulated_input_and_locks_every_change():
    source = (REPO_ROOT / "integrations" / "windows" / "typing.py").read_text(encoding="utf-8").split('"""', 2)[2]
    for word in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos", "WM_CHAR", "WM_KEYDOWN", "PostMessage", "Clipboard",
                 "WM_SETTEXT", "WM_CLOSE", "subprocess", "_LOGGER", "logging"):
        assert word not in source
    windows = source.split("class WindowsNotepad")[1].split("\ndef _send(")[0]
    for name in ("new_tab", "put", "scroll"):
        body = windows.split(f"def {name}(")[1].split("\n    def ")[0]
        assert "base._refuse_in_tests()" in body and body.index("base._refuse_in_tests()") < min(
            body.index(word) for word in ("_controls(", "_automation(", "_send(") if word in body)
    assert windows.count("0x115") == 1 and windows.count("_INVOKE") == 1
