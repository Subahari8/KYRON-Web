"""Web CR-10 to CR-18 on the page: control, status and marks of a recording. OBS and EREN are stand-ins."""

from __future__ import annotations

import base64
import time

import pytest

from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401

STATUS = {"active": False, "paused": False, "milliseconds": 0, "size": 0, "free": 200 * 1024 ** 3, "lost": 0, "pictures": 100, "rate": 60.0, "processor": 1.5, "memory": 300 * 1024 ** 2, "width": 1920, "height": 1080, "scene": "Quokka <b>scene</b>"}
VIEW = {"told": "", "ask": "", "ready": False, "keys": {"start": "F10", "stop": "F10", "stream": "F9", "mark": "F7"}, "on": True, "open": True, "problem": "", "status": STATUS, "project": "", "marks": [], "recordings": []}


class Own:
    def __init__(self) -> None:
        self.now, self.did, self.next = dict(VIEW), [], {}

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        if what in self.next:
            self.now = self.next[what]
        return self.now

    def records(self, **more) -> dict:
        status = {key: more.pop(key) for key in list(more) if key in STATUS}
        return {**VIEW, "status": {**STATUS, "active": True, "milliseconds": 65_000, "size": 50 * 1024 ** 2, **status}, **more}


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    one = site.eren.own_recording = Own()
    way(tab, "record")
    tab.until("document.getElementById('rec-state').textContent === 'Ready'")
    return one


def text(tab, name: str) -> str:  # noqa: F811
    return tab.run(f"document.getElementById('{name}').textContent")


def click(tab, name: str) -> None:  # noqa: F811
    tab.run(f"document.getElementById('{name}').click()")


def test_ready_shows_real_values(tab, own):  # noqa: F811
    assert [text(tab, name) for name in ("rec-scene", "rec-shape", "rec-free", "rec-room", "rec-fps", "rec-cpu", "rec-ram", "rec-next")] == [
        "Quokka <b>scene</b>", "1920 x 1080", "200 GB free", "200 GB", "60", "1.5 %", "300 MB", "Get ready to record"]
    assert text(tab, "rec-time") == "None" and text(tab, "rec-lost") == "Not measured" and tab.run("document.getElementById('rec-sign').hidden && document.getElementById('rec-mark').disabled")


def test_a_question_needs_a_second_press(tab, own):  # noqa: F811
    own.next = {"start": {**VIEW, "status": None, "open": False, "ask": "open", "told": "Shall I open it?"}, "start open": own.records(told="Recording now.")}
    click(tab, "rec-start")
    tab.until("document.querySelector('#rec-start span').textContent === 'Yes'")
    assert "start open" not in own.did and text(tab, "rec-told") == "Shall I open it?"
    click(tab, "rec-main")
    tab.until("document.getElementById('rec-state').textContent === 'Recording'")
    assert own.did.count("start open") == 1 and text(tab, "rec-told") == "Recording now."


def test_ready_shows_the_key_and_can_be_cancelled(tab, own):  # noqa: F811
    assert text(tab, "rec-main") == "Get ready"
    own.next = {"start": {**VIEW, "ready": True, "told": "Ready for recording."}, "cancel": dict(VIEW)}
    click(tab, "rec-start")
    tab.until("document.getElementById('rec-next').textContent === 'Press F10 to start'")
    assert "F9 starts a live stream" in text(tab, "rec-hint") and text(tab, "rec-main") == "Start" and text(tab, "rec-pause") == "Cancel" and tab.run("document.getElementById('rec-mark').disabled")
    tab.until("!document.getElementById('rec-pause').disabled")
    click(tab, "rec-pause")
    tab.until("document.getElementById('rec-next').textContent === 'Get ready to record'")
    assert "cancel" in own.did


def test_while_it_records_everything_can_be_done(tab, own):  # noqa: F811
    own.now = own.records(project="Zebra", marks=[{"at": 12_000, "kind": "mark", "note": "a <i>note</i>"}, {"at": 20_000, "kind": "private", "note": ""}], lost=2)
    tab.until("document.getElementById('rec-state').textContent === 'Recording'")
    assert text(tab, "rec-time").startswith("1:0") and text(tab, "rec-sign").startswith("Recording 1:0") and text(tab, "rec-project") == "Zebra" and text(tab, "rec-lost") == "2 (2.0 %)"
    assert tab.run("[...document.querySelectorAll('#rec-marks li')].map(e => e.textContent)") == ["0:20Private from here", "0:12a <i>note</i>"] and text(tab, "rec-private") == "Private end"
    tab.run("document.getElementById('rec-note').value = 'boss won'")
    for name, what in (("rec-mark", "mark boss won"), ("rec-flag", "mark"), ("rec-private", "public"), ("rec-pause", "pause"), ("rec-main", "stop")):
        click(tab, name)
        assert until(lambda: what in own.did), what
        tab.until("!document.getElementById('rec-main').disabled")
    own.now = own.records(paused=True)
    tab.until("document.getElementById('rec-state').textContent === 'Paused'")
    click(tab, "rec-pause")
    assert until(lambda: "go on" in own.did)


def test_the_preview_is_drawn_and_goes_away(tab, own, site):  # noqa: F811
    assert not tab.run("!!document.querySelector('#rec-screen canvas')")
    site.eren.pictures = {0: base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")}
    tab.until("!!document.querySelector('#rec-screen canvas')")
    assert seen(tab, "#rec-screen canvas") and tab.run("document.querySelectorAll('#rec-screen canvas').length") == 1
    way(tab, "learn")
    time.sleep(1.0)
    before = len(site.eren.pictured)
    time.sleep(1.8)
    assert len(site.eren.pictured) == before  # nobody looks
    way(tab, "record")
    assert until(lambda: len(site.eren.pictured) > before)
    own.now = {**VIEW, "status": None}
    tab.until("!document.querySelector('#rec-screen canvas')")


def test_the_name_of_the_project_is_asked_on_the_page(tab, own):  # noqa: F811
    own.next = {"start": {**VIEW, "ask": "name", "told": "What is the name?"}, "for <b>Emu</b> tour": {**VIEW, "ready": True, "project": "<b>Emu</b> tour"}}
    click(tab, "rec-start")
    tab.until("document.getElementById('rec-mark').textContent === 'Use this name'")
    assert text(tab, "rec-private") == "Without a project" and tab.run("document.getElementById('rec-note').placeholder") == "Name of the project"
    click(tab, "rec-main")
    assert tab.run("document.activeElement.id") == "rec-note" and own.did.count("start") == 1
    tab.run("document.getElementById('rec-note').value = '<b>Emu</b> tour'")
    click(tab, "rec-mark")
    tab.until("document.getElementById('rec-next').textContent === 'Press F10 to start'")
    assert text(tab, "rec-project") == "<b>Emu</b> tour" and text(tab, "rec-mark") == "Mark this"


def test_a_long_press_is_not_lost_while_the_page_asks_again(tab, own):  # noqa: F811
    own.now = {**VIEW, "recordings": [{"number": 7, "name": "Emu 1", "started": "2026-12-27T21:00:00+05:30", "milliseconds": 5000, "size": 5000, "found": True, "project": "Emu", "marks": 0}]}
    tab.until("document.querySelectorAll('#rec-list button').length === 1")
    x, y = tab.run("(r => [r.x + r.width / 2, r.y + r.height / 2])(document.querySelector('#rec-list button').getBoundingClientRect())")
    asked = own.did.count("show")
    tab.ask("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
    assert until(lambda: own.did.count("show") >= asked + 2, 6)
    tab.ask("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=1)
    assert until(lambda: "folder 7" in own.did) and "Emu 1: 0:05" in tab.run("document.querySelector('#rec-list li').textContent")


def test_the_sign_is_on_every_page(tab, own, site):  # noqa: F811
    own.now = own.records()
    tab.until("!document.getElementById('rec-sign').hidden")
    way(tab, "learn")
    time.sleep(1.2)  # it is drawn twice a second
    assert seen(tab, "#rec-sign")
    own.now = dict(VIEW)
    tab.until("document.getElementById('rec-sign').hidden", 8)


def test_a_problem_is_told_and_nothing_is_claimed(tab, own):  # noqa: F811
    own.now = {**VIEW, "status": None, "problem": "OBS does not accept the stored password."}
    tab.until("document.getElementById('rec-state').textContent === 'Please look at OBS'")
    assert text(tab, "rec-hint") == "OBS does not accept the stored password." and text(tab, "rec-cpu") == "Not measured" and tab.run("document.getElementById('rec-pause').disabled")


def test_the_recordings_are_listed(tab, own):  # noqa: F811
    one = {"number": 7, "started": "2026-12-27T21:00:00+05:30", "milliseconds": 3_725_000, "size": 5 * 1024 ** 3, "found": True, "project": "<b>Z</b>", "marks": 2}
    own.now = {**VIEW, "recordings": [one, {**one, "number": 6, "found": False, "marks": 0, "project": ""}]}
    tab.until("document.querySelectorAll('#rec-list li').length === 2")
    assert seen(tab, "#rec-list li") and seen(tab, "#rec-list button") and text(tab, "rec-told") == "OBS Studio is connected."
    assert ": 1:02:05, 5.0 GB, 2 marks, <b>Z</b>" in tab.run("document.querySelector('#rec-list li').textContent") and tab.run("document.querySelectorAll('#rec-list button').length") == 1
    tab.run("document.querySelector('#rec-list button').click()")
    assert until(lambda: "folder 7" in own.did)


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    long = "A rather long name of something that does not fit into its box at all"
    row = {"number": 1, "started": "2026-12-27T21:00:00+05:30", "milliseconds": 3_725_000, "size": 5 * 1024 ** 3, "found": True, "project": long, "marks": 12}
    own.now = own.records(scene=long, project=long, milliseconds=36_000_000, marks=[{"at": n * 1000, "kind": "mark", "note": long} for n in range(30)], recordings=[{**row, "number": n} for n in range(20)])
    size(tab, width, height)
    tab.until("document.querySelectorAll('#rec-marks li').length === 30")
    time.sleep(0.2)
    if width > 1240:
        assert seen(tab, "#rec-list li") and tab.run("(e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('missions'))")
    assert tab.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-record'))")
    assert tab.run("[...document.querySelectorAll('#place-record .row > section, #place-record .fact')].filter(e => e.getClientRects().length && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)).map(e => [e.innerText.slice(0, 30), e.scrollWidth - e.clientWidth, e.scrollHeight - e.clientHeight])") == []
