"""Web NO-1 to NO-4 on the page: writing, finding and collecting notes. What is typed is never lost."""

from __future__ import annotations

import json
import time

import pytest

from eren.core.contracts import FacadeStatus
from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401


def note(key: int, title: str, text: str = "", **more) -> dict:
    return {"key": key, "title": title, "text": text, "mark": f"m{len(text)}", "changed": 1790000000.0 + key, "versions": 1, "related": [], **more}


class Own:
    """What ``eren.core.web_notes`` would say."""

    def __init__(self, eren) -> None:
        self.eren, self.did, self.refuses, self.lost = eren, [], "", False
        self.notes = {1: note(1, "Tips <b>x</b>", "use yellow", versions=2, related=[2]), 2: note(2, "Border", "black"), 3: note(3, "Milk", "buy")}
        self.collections = [{"number": 7, "name": "Editing", "notes": [1], "files": [{"key": 21, "name": "red.png", "kind": "Images"}]}]
        self.removed = ["Old <i>one</i>"]

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        if self.lost:
            raise RuntimeError("lost")
        word, _, rest = what.partition(" ")
        more: dict = {}
        if self.refuses and word != "show":
            return {"told": self.refuses, "problem": True, **self.view()}
        if word == "open":
            more = {"open": self.notes[int(rest)]}
        elif word == "save":
            data = json.loads(rest)
            self.notes[data["key"]] = {**self.notes[data["key"]], "text": data["text"], "mark": f"m{len(data['text'])}", "changed": self.notes[data["key"]]["changed"] + 100, "versions": 2}
            more = {"open": self.notes[data["key"]]}
        elif word == "new":
            self.notes[9] = note(9, "New note")
            more = {"open": self.notes[9]}
        elif word == "find":
            more = {"found": [3, 2]}
        elif word == "remove":
            self.notes.pop(int(rest))
            more = {"open": None}
        elif word == "rename":
            key, _, title = rest.partition(" ")
            self.notes[int(key)]["title"] = title
            more = {"open": self.notes[int(key)]}
        return {"told": "", **more, **self.view()}

    def view(self) -> dict:
        shown = [{"key": one["key"], "title": one["title"], "changed": one["changed"], "size": 1, "begins": one["text"]} for one in self.notes.values()]
        return {"notes": shown, "collections": self.collections, "removed": self.removed}

    def tell(self) -> None:
        self.eren.notes_number = getattr(self.eren, "notes_number", 0) + 1
        for observer in list(self.eren.observers):
            observer.on_status(FacadeStatus(self.eren.state))


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    one = site.eren.own_notes = Own(site.eren)
    way(tab, "learn")
    tab.run("document.getElementById('tab-notes').click()")
    one.tell()
    tab.until("document.querySelectorAll('#jot-list button').length === 3")
    return one


def click(tab, selector: str) -> None:  # noqa: F811
    tab.run(f"document.querySelector({json.dumps(selector)}).click()")


def opened(tab, key: int) -> None:  # noqa: F811
    click(tab, f"#jot-list [data-at=note{key}]")
    tab.until("!document.getElementById('jot-text').hidden")


def typed(tab, text: str) -> None:  # noqa: F811
    tab.run(f"(() => {{ const e = document.getElementById('jot-text'); e.value = {json.dumps(text)}; e.dispatchEvent(new Event('input', {{bubbles: true}})); }})()")


def saved(own: Own) -> list[dict]:
    return [json.loads(one[5:]) for one in own.did if one.startswith("save ")]


def test_everything_is_shown_as_text(tab, own):  # noqa: F811
    assert "Tips <b>x</b>" in tab.text("jot-list") and tab.text("jot-collections").startswith("Editing (2)") and "Old <i>one</i>" in tab.text("jot-removed")
    opened(tab, 1)
    assert tab.run("[document.getElementById('jot-title').value, document.getElementById('jot-text').value]") == ["Tips <b>x</b>", "use yellow"] and "Border" in tab.text("jot-related")
    assert tab.run("document.querySelector('#jot-collections input').checked") and "Tips <b>x</b>" in tab.text("jot-newest")
    assert until(lambda: '"tab":"notes","folder":"","item":1' in own.eren.asked_home[-1]) and "Tips" not in "".join(one for one in own.eren.asked_home if one.startswith("at "))


def test_a_text_is_saved_by_the_button_the_keys_and_when_another_note_is_opened(tab, own):  # noqa: F811
    opened(tab, 1)
    assert tab.run("document.getElementById('jot-save').disabled")
    typed(tab, "one")
    click(tab, "#jot-save")
    assert until(lambda: saved(own)[-1:] == [{"key": 1, "mark": "m10", "text": "one"}])
    tab.until("document.getElementById('jot-told').textContent === 'Saved.' && document.getElementById('jot-save').disabled")
    typed(tab, "two!")
    tab.run("document.getElementById('jot-text').focus()")
    for kind in ("rawKeyDown", "keyUp"):
        tab.ask("Input.dispatchKeyEvent", type=kind, key="s", code="KeyS", windowsVirtualKeyCode=83, modifiers=2)
    assert until(lambda: saved(own)[-1] == {"key": 1, "mark": "m3", "text": "two!"})
    tab.until("document.getElementById('jot-save').disabled")
    typed(tab, "three")
    click(tab, "#jot-list [data-at=note2]")
    tab.until("document.getElementById('jot-title').value === 'Border'")
    assert saved(own)[-1]["text"] == "three" and saved(own)[-1]["key"] == 1
    typed(tab, "black!")
    way(tab, "home")
    assert until(lambda: saved(own)[-1] == {"key": 2, "mark": "m5", "text": "black!"})


@pytest.mark.parametrize("lost", [False, True])
def test_what_is_typed_stays_if_it_cannot_be_saved(tab, own, lost):  # noqa: F811
    opened(tab, 1)
    typed(tab, "precious")
    own.lost, own.refuses = lost, "" if lost else "This note was changed meanwhile."
    click(tab, "#jot-list [data-at=note2]")
    tab.until("document.getElementById('jot-told').hasAttribute('data-problem')")
    assert tab.run("[document.getElementById('jot-title').value, document.getElementById('jot-text').value]") == ["Tips <b>x</b>", "precious"]
    assert ("not saved" if lost else "changed meanwhile") in tab.text("jot-told") and not tab.run("document.getElementById('jot-save').disabled")


def test_what_eren_changes_is_shown_but_never_over_what_is_typed(tab, own):  # noqa: F811
    opened(tab, 1)
    own.notes[1] = {**own.notes[1], "text": "by EREN", "changed": 1800000000.0}
    own.tell()
    tab.until("document.getElementById('jot-text').value === 'by EREN'")
    typed(tab, "mine")
    own.notes[1] = {**own.notes[1], "text": "again", "changed": 1800000009.0}
    own.tell()
    tab.until("document.getElementById('jot-told').textContent.includes('changed meanwhile')")
    assert tab.run("document.getElementById('jot-text').value") == "mine"
    own.notes.pop(1)
    own.tell()
    tab.until("document.getElementById('jot-told').textContent.includes('was removed')")
    assert tab.run("document.getElementById('jot-text').value") == "mine"


def test_a_new_note_another_name_and_the_text_before(tab, own):  # noqa: F811
    click(tab, "#jot-new")
    tab.until("document.activeElement.id === 'jot-title'")
    tab.run("(() => { const e = document.getElementById('jot-title'); e.value = ' Better '; e.dispatchEvent(new Event('change')); })()")
    assert until(lambda: "rename 9 Better" in own.did)
    opened(tab, 1)
    tab.until("document.getElementById('jot-title').value === 'Tips <b>x</b>'")
    click(tab, "#jot-undo")
    assert until(lambda: own.did[-1] == "undo 1")


def test_removing_needs_a_second_press(tab, own):  # noqa: F811
    opened(tab, 1)
    click(tab, "#jot-remove")
    tab.until("document.getElementById('jot-remove').textContent === 'Press again'")
    assert "remove 1" not in own.did
    click(tab, "#jot-remove")
    tab.until("document.getElementById('jot-text').hidden")
    assert "remove 1" in own.did
    click(tab, "#jot-collections [data-at=away7]")
    time.sleep(0.2)
    assert "forget 7" not in own.did and "stay" in tab.text("jot-told")
    click(tab, "#jot-collections [data-at=away7]")
    assert until(lambda: "forget 7" in own.did)
    click(tab, "#jot-removed button")
    assert until(lambda: "back Old <i>one</i>" in own.did)


def test_collections_and_searching(tab, own):  # noqa: F811
    opened(tab, 2)
    tab.until("document.getElementById('jot-title').value === 'Border'")
    click(tab, "#jot-collections input")
    assert until(lambda: "collect 2 Editing" in own.did)
    click(tab, "#jot-collections .name")
    assert tab.text("jot-only").startswith("Collection: Editing") and tab.run("[...document.querySelectorAll('#jot-list button')].map(e => e.title)") == ["Tips <b>x</b>", "red.png"]
    click(tab, "#jot-list [data-at=file0]")
    assert until(lambda: getattr(own.eren, "items", []) == [(21, False)])
    click(tab, "#jot-every")
    tab.run("(() => { const e = document.getElementById('jot-find'); e.value = 'mil'; e.dispatchEvent(new Event('input')); })()")
    tab.until("document.querySelectorAll('#jot-list button').length === 2")
    assert "find mil" in own.did and tab.run("document.querySelector('#jot-list button').title") == "Milk"
    tab.run("(() => { document.getElementById('jot-collection').value = 'Cuts'; })()")
    click(tab, "#jot-collect button")
    assert until(lambda: "collection Cuts" in own.did)


def test_eren_can_open_a_note(tab, own, site):  # noqa: F811
    way(tab, "home")
    site.eren.go_to("learn/notes/3")
    tab.until("document.body.dataset.place === 'learn' && !document.getElementById('notes').hidden && document.getElementById('jot-title').value === 'Milk'")


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    for number in range(10, 60):
        own.notes[number] = note(number, f"A rather long name of a note with the number {number} and more", "words " * 40)
    own.notes[1] = {**own.notes[1], "text": "A line of a long note.\n" * 200, "related": list(range(10, 15)), "changed": 1900000000.0}
    own.collections = [{"number": n, "name": f"Collection with a long name {n}", "notes": [1], "files": []} for n in range(1, 21)]
    own.removed = [f"Removed note with a long name {n}" for n in range(20)]
    own.tell()
    tab.until("document.querySelectorAll('#jot-list button').length === 53")
    opened(tab, 1)
    size(tab, width, height)
    time.sleep(0.2)
    assert tab.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-learn'))")
    assert tab.run("[...document.querySelectorAll('#notes .row > section')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.innerText.slice(0, 30))") == []
    assert tab.run("['jot-list', 'jot-text'].every(id => document.getElementById(id).getClientRects().length > 0)")


def test_the_browser_asks_before_leaving_only_while_something_is_not_saved(tab, own):  # noqa: F811
    left = "(() => { const e = new Event('beforeunload', {cancelable: true}); dispatchEvent(e); return e.defaultPrevented; })()"
    opened(tab, 1)
    assert not tab.run(left)
    typed(tab, "new")
    assert tab.run(left)
    click(tab, "#jot-save")
    tab.until("document.getElementById('jot-save').disabled")
    assert not tab.run(left)
