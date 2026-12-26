"""Web M5-A: the approved applications on a stand-in for Windows. No test here starts a program."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from integrations.windows import programs as module
from integrations.windows.programs import (PROGRAMS, TEST_LOCK, Folder, Launch, LaunchResult, Look, Presence, Running,
                                           WindowsApi)
from tests.eren.fake_windows import programs

REPO_ROOT = Path(__file__).resolve().parents[2]
APPROVED = {"openshot", "blender", "brave", "obs", "vscode", "explorer", "notepad", "calculator", "camera", "epic", "steam",
            "vlc", "settings", "taskmanager", "ndm"}


def test_exactly_the_fifteen_approved_applications_are_registered():
    assert set(PROGRAMS) == APPROVED and len(PROGRAMS) == 15
    for program in PROGRAMS.values():
        assert bool(program.places) is not bool(program.store)  # one way to start it
        assert all(not Path(below).is_absolute() and ".." not in below and below.lower().endswith(".exe")
                   for _, below in program.places)
        assert set(program.another or ()) <= {"--new-window"}  # the only argument that exists


def test_the_registry_cannot_be_changed_while_kyron_runs():
    with pytest.raises(TypeError):
        PROGRAMS["evil"] = PROGRAMS["notepad"]  # type: ignore[index]


@pytest.mark.parametrize("name", sorted(APPROVED))
def test_every_application_is_found_started_and_recognised_by_its_window(tmp_path, name):
    made, windows = programs(tmp_path, name)
    assert made.presence(name) is Presence.INSTALLED and made.windows(name) == ()
    assert made.start(name) == LaunchResult(Launch.WINDOW, in_front=True)
    (what, arguments), = windows.started
    assert arguments == [] and (what == PROGRAMS[name].store or Path(what).name == Path(PROGRAMS[name].places[0][1]).name)
    assert len(made.windows(name)) == 1 and all(made.windows(other) == () for other in APPROVED - {name})


@pytest.mark.parametrize("name", sorted(APPROVED))
def test_a_missing_application_is_told_and_nothing_starts(tmp_path, name):
    made, windows = programs(tmp_path)
    assert made.presence(name) is Presence.MISSING and made.start(name).kind is Launch.MISSING
    assert windows.started == []


@pytest.mark.parametrize("name", ["", "cmd", "powershell", "NOTEPAD", r"C:\Windows\System32\cmd.exe", "notepad.exe", "../brave"])
def test_what_is_not_registered_cannot_be_started(tmp_path, name):
    made, windows = programs(tmp_path, *APPROVED)
    for action in (made.start, made.presence, made.windows, made.switch, made.running):
        with pytest.raises(KeyError):
            action(name)
    assert windows.started == []


@pytest.mark.parametrize("kind", ["folder", "junction"])
def test_something_else_in_the_place_of_a_program_is_refused(tmp_path, kind):
    made, windows = programs(tmp_path)
    place = tmp_path / Folder.PROGRAMS.name / "VideoLAN" / "VLC"
    if kind == "folder":
        (place / "vlc.exe").mkdir(parents=True)
    else:
        (tmp_path / "elsewhere").mkdir()
        (tmp_path / "elsewhere" / "vlc.exe").write_bytes(b"MZ")
        place.parent.mkdir(parents=True)
        subprocess.run(["cmd", "/c", "mklink", "/J", str(place), str(tmp_path / "elsewhere")], check=True,
                       capture_output=True)
    assert made.presence("vlc") is Presence.INVALID and made.start("vlc").kind is Launch.INVALID
    assert windows.started == []


def denied(monkeypatch, name: str, *functions: str) -> None:
    """Windows refuses the access to every path that ends with ``name``."""
    for function in functions:
        holder, attribute = (module, "open") if function == "open" else (module.os, function)
        real = getattr(holder, attribute, open)

        def refuse(path, *arguments, _real=real, **more):
            if str(path).endswith(name):
                raise PermissionError(13, "invented")
            return _real(path, *arguments, **more)
        monkeypatch.setattr(holder, attribute, refuse, raising=False)


@pytest.mark.parametrize("functions", [("open",), ("stat",), ("stat", "open")])
def test_a_program_that_may_not_be_read_is_told_apart(tmp_path, monkeypatch, functions):
    made, windows = programs(tmp_path, "vlc")
    denied(monkeypatch, "vlc.exe", *functions)
    assert made.presence("vlc") is Presence.INACCESSIBLE and made.start("vlc").kind is Launch.INACCESSIBLE
    assert windows.started == []


def test_a_folder_that_may_not_be_read_is_told_apart(tmp_path, monkeypatch):
    made, _ = programs(tmp_path, "blender")
    denied(monkeypatch, "Blender Foundation", "listdir")
    assert made.presence("blender") is Presence.INACCESSIBLE


@pytest.mark.parametrize("content", [b"", b"M", b"#!/bin/sh", b"PK\x03\x04"])
def test_a_file_that_is_no_program_is_invalid(tmp_path, content):
    made, windows = programs(tmp_path, "vlc")
    windows.install("vlc").write_bytes(content)
    assert made.presence("vlc") is Presence.INVALID


def test_a_good_program_wins_over_a_bad_place(tmp_path):
    made, _ = programs(tmp_path)
    (tmp_path / Folder.PROGRAMS.name / "VideoLAN" / "VLC" / "vlc.exe").mkdir(parents=True)
    second = tmp_path / Folder.PROGRAMS_X86.name / "VideoLAN" / "VLC" / "vlc.exe"
    second.parent.mkdir(parents=True)
    second.write_bytes(b"MZ")
    assert made.presence("vlc") is Presence.INSTALLED


def test_the_original_kyron_is_never_started(tmp_path, monkeypatch):
    made, windows = programs(tmp_path, "vlc")
    monkeypatch.setattr("shared.configuration.original_guard.ORIGINAL_REPOSITORY", tmp_path)
    assert made.presence("vlc") is Presence.INVALID and windows.started == []


def test_the_newest_blender_is_taken(tmp_path):
    made, windows = programs(tmp_path)
    for version in ("4.9", "4.10", "3.6"):
        path = tmp_path / Folder.PROGRAMS.name / "Blender Foundation" / f"Blender {version}" / "blender.exe"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"MZ")
    made.start("blender")
    assert "Blender 4.10" in windows.started[0][0]


@pytest.mark.parametrize("code, kind", [
    (5, Launch.DENIED), (-2147024891, Launch.DENIED), (740, Launch.NEEDS_ADMIN), (193, Launch.FAILED), (225, Launch.FAILED),
    (-2144927141, Launch.FAILED)])
def test_the_error_of_windows_is_kept(tmp_path, code, kind):
    made, windows = programs(tmp_path, "vlc")
    windows.error = OSError(None, "invented", None, code)
    result = made.start("vlc")
    assert result.kind is kind and result.code == {5: 5, -2147024891: 5}.get(code, code & 0xFFFFFFFF)


def test_no_window_is_no_success(tmp_path):
    made, windows = programs(tmp_path, "vlc", "notepad")
    windows.shows = False
    assert made.start("vlc").kind is Launch.NO_WINDOW
    windows.code = 3
    assert made.start("vlc") == LaunchResult(Launch.ENDED, 3)
    windows.code = 0  # many programs hand over to another process and end normally
    assert made.start("vlc").kind is Launch.NO_WINDOW


@pytest.mark.parametrize("name, code", [("taskmanager", 2147500036), ("explorer", 1)])
@pytest.mark.parametrize("looks", [2, 10, 100])  # 100: later than an error of another program would be believed
def test_an_exit_code_says_nothing_about_a_program_that_hands_over(tmp_path, name, code, looks):
    """Seen on the Owner's computer: Task Manager ends with 0x80004004, and another process shows the window."""
    made, windows = programs(tmp_path, name)
    windows.code, windows.shows_late = code, looks
    assert made.start(name) == LaunchResult(Launch.WINDOW, in_front=True)


@pytest.mark.parametrize("name", ["taskmanager", "explorer"])
def test_a_handover_without_a_window_is_neither_success_nor_failure(tmp_path, name):
    made, windows = programs(tmp_path, name)
    windows.code, windows.shows = 1, False
    assert made.start(name) == LaunchResult(Launch.NO_WINDOW)


def test_an_early_end_of_another_program_is_believed_only_after_a_while(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    windows.code, windows.shows_late = 3, 10
    assert made.start("vlc").kind is Launch.WINDOW


# -- messages and start windows are no success ---------------------------------------------------------------


@pytest.mark.parametrize("name", ["obs", "openshot", "vlc", "steam"])
@pytest.mark.parametrize("look", [Look.MESSAGE, Look.OTHER])
def test_a_message_or_start_window_alone_is_not_the_application(tmp_path, name, look):
    made, windows = programs(tmp_path, name)
    windows.next_look = look
    assert made.start(name).kind is Launch.MESSAGE
    assert made.windows(name) == () and made.running(name) is Running.BACKGROUND


def test_a_message_that_stays_is_told_soon_but_a_start_picture_may_take_its_time(tmp_path):
    for look, soon in ((Look.MESSAGE, True), (Look.OTHER, False)):
        made, windows = programs(tmp_path, "obs")
        windows.next_look, began = look, made._clock()
        made.start("obs")
        assert (made._clock() - began < 5) is soon


def test_a_message_that_was_there_before_says_nothing_about_this_start(tmp_path):
    made, windows = programs(tmp_path, "steam")
    windows.next_look = Look.MESSAGE
    windows.open("steam")
    windows.shows = False
    assert made.start("steam").kind is Launch.NO_WINDOW
    windows.shows, windows.next_look = True, Look.MAIN
    assert made.start("steam").kind is Launch.WINDOW


def test_the_main_window_after_a_start_picture_is_the_success(tmp_path, monkeypatch):
    made, windows = programs(tmp_path, "openshot")
    windows.next_look = Look.OTHER
    real, looks = windows.windows, []

    def later() -> list[int]:
        looks.append(1)
        if len(looks) == 40:
            windows.next_look = Look.MAIN
            windows._show(windows.install("openshot"), "", "Invented")
        return real()
    monkeypatch.setattr(windows, "windows", later)
    result = made.start("openshot")
    assert result.kind is Launch.WINDOW and windows.looks.get(windows.front, Look.MAIN) is Look.MAIN


# -- the user stops the waiting ------------------------------------------------------------------------------


def test_stopped_before_the_start_nothing_is_started(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    stop = threading.Event()
    stop.set()
    assert made.start("vlc", stop=stop).kind is Launch.NOT_STARTED and windows.started == []


def test_stopped_while_waiting_ends_the_waiting_at_once_and_nothing_else(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    stop, sleep = threading.Event(), made._sleep
    windows.shows = False
    made._sleep = lambda seconds: (stop.set(), sleep(seconds))
    began = made._clock()
    assert made.start("vlc", stop=stop).kind is Launch.CANCELLED
    assert made._clock() - began < 0.5 and len(windows.started) == 1


def test_stopped_while_the_window_comes_is_never_told_as_a_success(tmp_path, monkeypatch):
    made, windows = programs(tmp_path, "vlc")
    stop = threading.Event()
    monkeypatch.setattr(windows, "bring", lambda window: stop.set())
    assert made.start("vlc", stop=stop).kind is Launch.CANCELLED and len(made.windows("vlc")) == 1


def test_a_window_that_windows_keeps_behind_is_minimised_and_restored(tmp_path):
    """Seen on the Owner's computer: the plain request was ignored."""
    made, windows = programs(tmp_path, "vlc")
    windows.plain_request_works = False
    assert made.start("vlc").in_front is True
    windows.front = 0
    assert made.switch("vlc") is True


def test_an_old_window_is_no_success(tmp_path):
    made, windows = programs(tmp_path)
    windows.open("notepad")
    windows.packages.add(PROGRAMS["notepad"].store.partition("!")[0])
    windows.shows = False
    assert made.start("notepad", another=True).kind is Launch.NO_WINDOW


def test_a_window_that_stays_behind_is_told(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    windows.may_come_to_front = False
    assert made.start("vlc") == LaunchResult(Launch.WINDOW, in_front=False)
    assert made.switch("vlc") is False


def test_switching_takes_the_window_used_last(tmp_path):
    made, windows = programs(tmp_path)
    assert made.switch("vlc") is None
    windows.open("vlc")
    newest = windows.open("vlc")
    assert made.switch("vlc") is True and windows.front == newest and windows.started == []


def test_another_window_only_where_it_is_reliable(tmp_path):
    made, windows = programs(tmp_path, *APPROVED)
    for name, program in PROGRAMS.items():
        if program.another is None:
            with pytest.raises(ValueError):
                made.start(name, another=True)
    assert windows.started == []
    made.start("brave", another=True)
    assert windows.started[0][1] == ["--new-window"]


@pytest.mark.parametrize("name, address", [
    ("notepad", "https://www.google.com"), ("brave", "http://www.google.com"), ("brave", "--no-sandbox"),
    ("brave", r"C:\Windows\System32\cmd.exe"), ("brave", "file:///C:/x"), ("brave", "")])
def test_only_brave_takes_an_address_and_only_an_https_one(tmp_path, name, address):
    made, windows = programs(tmp_path, "notepad", "brave")
    with pytest.raises(ValueError):
        made.start(name, address=address)
    assert windows.started == []


def test_explorer_counts_only_its_folder_windows(tmp_path):
    made, windows = programs(tmp_path)
    desktop = windows.install("explorer")
    windows._show(desktop, "", "Progman")
    assert made.windows("explorer") == () and made.running("explorer") is Running.NO


@pytest.mark.parametrize("name", sorted(APPROVED - {"explorer"}))
def test_a_program_that_runs_without_a_window_is_noticed(tmp_path, name):
    made, windows = programs(tmp_path, name)
    assert made.running(name) is Running.NO
    if PROGRAMS[name].store:
        windows.asleep.add(PROGRAMS[name].store)
    else:
        windows.background.append(windows.install(name))
    assert made.running(name) is Running.BACKGROUND
    windows.open(name)
    assert made.running(name) is Running.WINDOW


def test_which_programs_may_be_started_again_while_they_run_without_a_window(tmp_path):
    """These are single by themselves: a second start only shows them. All others would be there twice."""
    made, _ = programs(tmp_path)
    assert {name for name in APPROVED if not made.shows_itself_again(name)} == {
        "openshot", "blender", "obs", "vlc", "taskmanager"}


def test_another_program_with_the_same_name_is_not_taken_for_it(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    windows.background = [tmp_path / "elsewhere" / "vlc.exe"]
    assert made.running("vlc") is Running.NO


def test_what_windows_does_not_tell_is_unclear_and_no_guess(tmp_path):
    made, windows = programs(tmp_path, "vlc", "notepad")
    windows.nameless = {"VLC.exe"}
    assert made.running("vlc") is Running.UNCLEAR
    windows.nameless, windows.no_list = set(), True
    assert made.running("vlc") is Running.UNCLEAR


def test_a_desktop_program_on_another_desktop_counts_and_a_sleeping_store_application_does_not(tmp_path):
    made, windows = programs(tmp_path)
    windows.cloaked = {windows.open("vlc"), windows.open("settings")}
    assert made.running("vlc") is Running.WINDOW and made.windows("settings") == ()


def test_helpers_show_windows_for_their_program_but_games_do_not(tmp_path):
    made, windows = programs(tmp_path)
    steam = windows.install("steam")
    windows._show(steam.parent / "steamapps" / "common" / "Game" / "game.exe", "", "Invented")
    windows._show(tmp_path / "other" / "steamwebhelper.exe", "", "Invented")
    assert made.windows("steam") == ()
    windows._show(steam.parent / "bin" / "cef" / "steamwebhelper.exe", "", "Invented")
    assert len(made.windows("steam")) == 1


def test_nothing_starts_and_nobody_waits_once_kyron_stops(tmp_path):
    made, windows = programs(tmp_path, "vlc")
    made.close()
    assert made.start("vlc").kind is Launch.ABANDONED and windows.started == []


def test_the_log_names_no_path(tmp_path, caplog):
    caplog.set_level("DEBUG")
    made, _ = programs(tmp_path, "vlc")
    made.start("vlc")
    assert "Application vlc: window." in caplog.text and str(tmp_path) not in caplog.text


def test_a_program_file_is_started_without_a_shell_and_apart_from_kyron(monkeypatch, tmp_path):
    """The real function, with a stand-in for the start itself. ``conftest`` refuses it everywhere else."""
    monkeypatch.undo()
    monkeypatch.delenv(TEST_LOCK)
    seen: dict = {}
    monkeypatch.setattr(module.subprocess, "Popen", lambda arguments, **more: seen.update(more, arguments=arguments))
    WindowsApi().spawn(tmp_path / "a b.exe", ["--new-window"])
    assert seen["arguments"] == [str(tmp_path / "a b.exe"), "--new-window"] and seen["executable"] == str(tmp_path / "a b.exe")
    assert not seen.get("shell") and seen["creationflags"] == (
        subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)


LOCKED = r'''
import sys
from pathlib import Path
from integrations.windows import programs
started = []
programs.subprocess.Popen = lambda *arguments, **more: started.append(arguments)
api = programs.WindowsApi()
for action in (lambda: api.spawn(Path(r"C:\Windows\System32\cmd.exe"), []), lambda: api.activate("invented"),
               lambda: api.bring(0), lambda: api.show_again(0)):
    try:
        action()
    except RuntimeError as error:
        assert "automated test" in str(error)
    else:
        raise SystemExit("the lock is open")
assert started == []
if len(sys.argv) > 1:  # and a child of the child
    import subprocess
    print(subprocess.run([sys.executable, "-B", "-c", sys.argv[1]], capture_output=True, text=True).stdout.strip())
print("LOCKED")
'''


def test_a_child_process_of_a_test_cannot_start_a_program_either():
    """As the many tests do that start KYRON's core in a process of its own."""
    grandchild = LOCKED.split("if len(sys.argv)")[0] + "print('LOCKED')"
    result = subprocess.run([sys.executable, "-B", "-c", LOCKED.replace("import subprocess\n    print(subprocess.run",
                                                                       "import importlib; importlib.reload("
                                                                       "programs.subprocess)\n    import subprocess\n"
                                                                       "    print(subprocess.run"), grandchild],
                            cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.split() == ["LOCKED", "LOCKED"], result.stdout + result.stderr


def test_every_function_that_acts_on_windows_is_locked():
    """Reads the source: whatever starts a program or moves a window asks for the lock first."""
    source = (REPO_ROOT / "integrations" / "windows" / "programs.py").read_text(encoding="utf-8")
    for body in source.split("    def ")[1:]:
        acts = any(word in body.split("\n    def ")[0].split("\nclass ")[0] for word in (
            "subprocess.Popen(", "_create(\"", "SetForegroundWindow(window", "ShowWindowAsync(window"))
        assert not acts or "_refuse_in_tests()" in body, body[:40]


@pytest.mark.skipif(not os.environ.get("KYRON_REAL_WINDOWS"), reason="reads from the real Windows, only on request")
def test_the_real_questions_to_windows_change_nothing_and_answer():
    """Reads only: Windows' folders, Store applications, running programs and windows."""
    real = WindowsApi()
    assert (real.folder(Folder.WINDOWS) / "explorer.exe").is_file()
    assert (real.folder(Folder.SYSTEM) / "Taskmgr.exe").is_file()
    assert not real.has_package("Invented.Package_8wekyb3d8bbwe")
    assert real.running("explorer.exe")[0].name.lower() == "explorer.exe" and real.running("invented.exe") == []
    assert real.runs_identity("invented!App") is False
    for window in real.windows():
        assert isinstance(real.class_of(window), str) and isinstance(real.identity_of(window), str)
        assert real.look_of(window) in Look and real.is_cloaked(window) in (True, False)


def test_visual_studio_code_shows_a_project_or_a_line_and_takes_no_option(tmp_path):
    """Web V1: only for the button of the user; the arguments are fixed and every way is a full one."""
    made, windows = programs(tmp_path, "vscode")
    folder, file = tmp_path / "my game", tmp_path / "my game" / "--main.py"
    assert made.show_code(folder, None, 0) and made.show_code(folder, file, 12) and made.show_code(folder, file, 0)
    assert [arguments for _, arguments in windows.started] == [
        [str(folder)], [str(folder), "--goto", f"{file}:12"], [str(folder), "--goto", f"{file}:1"]]
    assert {Path(what).name for what, _ in windows.started} == {"Code.exe"}
    for wrong in ((Path("--install-extension"), None), (folder, Path("--help"))):
        with pytest.raises(ValueError):
            made.show_code(*wrong, 1)
    made.close()
    assert not made.show_code(folder, None, 0) and len(windows.started) == 3
    missing, nothing = programs(tmp_path / "other")
    assert not missing.show_code(folder, None, 0) and nothing.started == []
