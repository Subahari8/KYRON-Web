"""Web QM-1 and IX-1 on the page: the user's shortcuts, and the options that can be clicked."""

from __future__ import annotations

import json

import pytest

from eren.core.contracts import ErenResult, ResultStatus
from shared.storage.quick import FIRST
from tests.webui.test_develop import FRAME, work  # noqa: F401
from tests.webui.test_messages import result
from tests.webui.test_page import MODE, SIZES, boxes, brave, seen, site, size, tab, until, way  # noqa: F401

LABELS = "[...document.querySelectorAll('#choices button b')].map(e => e.textContent)"
PLACE = "[...document.querySelectorAll('#quick-form input')].map(e => e.value)"


def press(tab, label: str) -> None:  # noqa: F811
    tab.run(f"[...document.querySelectorAll('#options button')].find(e => (e.querySelector('b') || e).textContent === {json.dumps(label)}).click()")


def alt(tab, number: int, modifiers: int = 1, code: str = "Digit", repeat: bool = False) -> None:  # noqa: F811
    for kind in ("rawKeyDown", "keyUp"):
        tab.ask("Input.dispatchKeyEvent", type=kind, key=str(number), code=f"{code}{number}", windowsVirtualKeyCode=48 + number, modifiers=modifiers,
                autoRepeat=repeat and kind == "rawKeyDown")


@pytest.mark.parametrize("name", FIRST)
def test_every_workspace_has_its_own_shortcuts(tab, site, name):  # noqa: F811
    """The Owner on 2026-12-27: "unwanted commands for the Develop workspace"."""
    size(tab, 1920, 1080)
    way(tab, name)
    tab.until(f"document.getElementById('change-ways').click() || document.getElementById('own-ways').open && {PLACE}[0] !== '' || document.getElementById('own-ways').close()")
    assert tab.run(PLACE) == [*FIRST[name], *[""] * (9 - len(FIRST[name]))]


def test_a_shortcut_sends_its_message_from_everywhere_and_shows_the_answer(tab, site):  # noqa: F811
    way(tab, "record")
    assert not tab.run(MODE)
    alt(tab, 8)
    assert until(lambda: site.eren.requests == ["Quiet mode"]) and tab.run(MODE)
    tab.run("document.getElementById('text').value = 'half a sentence'")
    tab.until("!document.getElementById('send').disabled")
    alt(tab, 7)
    assert until(lambda: site.eren.requests == ["Quiet mode", "Open OBS"])
    assert tab.run("document.getElementById('text').value") == "half a sentence"  # what is being written stays


def test_what_is_no_shortcut_sends_nothing(tab, site):  # noqa: F811
    way(tab, "record")
    alt(tab, 5, repeat=True)
    alt(tab, 5, modifiers=3)  # Ctrl and Alt together, as AltGr
    alt(tab, 5, modifiers=9)
    alt(tab, 5, code="Numpad")
    alt(tab, 9)  # Record has only eight
    tab.run("document.getElementById('apps').showModal()")
    alt(tab, 5)
    tab.run("document.getElementById('apps').close(); document.getElementById('own-ways').showModal()")
    alt(tab, 5)
    tab.run("document.getElementById('own-ways').close(); new Promise(done => setTimeout(done, 300))")
    assert site.eren.requests == []


def test_the_shortcut_works_while_the_editor_has_the_keyboard(tab, work, site):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.run(f"dispatchEvent(new MessageEvent('message', {{source: {FRAME}.contentWindow, data: {{is: 'way', number: 1}}}}))")
    assert until(lambda: site.eren.requests == ["Run it"])
    tab.run(f"dispatchEvent(new MessageEvent('message', {{source: {FRAME}.contentWindow, data: {{is: 'way', number: 'shut down my pc'}}}})); new Promise(done => setTimeout(done, 300))")
    assert site.eren.requests == ["Run it"]


def test_the_user_writes_own_messages_for_one_workspace(tab, site):  # noqa: F811
    way(tab, "record")
    tab.talk()
    tab.run("document.getElementById('change-ways').click()")
    fields = "[...document.querySelectorAll('#quick-form input')]"
    assert seen(tab, "#own-ways") and tab.text("h-quick") == "Your buttons in Record" and tab.run(PLACE) == [*FIRST["record"], ""]
    tab.run(f"{fields}[0].value = 'Open <b>Brave</b>'; {fields}[1].value = ''; document.querySelector('#quick-form [type=submit]').click()")
    tab.until("!document.getElementById('own-ways').open")
    alt(tab, 2)  # empty now
    alt(tab, 1)
    assert until(lambda: site.eren.requests == ["Open <b>Brave</b>"])
    way(tab, "learn")
    tab.run("document.getElementById('change-ways').click()")
    assert tab.run(PLACE)[:2] == list(FIRST["learn"][:2])  # only Record was changed
    tab.run("document.getElementById('own-ways').close()")
    way(tab, "record")
    tab.run("document.getElementById('change-ways').click(); document.getElementById('first-ways').click()")
    tab.until("!document.getElementById('own-ways').open")
    tab.run("document.getElementById('change-ways').click()")
    assert tab.run(PLACE)[:2] == list(FIRST["record"][:2])


def test_a_failure_to_save_is_told_in_the_window(tab, site):  # noqa: F811
    way(tab, "record")
    tab.talk()
    tab.run("document.getElementById('change-ways').click()")
    site.eren.quick_told = "I could not save the buttons, so they are as before."
    tab.run("document.querySelector('#quick-form [type=submit]').click()")
    tab.until("document.getElementById('quick-problem').textContent.includes('could not save')")
    assert tab.run("document.getElementById('own-ways').open")


@pytest.mark.parametrize("width, height", SIZES)
@pytest.mark.parametrize("name", ["home", "develop"])
@pytest.mark.parametrize("many", [2, 14])
def test_there_is_room_for_the_talk_and_the_options(tab, site, name, width, height, many):  # noqa: F811
    size(tab, width, height)
    way(tab, name)
    site.eren.offer(*[f"Option {number} with quite a long label|And a hint that says more about it" for number in range(many)], back=True, cancel=True)
    tab.until("document.querySelectorAll('#choices button').length > 0")
    tab.talk() if name == "home" else tab.run("document.getElementById('eren-panel').click()")
    box, form, talk, first = boxes(tab, "#options", "#form", "#lines", "#choices button")
    assert box["bottom"] <= form["top"] + 1 and form["bottom"] <= height and talk["bottom"] - talk["top"] > 90, (talk, box)
    assert box["left"] >= 0 and box["right"] <= width + 1 and first["bottom"] - first["top"] >= 44, first
    assert first["left"] >= box["left"] - 1 and first["bottom"] <= box["bottom"]
    assert tab.run("document.getElementById('choices').scrollWidth <= document.getElementById('choices').clientWidth + 1")


def test_a_click_sends_the_place_of_the_option_and_nothing_else(tab, site):  # noqa: F811
    tab.talk()
    site.eren.offer("Continue with the plan|Next: record it", "Put <b>it</b> on hold", back=True, cancel=True)
    tab.until(f"{LABELS}.length === 2")
    assert tab.run(LABELS) == ["Continue with the plan", "Put <b>it</b> on hold"] and tab.text("options-head") == "Choose the best answer:"
    assert tab.run("document.querySelector('#choices small').textContent") == "Next: record it" and not tab.run("/[0-9]/.test(document.getElementById('options').textContent)")  # IX-2: no numbers
    press(tab, "Put <b>it</b> on hold")
    number = site.eren.options()["number"]
    assert until(lambda: site.eren.clicks == [(number, 1)] and site.eren.requests == ["Put <b>it</b> on hold"])
    tab.until("[...document.querySelectorAll('#talk .message span')].some(e => e.textContent === 'Put <b>it</b> on hold')")
    assert tab.run("[...document.querySelectorAll('#options button')].every(e => e.disabled)")  # until EREN has answered
    press(tab, "Continue with the plan")
    tab.run("new Promise(done => setTimeout(done, 200))")
    assert len(site.eren.clicks) == 1
    site.eren.offer("Yes", "No")
    site.messages.on_result(result(1, "Done."))
    tab.until("!document.querySelector('#choices button').disabled")
    assert tab.run(LABELS) == ["Yes", "No"] and not seen(tab, "#options-back") and not seen(tab, "#options-cancel")


def test_back_and_cancel(tab, site):  # noqa: F811
    tab.talk()
    for label, at in (("Back", -1), ("Cancel", -2)):
        site.eren.offer(f"One before {label}", back=True, cancel=True)
        number = site.eren.options()["number"]
        tab.until(f"{LABELS}[0] === 'One before {label}'")
        press(tab, label)
        assert until(lambda: site.eren.clicks[-1:] == [(number, at)])  # noqa: B023
        site.messages.on_result(result(len(site.eren.requests), "All right."))


def test_options_that_are_gone_do_nothing(tab, site):  # noqa: F811
    tab.talk()
    site.eren.offer("Shut down the PC")
    tab.until(f"{LABELS}.length === 1")
    site.eren.can_choose = {**site.eren.can_choose, "number": 99}  # the page has not heard of it yet
    press(tab, "Shut down the PC")
    tab.until("document.getElementById('note').textContent.includes('have changed meanwhile')")
    assert site.eren.requests == [] and not tab.run("document.querySelector('#choices button').disabled")


def test_more_than_eight_options(tab, site):  # noqa: F811
    tab.talk()
    site.eren.offer(*[f"Way {one}" for one in "abcdefghijkl"])
    tab.until(f"{LABELS}.length === 8")
    press(tab, "More")
    assert len(tab.run(LABELS)) == 12
    press(tab, "Way k")
    assert until(lambda: site.eren.requests == ["Way k"])


def test_eren_asks_for_a_name(tab, site):  # noqa: F811
    tab.talk()
    site.eren.offer(field="The name of the project", cancel=True)
    tab.until("document.getElementById('text').placeholder === 'The name of the project'")
    assert tab.text("options-head") == "Please write it:" and tab.run("document.activeElement.id") == "text"
    site.eren.offer("New plan", asks=False)
    tab.until("document.getElementById('text').placeholder !== 'The name of the project'")
    assert seen(tab, "#change-ways")
    press(tab, "Other\u2026")
    assert tab.run("document.activeElement.id") == "text"


def test_the_options_survive_a_reload_and_need_no_mouse(tab, site):  # noqa: F811
    tab.talk()
    site.eren.offer("One", "Two")
    tab.until(f"{LABELS}.length === 2")
    tab.ask("Page.reload")
    tab.until(f"{LABELS}.length === 2 && !document.getElementById('text').disabled")
    tab.talk()
    tab.run("document.querySelectorAll('#choices button')[1].focus()")
    tab.ask("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", windowsVirtualKeyCode=13, text="\r")
    assert until(lambda: site.eren.requests == ["Two"])


def test_the_words_for_the_buttons_are_not_shown(tab, site):  # noqa: F811
    for number, (kind, text, shown) in enumerate((("control", "Did you mean: mute? Please answer yes or no.", "Did you mean: mute?"), ("chat", "Please answer yes or no.", "Please answer yes or no.")), 1):
        site.messages.on_result(ErenResult(request_id=number, status=ResultStatus.COMPLETED, kind=kind, message=text, reason="question: guess"))
        tab.until(f"document.querySelectorAll('#talk li').length === {number}")
        assert tab.run("document.querySelector('#talk li:last-child span').textContent") == shown
