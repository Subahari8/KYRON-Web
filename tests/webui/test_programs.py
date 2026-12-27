"""Web V3 on the page: what EREN writes is shown in Develop, and the user can give copies of files."""

from __future__ import annotations

import base64
import json

import pytest

from eren.core.contracts import FacadeState, FacadeStatus
from tests.webui.test_develop import work  # noqa: F401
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
