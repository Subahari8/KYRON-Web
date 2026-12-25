"""KYRON Web V1, M3: what a start refuses, and what the logs and the message box give away."""

from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path

import pytest

from tests.webui.test_shutdown import HELPERS, log
from tests.webui.test_startup import REPO_ROOT, passes
from webui.diagnostics import PrivateFormatter

WORDS = "invented-private-words"


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "kyron" / "runtime"


@pytest.fixture
def used(runtime: Path) -> Path:
    runtime.parent.mkdir()
    passes("startup.start().stop()", runtime)
    return runtime


def grant(path: Path, rule: str = "*S-1-5-11:(R)") -> None:
    subprocess.run(["icacls", str(path), "/grant", rule], check=True, capture_output=True)


REAL = "startup.check_folders = check_folders\n"  # the real check of the data folders
REFUSED = ("error = failed()\nassert error.code is ExitCode.NOT_ISOLATED and {words!r} in str(error), error\n"
           "assert str(runtime) not in str(error)\neverything_released()")


@pytest.mark.parametrize("place", ["", "data", "data/missions.json", "config/settings.json", "backups", "logs"])
def test_a_runtime_that_others_can_read_stops_the_start(used, place):
    grant(used / place)
    before = {p: p.read_bytes() for p in used.rglob("*") if p.is_file()}
    passes(REFUSED.format(words="Other accounts"), used)
    after = {p: p.read_bytes() for p in used.rglob("*") if p.is_file()}
    note = after.pop(used / "logs" / "start-refused.log").decode()
    assert after == before  # nothing else was written, and nothing was repaired
    assert "Other accounts" in note and str(used) not in note and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d", note)


def test_a_folder_above_that_others_can_change_stops_the_start(used):
    grant(used.parent, "*S-1-5-11:(M)")
    passes(REFUSED.format(words="Other accounts"), used)


def test_a_program_folder_that_others_can_change_stops_the_start(used, tmp_path):
    program = tmp_path / "program"
    (program / "webui").mkdir(parents=True)
    (program / "webui" / "code.py").write_text("invented")
    grant(program / "webui" / "code.py", "*S-1-5-11:(M)")
    passes(f"startup.check_location = lambda: None\nstartup.check_program = check_program\nstartup.APP_FOLDER = Path({str(program)!r})\n"
           + REFUSED.format(words="Other accounts"), used)


def test_the_first_start_in_an_open_folder_writes_nothing(runtime):
    runtime.parent.mkdir()
    grant(runtime.parent, "*S-1-5-11:(OI)(CI)(M)")
    passes(REFUSED.format(words="Other accounts") + "\nassert not runtime.exists()", runtime)


def test_a_replaced_data_folder_stops_the_start_and_the_old_one_works_again(used):
    passes("from webui import maintenance\nassert maintenance.main(['folders', 'accept']) == 0", used)
    data = used / "data"
    data.rename(used.parent / "aside")
    passes(REAL + REFUSED.format(words="missing") + "\nassert not (runtime / 'data').exists()", used)
    data.mkdir()
    passes(REAL + REFUSED.format(words="not the one"), used)
    data.rmdir()
    (used.parent / "aside").rename(data)
    passes(REAL + "startup.start().stop()", used)


def test_the_note_about_a_refusal_stays_small_and_replaces_a_link(used, tmp_path):
    grant(used)
    note = used / "logs" / "start-refused.log"
    foreign = tmp_path / "foreign.txt"
    foreign.write_text("line\n" * 100)
    note.hardlink_to(foreign)
    passes(REFUSED.format(words="Other accounts"), used)
    assert foreign.read_text() == "line\n" * 100 and len(note.read_text().splitlines()) <= 20


# -- logs ----------------------------------------------------------------------------------------------


def formatted(message: str, *arguments: object, error: BaseException | None = None) -> str:
    record = logging.LogRecord("invented", logging.ERROR, "x.py", 1, message, arguments,
                               (type(error), error, error.__traceback__) if error else None)
    record.exc_text = WORDS  # another handler has already written the whole error
    record.stack_info = WORDS
    return PrivateFormatter("%(levelname)s %(message)s").format(record)


def test_an_error_is_written_with_its_kind_and_place_only():
    try:
        try:
            raise ValueError(WORDS)
        except ValueError as cause:
            raise OSError(13, WORDS, rf"C:\Users\{WORDS}\file.txt") from cause
    except OSError as error:
        text = formatted("Saving failed.", error=error)
    assert WORDS not in text and "Traceback" not in text and "C:\\" not in text
    assert "Saving failed." in text and "PermissionError at test_privacy.py:" in text


@pytest.mark.parametrize("path", [r"C:\Users\invented name\a b.txt", "C:/Users/invented name/x", r"\\server\share\x",
                                  r"\\?\C:\invented name\x"])
def test_a_path_in_a_message_is_left_out(path):
    for text in (formatted("Not read: %s", path), formatted("Not read: '%s', later", path)):
        assert "invented" not in text and "server" not in text and "<path>" in text
    assert formatted("Not read: '%s', later", path).endswith("'<path>', later")


def test_ordinary_messages_are_unchanged():
    for text in ("The local server listens on 127.0.0.1:4710.", "Kept as backups\\damaged\\x.json", "see http://x/"):
        assert formatted(text) == f"ERROR {text}"


def test_a_failed_save_leaves_no_path_and_no_words_in_the_real_log(used):
    passes(HELPERS + f'''
from tests.eren.core.test_web_composition import ask
core = startup.start()
from eren.execution.history import MissionStore, MissionStoreError
def broken(*_args):
    raise MissionStoreError({WORDS!r} + str(runtime / {WORDS!r}))
MissionStore.save = broken
ask(core.eren, "remember my {WORDS} is private")
ask(core.eren, "create a cube in blender and {WORDS}")
ask(core.eren, "create a cube in blender")
core.stop()
''', used)
    text = log(used)
    assert WORDS not in text and "Traceback" not in text and str(used) not in text and ":\\" not in text


# -- the message box -----------------------------------------------------------------------------------


def test_the_message_box_asks_the_browser_for_no_help():
    page = (REPO_ROOT / "webui" / "static" / "index.html").read_text(encoding="utf-8")
    boxes = re.findall(r"<(?:textarea|input)\b[^>]*>", page)
    assert boxes
    for box in boxes:
        for wish in ('spellcheck="false"', 'autocomplete="off"', 'autocorrect="off"', 'autocapitalize="off"',
                     'writingsuggestions="false"'):
            assert wish in box, box
