"""Web V3 on the page: what EREN writes is shown in Develop, and the user can give copies of files."""

from __future__ import annotations

import base64
import json
import time

import pytest

from eren.core.contracts import FacadeState, FacadeStatus
from tests.webui.test_develop import FRAME, work  # noqa: F401
from tests.webui.test_page import SIZES, boxes, brave, seen, site, size, tab, until, way  # noqa: F401
from webui import gate
from webui.gate import Refused

VIEW = {"name": "joke box", "does": ["It shows a joke.", "<b>You</b> see it."], "step": "", "working": False, "version": 2, "versions": 3, "files": 0, "key": 77}


class Shown:
    """What ``eren.core.web_programs`` would say."""

    def __init__(self) -> None:
        self.now, self.did, self.given, self.why = dict(VIEW), [], [], ""

    def view(self) -> dict:
        return self.now

    def do(self, word: str) -> dict:
        self.did.append(word)
        return {"told": "It is as before."} if word == "back" else {}

    def give(self, program: int, name: str, content: bytes) -> dict:
        self.given.append((program, name, content))
        return {"problem": self.why} if self.why else {"name": name}


@pytest.fixture
def programs(work, site):  # noqa: F811
    made = site.eren.projects.programs = Shown()
    site.eren.give_file = made.give
    made.tell = lambda **more: (made.now.update(more), site.runs._tell())
    return made


def test_the_panel_shows_the_program_and_what_is_being_done(tab, programs):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.getElementById('program-name').textContent === 'joke box'")
    assert tab.text("program-version") == "Version 2 of 3" and "<b>You</b> see it." in tab.text("program-does") and not seen(tab, "#program-none") and seen(tab, "#give-files")
    programs.tell(step="Writing it (1 of 4)", working=True)
    tab.until("document.getElementById('program-step').textContent === 'Writing it (1 of 4) …'")
    assert tab.run("[...document.querySelectorAll('#program-ways button')].every(e => e.disabled)")
    programs.tell(name="", does=[], step="", working=False, key=0, version=0)
    tab.until("document.getElementById('program-ways').hidden")
    assert seen(tab, "#program-none") and tab.text("program-version") == ""


def test_what_eren_opens_is_shown_whichever_answer_is_quicker(tab, site, work):  # noqa: F811
    """The Owner's test of 2026-12-27: Develop was opened for the first time, and the program stayed closed."""
    control = site.eren.projects
    project = control.do("show")["projects"][0]["key"]
    key = next(line["key"] for line in control.do(f"folder {project}")["lines"] if line["name"] == "main.py")
    real, asked = site.eren.code, []

    def slow_first(what: str) -> dict:
        if what == "results":
            asked.append(what)
            if len(asked) == 1:
                time.sleep(0.7)
        return real(what)
    site.eren.code = slow_first
    control.show(key)
    site.runs._tell()
    assert until(lambda: len(asked) == 1)
    site.eren.go_to("develop")
    tab.until("document.querySelector('#open-files [data-now]')?.innerText.trim() === 'main.py'")
    assert len(asked) >= 2


def test_a_file_that_comes_with_the_place_is_opened_also_if_nothing_else_is_told(tab, site, work):  # noqa: F811
    control = site.eren.projects
    project = control.do("show")["projects"][0]["key"]
    key = next(line["key"] for line in control.do(f"folder {project}")["lines"] if line["name"] == "main.py")
    site.eren.go_to(f"develop/{key}")
    tab.until("document.querySelector('#open-files [data-now]')?.innerText.trim() === 'main.py'")
    assert tab.run("document.body.dataset.place") == "develop"


def test_the_buttons_say_what_they_do(tab, programs):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.getElementById('program-name').textContent === 'joke box' && !document.getElementById('program-back').disabled")
    tab.run("document.getElementById('program-back').click()")
    tab.until("document.getElementById('program-told').textContent === 'It is as before.'")
    tab.run("document.getElementById('program-folder').click()")
    assert until(lambda: programs.did == ["back", "folder"])
    programs.tell(version=1)
    tab.until("document.getElementById('program-back').disabled")


def choose(tab, files: dict[str, bytes]) -> None:  # noqa: F811
    made = json.dumps([[name, base64.b64encode(content).decode()] for name, content in files.items()])
    tab.run(f"(all => {{ const box = new DataTransfer(); for (const [name, text] of all) box.items.add(new File([Uint8Array.from(atob(text), e => e.charCodeAt(0))], name));"
            f"const field = document.getElementById('given'); field.files = box.files; field.dispatchEvent(new Event('change')); }})({made})")


def test_copies_of_chosen_files_go_into_the_program(tab, programs):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.getElementById('program-name').textContent === 'joke box'")
    large = bytes(range(256)) * 12_000  # three megabytes, as a photo
    choose(tab, {"photo one.jpg": large, "வணக்கம்.txt": b"a\nb"})
    tab.until("document.getElementById('program-told').textContent.startsWith('2 files copied')")
    assert programs.given == [(77, "photo one.jpg", large), (77, "வணக்கம்.txt", b"a\nb")]
    programs.why = "The program has as many files as it can get."
    choose(tab, {"c.txt": b"c", "d.txt": b"d"})
    tab.until("document.getElementById('program-told').textContent.startsWith('0 of 2 files copied.')")
    assert "as many files" in tab.text("program-told") and len(programs.given) == 3


@pytest.mark.parametrize("width, height", SIZES)
def test_the_panel_has_its_place(tab, programs, width, height):  # noqa: F811
    size(tab, width, height)
    way(tab, "develop")
    if width <= 720:
        return
    tab.run("document.querySelector('#side-tabs [data-side=tools]').click()")
    panel, problems = boxes(tab, "#change", "#problems")
    assert panel["height"] > 60 and panel["bottom"] <= problems["top"] + 1 and tab.run("(e => e.scrollWidth <= e.clientWidth)(document.getElementById('change'))")


def test_the_gate_for_a_file(monkeypatch):
    door = gate.Gate(gate.SignIn())
    with monkeypatch.context() as small:
        small.setattr(gate, "MAX_FILE", 3)
        assert door.file(b"12 a\nabc")[2] == b"abc"
        with pytest.raises(Refused) as refused:
            door.file(b"12 a\nabcd")
        assert refused.value.status == 413
    assert door.file(b"12 a b.jpg\n\x00\xff\n") == (12, "a b.jpg", b"\x00\xff\n") and door.file(b"12 a\n") == (12, "a", b"")
    for wrong in (b"", b"12 a.jpg", b"0 a\nx", b"a b\nx", b"12 \nx", b"12 a\x07\nx", b"12 \xff\nx", b"12 " + b"a" * 300 + b"\nx"):
        with pytest.raises(Refused):
            door.file(wrong)
    key = "X-KYRON-Key", door._sign_in.exchange(door._sign_in.new_code())
    head = [("Host", gate.HOST), ("Origin", gate.ORIGIN), key]
    kind = "Content-Type", "application/octet-stream"
    assert door.admit("POST", "/api/give", [*head, kind, ("Content-Length", str(gate.MAX_FILE))]).length == gate.MAX_FILE
    for headers, status in (([*head, kind, ("Content-Length", str(2 * gate.MAX_FILE))], 413), ([*head, ("Content-Type", "application/json"), ("Content-Length", "5")], 415),
                            ([*head[:2], kind, ("Content-Length", "5")], 401), ([head[0], key, kind, ("Content-Length", "5")], 403)):
        with pytest.raises(Refused) as refused:
            door.admit("POST", "/api/give", headers)
        assert refused.value.status == status


# -- Web V4: tabs and what EREN changes ------------------------------------------------------------------------------------


def opened(tab, name: str) -> None:  # noqa: F811
    tab.run(f"[...document.querySelectorAll('#tree button, #recent-files button')].find(e => e.innerText.trim() === {json.dumps(name)}).click()")
    tab.until(f"document.querySelector('#open-files [data-now]')?.innerText.trim() === {json.dumps(name)}")


def test_kyron_knows_the_tabs_and_the_one_in_front(tab, work, site):  # noqa: F811
    (work / "words.py").write_text("HELLO = 1\n")
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.querySelectorAll('#tree [data-file]').length === 2")
    control, projects = site.eren.projects, site.eren.projects._projects
    opened(tab, "main.py")
    opened(tab, "words.py")
    assert until(lambda: projects.way(projects.present()[1]) == "words.py" and len(control.tabs) == 2)
    tab.run("[...document.querySelectorAll('#open-files li')].find(e => e.innerText.trim() === 'main.py').querySelector('button').click()")
    assert until(lambda: projects.way(projects.present()[1]) == "main.py")
    for number in range(6):  # quickly, one after the other: the last choice counts
        tab.run(f"[...document.querySelectorAll('#open-files li')].find(e => e.innerText.trim() === '{'main.py' if number % 2 else 'words.py'}').querySelector('button').click()")
    time.sleep(0.6)
    assert projects.way(projects.present()[1]) == "main.py"
    control.touched([key for key, _ in control.tabs])  # tabs that renew themselves are not in front by that
    time.sleep(0.6)
    assert projects.way(projects.present()[1]) == "main.py"
    tab.run("[...document.querySelectorAll('#open-files li')].find(e => e.innerText.trim() === 'words.py').querySelector('.shut').click()")
    assert until(lambda: [projects.way(key) for key, _ in control.tabs] == ["main.py"])


def test_open_tabs_show_what_eren_has_changed_and_a_deleted_file_is_closed(tab, work, site):  # noqa: F811
    (work / "words.py").write_text("HELLO = 1\n")
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.until("document.querySelectorAll('#tree [data-file]').length === 2")
    control, projects = site.eren.projects, site.eren.projects._projects
    opened(tab, "words.py")
    opened(tab, "main.py")
    keys = {projects.way(key): key for key, _ in control.tabs} if until(lambda: len(control.tabs) == 2) else {}
    (work / "main.py").write_bytes(b"changed_by_eren = 1\n")
    (work / "words.py").unlink()
    control.touched(keys.values())
    tab.until("document.querySelectorAll('#open-files li').length === 1 && document.querySelectorAll('#tree [data-file]').length === 1")
    in_editor = (f"new Promise(done => {{ const hear = event => {{ if (event.data?.is === 'text') {{ removeEventListener('message', hear); done(event.data.text); }} }};"
                 f"addEventListener('message', hear); setTimeout(() => done(''), 1500); {FRAME}.contentWindow.postMessage({{do: 'text', key: {keys['main.py']}}}, '*'); }})")
    assert until(lambda: tab.run(in_editor) == "changed_by_eren = 1\n") and not tab.run("document.querySelector('#open-files [data-unsaved]')")


def test_a_project_of_the_user_gets_no_button_for_copies(tab, programs):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    programs.tell(ours=False, front="words.py")
    tab.until("document.getElementById('give-files').hidden && document.getElementById('program-front').textContent === 'In front: words.py'")
    assert seen(tab, "#program-folder") and seen(tab, "#program-back")


def test_the_panel_of_eren_follows_the_tab(tab, work, site):  # noqa: F811
    """The Owner's test of 2026-12-27: after another tab was chosen the panel still showed the program before."""
    from eren.core.web_programs import ProgramControl
    from eren.engines.programs import Programs
    control, projects = site.eren.projects, site.eren.projects._projects
    place = projects.programs_place(make=True)
    for name in ("snake game", "photo list"):
        (place / name).mkdir()
        (place / name / "main.py").write_text("print(1)\n")
    writer = control.programs = ProgramControl(Programs(projects), site.runs, control, None, lambda: False)
    site.eren.code_news = lambda: control.news + writer.news
    writer.changed = lambda: site.messages.on_status(site.eren.status())
    for name in ("photo list", "snake game"):
        control.do(f"open {projects.program_key(name)}")
    projects.shown(projects.program_key("snake game"))
    size(tab, 1920, 1080)
    way(tab, "develop")
    for name in ("photo list", "snake game"):
        tab.until(f"[...document.querySelectorAll('#recent-files button')].some(e => e.innerText.trim() === '{name}')")
        tab.run(f"[...document.querySelectorAll('#recent-files button')].find(e => e.innerText.trim() === '{name}').click()")
        tab.until(f"document.getElementById('program-name').textContent === '{name}'")
    for name in ("photo list", "snake game", "photo list"):
        tab.run(f"[...document.querySelectorAll('#open-files li')].find(e => e.innerText.trim() === '{name}').querySelector('button').click()")
        tab.until(f"document.getElementById('program-name').textContent === '{name}'")
        assert tab.text("program-front") == ""  # every program has a main.py, so its name tells nothing
        assert f"• {name}, in front" in writer.answer("which files are open").message


def test_a_program_that_was_brought_back_is_in_the_list_again(tab, work, site):  # noqa: F811
    """The Owner's test of 2026-12-27: it was there again, but not among the project files."""
    from eren.core.web_programs import ProgramControl
    from eren.engines.programs import Programs
    control, projects = site.eren.projects, site.eren.projects._projects
    place = projects.programs_place(make=True)
    for name in ("snake game", "photo list 2"):
        (place / name).mkdir()
        (place / name / "main.py").write_text("print(1)\n")
    writer = control.programs = ProgramControl(Programs(projects), site.runs, control, None, lambda: False)
    site.eren.code_news = lambda: control.news + writer.news
    writer.changed = lambda: site.messages.on_status(site.eren.status())
    projects.shown(projects.program_key("photo list 2"))
    size(tab, 1920, 1080)
    way(tab, "develop")
    listed = "[...document.querySelectorAll('#tree button')].map(e => e.innerText.trim())"
    tab.until(f"{listed}.includes('photo list 2')")
    assert until(lambda: control.place == "develop")
    writer.answer("delete photo list 2")
    writer.answer("yes")
    tab.until(f"!{listed}.includes('photo list 2') && {listed}.includes('snake game')")
    writer.answer("bring back photo list 2")
    tab.until(f"{listed}.includes('photo list 2') && document.querySelector('#open-files [data-now]')?.innerText.trim() === 'photo list 2'")
    way(tab, "learn")
    assert until(lambda: control.place == "other")
    for name in ("develop", "learn", "develop", "system", "develop"):  # quickly: the last one counts
        way(tab, name)
    time.sleep(0.6)
    assert control.place == "develop"
