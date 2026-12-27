"""Web QM-1 and QM-2 on the page: the message buttons with their shortcuts, and Yes and No under a question."""

from __future__ import annotations

import json

import pytest

from eren.core.contracts import ErenResult, ResultStatus
from tests.webui.test_develop import FRAME, work  # noqa: F401
from tests.webui.test_messages import result
from tests.webui.test_page import MODE, SIZES, boxes, brave, seen, site, size, tab, until, way  # noqa: F401

WAYS = "JSON.stringify([...document.querySelectorAll('#ways [data-key]')].map(e => [e.dataset.key, e.textContent]))"
OWN = [["Alt+1", "Check your health"], ["Alt+2", "Show recent files"], ["Alt+3", "Show my downloads"], ["Alt+4", "Gaming mode"], ["Alt+5", "Normal mode"], ["Alt+6", "Mute"]]


def alt(tab, number: int, modifiers: int = 1, code: str = "Digit", repeat: bool = False) -> None:  # noqa: F811
    for kind in ("rawKeyDown", "keyUp"):
        tab.ask("Input.dispatchKeyEvent", type=kind, key=str(number), code=f"{code}{number}", windowsVirtualKeyCode=48 + number, modifiers=modifiers,
                autoRepeat=repeat and kind == "rawKeyDown")


def question(number: int, text: str, kind: str = "control") -> ErenResult:
    return ErenResult(request_id=number, status=ResultStatus.COMPLETED, kind=kind, message=text, reason="question: guess")


def test_own_messages_everywhere_and_those_of_the_workspace_behind_them(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    tab.until(f"JSON.parse({WAYS}).length === 6")
    assert json.loads(tab.run(WAYS)) == OWN
    way(tab, "develop")
    assert json.loads(tab.run(WAYS)) == [*OWN, ["Alt+7", "Run it"], ["Alt+8", "Run the tests"], ["Alt+9", "What is wrong here?"]]


def test_a_shortcut_sends_its_message_from_everywhere_and_shows_the_answer(tab, site):  # noqa: F811
    way(tab, "record")
    assert not tab.run(MODE)
    alt(tab, 6)
    assert until(lambda: site.eren.requests == ["Mute"]) and tab.run(MODE)
    tab.run("document.getElementById('text').value = 'half a sentence'")
    tab.until("!document.getElementById('send').disabled")
    alt(tab, 7)
    assert until(lambda: site.eren.requests == ["Mute", "Open OBS"])
    assert tab.run("document.getElementById('text').value") == "half a sentence"  # what is being written stays


def test_what_is_no_shortcut_sends_nothing(tab, site):  # noqa: F811
    way(tab, "record")
    alt(tab, 6, repeat=True)
    alt(tab, 6, modifiers=3)  # Ctrl and Alt together, as AltGr
    alt(tab, 6, modifiers=9)
    alt(tab, 6, code="Numpad")
    alt(tab, 9)  # Record has only two sentences
    tab.run("document.getElementById('apps').showModal()")
    alt(tab, 6)
    tab.run("document.getElementById('apps').close(); document.getElementById('own-ways').showModal()")
    alt(tab, 6)
    tab.run("document.getElementById('own-ways').close(); new Promise(done => setTimeout(done, 300))")
    assert site.eren.requests == []


def test_the_shortcut_works_while_the_editor_has_the_keyboard(tab, work, site):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.run(f"dispatchEvent(new MessageEvent('message', {{source: {FRAME}.contentWindow, data: {{is: 'way', number: 7}}}}))")
    assert until(lambda: site.eren.requests == ["Run it"])
    tab.run(f"dispatchEvent(new MessageEvent('message', {{source: {FRAME}.contentWindow, data: {{is: 'way', number: 'shut down my pc'}}}})); new Promise(done => setTimeout(done, 300))")
    assert site.eren.requests == ["Run it"]


def test_the_user_writes_own_messages(tab, site):  # noqa: F811
    way(tab, "record")
    tab.talk()
    tab.run("document.getElementById('change-ways').click()")
    fields = "[...document.querySelectorAll('#quick-form input')]"
    assert seen(tab, "#own-ways") and tab.run(f"{fields}.map(e => e.value)") == [words for _, words in OWN]
    tab.run(f"{fields}[0].value = 'Open <b>Brave</b>'; {fields}[1].value = ''; document.querySelector('#quick-form button').click()")
    tab.until("!document.getElementById('own-ways').open")
    assert json.loads(tab.run(WAYS))[:2] == [["Alt+1", "Open <b>Brave</b>"], ["Alt+3", "Show my downloads"]]  # words stay words, and the places stay
    alt(tab, 2)
    alt(tab, 1)
    assert until(lambda: site.eren.requests == ["Open <b>Brave</b>"])


def test_a_failure_to_save_is_told_in_the_window(tab, site):  # noqa: F811
    way(tab, "record")
    tab.talk()
    tab.run("document.getElementById('change-ways').click()")
    site.eren.quick_told = "I could not save the buttons, so they are as before."
    tab.run("document.querySelector('#quick-form button').click()")
    tab.until("document.getElementById('quick-problem').textContent.includes('could not save')")
    assert tab.run("document.getElementById('own-ways').open")


@pytest.mark.parametrize("width, height", SIZES)
@pytest.mark.parametrize("name", ["home", "develop"])
def test_there_is_room_for_the_talk(tab, name, width, height):  # noqa: F811
    size(tab, width, height)
    way(tab, name)
    tab.talk() if name == "home" else tab.run("document.getElementById('eren-panel').click()")
    ways, form, talk = boxes(tab, "#ways", "#form", "#lines")
    assert ways["bottom"] <= form["top"] + 1 and form["bottom"] <= height and talk["bottom"] - talk["top"] > 120, (talk, ways)
    assert ways["left"] >= 0 and ways["right"] <= width + 1


def test_yes_and_no_under_a_question(tab, site):  # noqa: F811
    asked = "document.querySelectorAll('#talk .asked button').length"
    tab.write("dont disturb me")
    tab.until("document.getElementById('text').value === ''")
    site.messages.on_result(question(1, "Did you mean: quiet mode? Please answer yes or no."))
    tab.until(f"{asked} === 2")
    tab.run("document.querySelector('#talk .asked button').click()")
    assert until(lambda: site.eren.requests == ["dont disturb me", "Yes"])
    tab.until(f"{asked} === 0")
    site.messages.on_result(result(2, "Quiet Mode is on."))
    site.messages.on_result(question(3, "Shall I run it?"))
    tab.until(f"{asked} === 2")
    tab.run("[...document.querySelectorAll('#talk .asked button')][1].click()")
    assert until(lambda: site.eren.requests[2:] == ["No"])


def test_the_words_of_the_ai_make_no_buttons_and_an_old_question_has_none(tab, site):  # noqa: F811
    site.messages.on_result(question(1, "Shall I? Please answer yes or no.", kind="chat"))
    tab.until("document.querySelectorAll('#talk li').length === 1")
    assert tab.run("document.querySelectorAll('#talk .asked').length") == 0
    site.messages.on_result(question(2, "Did you mean: mute? Please answer yes or no."))
    tab.until("document.querySelectorAll('#talk .asked button').length === 2")
    site.messages.on_result(result(3, "Something else."))
    tab.until("document.querySelectorAll('#talk li').length === 3 && document.querySelectorAll('#talk .asked').length === 0")
