"""The code editor and the projects in Develop (Web V1), in the real browser with invented projects."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time

import pytest

from eren.core.web_code import CodeControl
from eren.engines.code import CodeProjects
from eren.engines.code_runs import CodeRuns
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorRegistry
from integrations.code.runner import Runner, really_launch
from shared.storage.projects import ProjectStore
from tests.webui.test_page import MODE, REPO_ROOT, SIZES, Tab, boxes, brave, press, seen, site, size, tab, until, way  # noqa: F401
from webui import gate

EDITOR = REPO_ROOT / "webui" / "static" / "editor"
FRAME = "document.getElementById('code-frame')"


@pytest.fixture
def work(site, tmp_path):  # noqa: F811
    folder = tmp_path / "work" / "game"
    (folder / "levels").mkdir(parents=True)
    (folder / "main.py").write_bytes(b"x = 1\r\n")
    (folder / "levels" / "one.txt").write_bytes(b"one\n")
    shown = []
    projects = CodeProjects(ProjectStore(tmp_path / "projects.json"), lambda *what: shown.append(what) or True,
                            new_projects=tmp_path / "work" / "Development", refused=lambda: ())
    site.runs = CodeRuns(projects, Runner(really_launch))
    registry = ExecutorRegistry()
    registry.add(site.runs)
    missions = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    missions.start()
    site.eren.projects = CodeControl(projects, site.runs, missions)
    site.eren.code_news = lambda: site.eren.projects.news
    site.eren.projects.begin(lambda: site.messages.on_status(site.eren.status()))
    site.eren.projects.do(f"add {folder}")
    site.shown = shown
    yield folder
    site.eren.projects.close()
    missions.stop()


@pytest.fixture
def develop(tab, work) -> Tab:  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.querySelectorAll('#tree [data-file]').length === 1")
    return tab


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_everything_has_its_place_at_every_size(develop, width, height):
    opened(develop, "main.py")
    size(develop, width, height)
    if width <= 1240:
        develop.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    assert develop.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollHeight <= e.clientHeight && e.scrollWidth <= e.clientWidth)"
                       "(document.getElementById('place-develop'))")
    shown = [name for name in ("#explorer", "#recent", "#snippets", "#editor", "#change", "#problems", "#testing", "#git")
             if develop.run(f"document.querySelector('{name}').getClientRects().length") > 0]
    panels = boxes(develop, "#hub", *shown)
    assert "#explorer" in shown and "#editor" in shown and all(a["width"] > 100 and a["height"] > 20 for a in panels)
    assert all(a["right"] <= b["left"] + 1 or b["right"] <= a["left"] + 1 or a["bottom"] <= b["top"] + 1
               or b["bottom"] <= a["top"] + 1 for a in panels for b in panels if a is not b)
    if width <= 720:
        assert "larger window" in develop.text("editor") and not develop.run(f"{FRAME}.getClientRects().length")
        return
    place, hub, editor, frame = boxes(develop, "#place-develop", "#hub", "#editor", "#code-frame")
    assert editor["height"] > 0.95 * boxes(develop, "#bench")[0]["height"] and frame["height"] > editor["height"] - 90  # the whole height
    assert editor["width"] > 0.5 * hub["width"] and hub["height"] < 100
    assert all(one["bottom"] <= place["bottom"] for one in panels)
    if width <= 1500:  # one column beside the editor, with everything in it
        develop.run("document.querySelector('#side-tabs [data-side=tools]').click()")
        assert seen(develop, "#git") and not develop.run("document.getElementById('explorer').getClientRects().length")
        assert all(one["height"] > 20 for one in boxes(develop, "#change", "#problems", "#testing", "#git"))


def names(tab) -> list[str]:  # noqa: F811
    return tab.run("[...document.querySelectorAll('#open-files li')].map(e => e.innerText.trim())")


def pick(tab, name: str, where: str = "#tree") -> None:  # noqa: F811
    tab.run(f"[...document.querySelectorAll('{where} button')].find(e => e.innerText.trim() === {json.dumps(name)}).click()")


def content(path) -> bytes:
    """Return a file, or nothing while KYRON replaces it at this very moment: Windows then lets nobody read it."""
    try:
        return path.read_bytes()
    except PermissionError:
        return b""


def opened(tab, name: str) -> None:  # noqa: F811
    """Open a file of the tree and wait until the editor shows it: it tells its place."""
    pick(tab, name)
    tab.until(f"document.querySelector('#open-files [data-now]')?.innerText.trim() === {json.dumps(name)}")
    tab.until(f"!{FRAME}.hidden && {FRAME}.getAttribute('src') === '/editor/'")
    into(tab)
    taken = []

    def typed() -> bool:  # measured: in the first half second after its start Brave may lose what is typed into a frame
        if not taken:
            tab.ask("Input.insertText", text="~")
            time.sleep(0.15)
            taken.extend([True] * (not tab.run("document.getElementById('save-file').disabled")))
        return bool(taken)
    assert until(typed)
    key(tab, "z", 90, ctrl=True)
    tab.until("document.getElementById('save-file').disabled")
    into(tab)


def into(tab) -> None:  # noqa: F811
    """Click into the text with the mouse, until the editor has the keyboard."""
    box = boxes(tab, "#code-frame")[0]
    tab.run("window.heard ??= (addEventListener('message', e => { if (e.data?.is === 'place') window.heard++; }), 0)")

    done = []

    def answers() -> bool:
        if done:
            return True
        for kind in ("mousePressed", "mouseReleased"):
            tab.ask("Input.dispatchMouseEvent", type=kind, x=box["left"] + 300, y=box["top"] + 200, button="left", clickCount=1)
        key(tab, "Home", 36, ctrl=True)
        time.sleep(0.1)
        tab.run("window.heard = 0")
        key(tab, "End", 35, ctrl=True)
        time.sleep(0.1)
        if tab.run("window.heard > 0 && document.activeElement.id === 'code-frame'"):
            done.append(True)  # the key itself has moved the cursor
        return bool(done)
    assert until(answers, 20)
    key(tab, "End", 35, ctrl=True)
    time.sleep(0.2)


def key(tab, name: str, number: int, ctrl: bool = False) -> None:  # noqa: F811
    for kind in ("rawKeyDown", "keyUp"):
        tab.ask("Input.dispatchKeyEvent", type=kind, key=name, code=f"Key{name.upper()}" if len(name) == 1 else name,
                windowsVirtualKeyCode=number, modifiers=2 if ctrl else 0)


def write(tab, text: str) -> None:  # noqa: F811
    tab.ask("Input.insertText", text=text)
    tab.until("!document.getElementById('save-file').disabled")


def test_a_file_is_opened_changed_and_saved(develop, work, site):  # noqa: F811
    assert develop.text("project-now") == "game" and develop.text("project-side") == "game"
    opened(develop, "main.py")
    assert develop.run("document.getElementById('save-file').disabled") and names(develop) == ["main.py"]
    write(develop, "# வணக்கம் EREN")
    assert "not saved" in develop.text("code-place") and develop.run("document.querySelectorAll('[data-unsaved]').length") == 1
    assert (work / "main.py").read_bytes() == b"x = 1\r\n"  # typing alone changes nothing on the disk
    key(develop, "s", 83, ctrl=True)
    assert until(lambda: content(work / "main.py") == "x = 1\r\n# வணக்கம் EREN".encode())
    develop.until("document.getElementById('save-file').disabled")
    write(develop, "!")
    develop.run("document.getElementById('save-file').click()")
    assert until(lambda: (work / "main.py").read_bytes().endswith("EREN!".encode()))
    key(develop, "z", 90, ctrl=True)
    develop.until("!document.getElementById('save-file').disabled")
    assert develop.run("[...document.querySelectorAll('#recent-files button')].map(e => e.innerText.trim())") == ["main.py"]
    assert site.eren.requests == []


def test_a_file_that_another_program_changed_is_not_written_over(develop, work):
    opened(develop, "main.py")
    write(develop, "mine")
    (work / "main.py").write_bytes(b"from VS Code\n")
    key(develop, "s", 83, ctrl=True)
    develop.until("document.getElementById('code-note').innerText.includes('changed by another program')")
    assert (work / "main.py").read_bytes() == b"from VS Code\n" and "not saved" in develop.text("code-place")
    develop.run("addEventListener('message', e => { if (e.data?.is === 'opened') window.loaded = true; })")
    develop.run("document.getElementById('note-act').click()")
    develop.until("window.loaded && document.getElementById('save-file').disabled && document.getElementById('code-note').hidden")
    into(develop)
    write(develop, "both")
    key(develop, "s", 83, ctrl=True)
    assert until(lambda: content(work / "main.py") == b"from VS Code\nboth")


def test_unsaved_text_is_never_closed_without_a_question(develop, work):
    opened(develop, "main.py")
    write(develop, "mine")
    develop.run("document.querySelector('#open-files .shut').click()")
    assert names(develop) == ["main.py"] and "not saved" in develop.text("code-note")
    develop.run("document.getElementById('note-no').click()")
    pick(develop, "main.py")  # opening it again keeps what was typed
    time.sleep(0.3)
    assert develop.run("document.querySelectorAll('[data-unsaved]').length") == 1
    assert develop.run("(e => { dispatchEvent(e); return e.defaultPrevented; })(new Event('beforeunload', {cancelable: true}))")
    develop.run("document.querySelector('#open-files .shut').click()")
    develop.run("document.getElementById('note-act').click()")
    assert names(develop) == [] and seen(develop, "#no-file") and (work / "main.py").read_bytes() == b"x = 1\r\n"
    assert not develop.run("(e => { dispatchEvent(e); return e.defaultPrevented; })(new Event('beforeunload', {cancelable: true}))")


def test_several_files_keep_their_own_text(develop, work):
    pick(develop, "levels")
    develop.until("document.querySelectorAll('#tree [data-file]').length === 2")
    opened(develop, "main.py")
    write(develop, "A")
    opened(develop, "one.txt")
    write(develop, "B")
    assert names(develop) == ["main.py", "one.txt"]
    develop.run("document.querySelector('#open-files button').click()")
    into(develop)
    key(develop, "s", 83, ctrl=True)
    assert until(lambda: content(work / "main.py") == b"x = 1\r\nA")
    assert (work / "levels" / "one.txt").read_bytes() == b"one\n"


def test_a_new_file_goes_into_the_chosen_folder(develop, work):
    pick(develop, "levels")
    develop.until("document.querySelectorAll('#tree [data-file]').length === 2")
    develop.run("document.getElementById('new-file').click()")
    assert "levels" in develop.text("file-where")
    submit = "document.getElementById('file-name').value = {}; document.getElementById('file-form').requestSubmit()"
    develop.run(submit.format("'one.txt'"))
    develop.until("document.getElementById('file-problem').innerText.includes('already')")
    develop.run(submit.format("'two.py'"))
    develop.until("document.querySelector('#open-files [data-now]')?.innerText.trim() === 'two.py'")
    assert (work / "levels" / "two.py").read_bytes() == b"" and not develop.run("document.getElementById('name-file').open")


def test_projects_are_chosen_made_and_taken_off_the_list(develop, work, tmp_path):
    submit = "document.getElementById('{0}').value = {1}; document.getElementById('{2}').requestSubmit()"
    develop.run("document.getElementById('choose-project').click()")
    develop.run(submit.format("add-folder", json.dumps("C:\\nowhere"), "add-project"))
    develop.until("document.getElementById('projects-problem').innerText.includes('no such folder')")
    develop.run(submit.format("new-name", "'space 7'", "new-project"))
    develop.until("document.getElementById('project-now').innerText === 'space 7'")
    assert (tmp_path / "work" / "Development" / "space 7").is_dir() and not develop.run("document.getElementById('projects').open")
    develop.until("document.getElementById('tree').innerText.includes('Nothing here yet')")
    develop.run("document.getElementById('choose-project').click()")
    develop.run("document.querySelector('#project-list li:last-child button').click()")
    develop.until("document.getElementById('project-now').innerText === 'game'")
    develop.until("document.querySelectorAll('#tree [data-file]').length === 1")
    develop.run("document.getElementById('choose-project').click()")
    develop.run("document.querySelector('#project-list li:first-child button:last-child').click()")
    develop.until("document.querySelectorAll('#project-list li').length === 1")
    assert work.is_dir() and develop.text("project-now") == "space 7"


def test_digits_in_the_windows_of_develop_do_not_change_the_workspace(develop):
    develop.run("document.getElementById('choose-project').click()")
    develop.run("document.getElementById('new-name').focus()")
    press(develop, "1")
    assert develop.run("document.body.dataset.place") == "develop"


def test_vscode_shows_the_same_line_but_only_of_saved_text(develop, site, work):  # noqa: F811
    opened(develop, "main.py")
    develop.run("document.getElementById('in-vscode').click()")
    assert until(lambda: len(site.shown) == 1) and site.shown[0] == (work.resolve(), work.resolve() / "main.py", 2)
    write(develop, "x")
    develop.run("document.getElementById('in-vscode').click()")
    develop.until("document.getElementById('code-note').innerText.includes('save first')")
    assert len(site.shown) == 1


def test_ctrl_k_leads_from_the_editor_to_the_conversation_and_back(develop):
    opened(develop, "main.py")
    write(develop, "kept")
    key(develop, "k", 75, ctrl=True)
    develop.until(MODE)
    assert develop.run("document.activeElement.id") == "text"
    press(develop, "k", ctrlKey=True)
    assert not develop.run(MODE) and develop.run("document.activeElement.id") == "code-frame"
    way(develop, "home")
    way(develop, "develop")
    assert names(develop) == ["main.py"] and "not saved" in develop.text("code-place")


def test_the_keyboard_is_in_the_editor_as_soon_as_a_file_is_open(develop, work):
    """Without a click: the frame must have the keyboard, not only look like it."""
    pick(develop, "main.py")
    develop.until("document.activeElement.id === 'code-frame'")

    def taken() -> bool:  # it may take a moment after the start of Brave, but never a click
        for kind in ("keyDown", "keyUp"):
            develop.ask("Input.dispatchKeyEvent", type=kind, key="q", windowsVirtualKeyCode=81, **({"text": "q"} if kind == "keyDown" else {}))
        time.sleep(0.2)
        return not develop.run("document.getElementById('save-file').disabled")
    assert until(taken, 15)
    develop.until("!document.getElementById('save-file').disabled")
    pick(develop, "levels")
    develop.until("document.querySelectorAll('#tree [data-file]').length === 2")
    pick(develop, "one.txt")
    develop.until("document.querySelector('#open-files [data-now]')?.innerText.trim() === 'one.txt'")
    time.sleep(0.5)
    write(develop, "at once ")
    key(develop, "s", 83, ctrl=True)
    assert until(lambda: content(work / "levels" / "one.txt") == b"at once one\n")


def test_wide_gives_nearly_the_whole_window_to_the_code(develop):
    opened(develop, "main.py")
    before = boxes(develop, "#code-frame")[0]
    develop.run("document.getElementById('wide').click()")
    after = boxes(develop, "#code-frame")[0]
    assert after["width"] > 1600 > before["width"] and not any(seen(develop, one) for one in ("#code-files", "#code-tools", "#missions h2"))
    way(develop, "home")
    assert seen(develop, "#missions h2")  # only for the code
    way(develop, "develop")
    develop.run("document.getElementById('wide').click()")
    assert boxes(develop, "#code-frame")[0]["width"] == before["width"] and seen(develop, "#missions h2")


def test_the_frame_is_locked(develop, site, brave):  # noqa: F811
    """Foreign code: it reaches neither KYRON's page nor its key, and can ask no server."""
    opened(develop, "main.py")
    assert develop.run(f"{FRAME}.contentDocument === null && {FRAME}.getAttribute('sandbox') === 'allow-scripts'")
    inside = brave.tab(site.address + "/editor/")  # the server's own rules hold also without the frame
    inside.until("document.readyState === 'complete' && typeof require === 'function'")
    assert inside.run("origin") == "null"
    assert inside.run("(() => { try { sessionStorage.x = 1; return 'open'; } catch { return 'blocked'; } })()") == "blocked"
    for address in (site.address + "/", site.address + "/api/code", "https://example.com/"):
        assert inside.run(f"fetch({json.dumps(address)}, {{mode: 'no-cors'}}).then(() => 'open', () => 'blocked')") == "blocked"


def test_what_the_frame_says_is_not_trusted(develop, work, site):  # noqa: F811
    opened(develop, "main.py")
    count = len(site.eren.asked_code)
    develop.run("for (const data of [{is: 'text', key: 1, text: 'x', version: 1}, {is: 'save'}, null, 'save', {is: 'constructor'}]) "
                "window.postMessage(data, '*')")  # not from the frame
    develop.run(f"dispatchEvent(new MessageEvent('message', {{source: {FRAME}.contentWindow, data: {{is: 'text', key: "
                "Number(document.querySelector('#tree [data-file]').dataset.file), text: 'unasked', version: 1}}))")
    develop.run("window.postMessage({is: 'changed', key: Number(document.querySelector('#tree [data-file]').dataset.file), dirty: true}, '*')")
    time.sleep(0.4)
    assert develop.run("document.getElementById('save-file').disabled")  # the page itself, or another one, is not the frame
    assert len(site.eren.asked_code) == count and (work / "main.py").read_bytes() == b"x = 1\r\n"


def test_names_are_shown_as_text(tab, work, site):  # noqa: F811
    (work / "a&b 'c' {d}.txt").write_bytes(b"<img src=x onerror=alert(1)>")
    way(tab, "develop")
    tab.until("document.querySelectorAll('#tree [data-file]').length === 2")
    pick(tab, "a&b 'c' {d}.txt")
    tab.until("document.querySelectorAll('#open-files li').length === 1")
    assert names(tab) == ["a&b 'c' {d}.txt"]


def test_the_editor_files_are_microsofts_own(site):  # noqa: F811
    lines = (EDITOR / "SOURCE.txt").read_text(encoding="utf-8").splitlines()
    noted = dict(reversed(line.split("  ")) for line in lines[lines.index("") + 1:])
    found = {path.relative_to(EDITOR).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in (EDITOR / "vs").rglob("*") if path.is_file()}
    assert found == noted and len(found) > 90 and "MIT" in (EDITOR / "LICENSE").read_text(encoding="utf-8")
    assert all(gate._EDITOR_FILE.fullmatch(f"/editor/{name}") for name in found)


def test_nothing_asks_the_internet_while_code_is_written(develop, site):  # noqa: F811
    opened(develop, "main.py")
    write(develop, "import os")
    asked = develop.run("performance.getEntriesByType('resource').map(e => e.name)")
    assert asked and all(one.startswith(site.address) for one in asked)
    for name in ("frame.js", "frame.html"):
        assert not re.search(r"https?://", (EDITOR / name).read_text(encoding="utf-8"))


def test_no_name_or_text_reaches_the_log(develop, work, caplog):
    caplog.set_level("DEBUG")
    opened(develop, "main.py")
    write(develop, "private words")
    key(develop, "s", 83, ctrl=True)
    assert until(lambda: b"private words" in (work / "main.py").read_bytes())
    assert "Request: code 200" in caplog.text
    assert not any(word in caplog.text for word in ("main.py", "private", "game", str(work), os.sep + "work"))


# -- running, testing, problems and Git (Web V2) -------------------------------------------------------


def click(tab, name: str) -> None:  # noqa: F811
    tab.until(f"!document.getElementById('{name}').disabled")
    tab.run(f"document.getElementById('{name}').click()")


def test_the_first_run_asks_and_then_the_output_stands_below_the_code(develop, work, site):  # noqa: F811
    (work / "main.py").write_text("print('வணக்கம் <b>EREN</b>')\n", encoding="utf-8")
    assert develop.run("document.getElementById('run-file').disabled")  # nothing is open yet
    opened(develop, "main.py")
    click(develop, "run-file")
    develop.until("document.getElementById('code-note').innerText.includes('not been allowed to run')")
    assert not seen(develop, "#code-output") and site.runs.state().what == ""
    develop.run("document.getElementById('note-act').click()")
    develop.until("document.getElementById('output-text').innerText.includes('<b>EREN</b>')")
    develop.until("document.getElementById('output-state').innerText.includes('ended well')")
    frame, output = boxes(develop, "#code-frame", "#code-output")
    assert frame["bottom"] <= output["top"] + 1 and frame["height"] > 1.5 * output["height"]
    develop.run("document.getElementById('close-output').click()")
    develop.run("document.getElementById('check-code').click()")
    time.sleep(0.5)
    assert not seen(develop, "#code-output")  # closed is closed, until the next run


def test_unsaved_text_is_saved_first_and_only_after_a_click(develop, work, site):  # noqa: F811
    site.eren.projects._projects.agree(site.eren.projects._projects.present()[0])
    opened(develop, "main.py")
    write(develop, "print(x + 41)")
    click(develop, "run-file")
    develop.until("document.getElementById('code-note').innerText.includes('not saved')")
    assert (work / "main.py").read_bytes() == b"x = 1\r\n" and site.runs.state().what == ""
    develop.run("document.getElementById('note-act').click()")
    develop.until("document.getElementById('output-text').innerText.trim() === '42'")
    assert (work / "main.py").read_bytes() == b"x = 1\r\nprint(x + 41)"


def test_an_endless_program_can_be_stopped_with_the_same_button(develop, work, site):  # noqa: F811
    site.eren.projects._projects.agree(site.eren.projects._projects.present()[0])
    (work / "main.py").write_text("import time\nfor n in range(1000):\n    print('round', n, flush=True)\n    time.sleep(0.05)\n")
    opened(develop, "main.py")
    click(develop, "run-file")
    develop.until("document.getElementById('output-text').innerText.includes('round 5')")
    assert develop.text("run-file") == "Stop" and develop.run("document.getElementById('run-tests').disabled")
    develop.run("document.getElementById('run-file').click()")
    develop.until("document.getElementById('output-state').innerText.includes('stopped')")
    develop.until("document.getElementById('run-file').innerText.trim() === 'Run'")
    assert not site.runs.running


def test_a_failed_test_leads_to_its_line(develop, work, site):  # noqa: F811
    site.eren.projects._projects.agree(site.eren.projects._projects.present()[0])
    (work / "levels" / "test_it.py").write_text("def test_good():\n    pass\n\ndef test_bad():\n    assert 1 == 2\n")
    click(develop, "run-tests")
    develop.until("document.getElementById('tests-said').innerText === '1 passed, 1 failed'")
    assert "test_it.py, line 5" in develop.text("problem-list")
    develop.run("document.querySelector('#problem-list button').click()")
    develop.until("document.getElementById('code-place').innerText.includes('test_it.py, line 5')")


def test_eren_shows_a_line_that_was_asked_for_in_the_conversation(develop, work, site):  # noqa: F811
    (work / "main.py").write_text("a = 1\n" * 90)
    way(develop, "home")
    assert "line 70" in site.eren.projects.answer("open main.py at line 70").message
    develop.until("document.body.dataset.place === 'develop' && document.getElementById('code-place').innerText.includes('main.py, line 70')")


def test_checking_and_git_tell_only_what_is_true(develop, work, site):  # noqa: F811
    develop.until("document.getElementById('git-said').innerText.includes('no Git repository')")
    (work / "bad.py").write_text("if x\n")
    click(develop, "check-code")
    develop.until("document.getElementById('problem-list').innerText.includes('bad.py, line 1')")
    assert develop.text("tests-said") == "Not run yet." and "none to show" in develop.text("commits-said")
