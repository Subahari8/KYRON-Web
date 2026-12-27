"""Web QM-1 and QM-2 on the page: the message buttons with their shortcuts, and Yes and No under a question."""

from __future__ import annotations

import json

import pytest

from eren.core.contracts import ErenResult, ResultStatus
from shared.storage.quick import FIRST
from tests.webui.test_develop import FRAME, work  # noqa: F401
from tests.webui.test_messages import result
from tests.webui.test_page import MODE, SIZES, boxes, brave, seen, site, size, tab, until, way  # noqa: F401

WAYS = "JSON.stringify([...document.querySelectorAll('#ways [data-key]')].map(e => [e.dataset.key, e.textContent]))"


def first(place: str) -> list[list[str]]:
    return [[f"Alt+{number}", words] for number, words in enumerate(FIRST[place], 1)]


def alt(tab, number: int, modifiers: int = 1, code: str = "Digit", repeat: bool = False) -> None:  # noqa: F811
    for kind in ("rawKeyDown", "keyUp"):
        tab.ask("Input.dispatchKeyEvent", type=kind, key=str(number), code=f"{code}{number}", windowsVirtualKeyCode=48 + number, modifiers=modifiers,
                autoRepeat=repeat and kind == "rawKeyDown")


def question(number: int, text: str, kind: str = "control") -> ErenResult:
    return ErenResult(request_id=number, status=ResultStatus.COMPLETED, kind=kind, message=text, reason="question: guess")


@pytest.mark.parametrize("name", FIRST)
def test_every_workspace_has_its_own_buttons(tab, site, name):  # noqa: F811
    """The Owner on 2026-12-27: "unwanted commands for the Develop workspace"."""
    size(tab, 1920, 1080)
    way(tab, name)
    tab.until(f"JSON.parse({WAYS}).length === {len(FIRST[name])}")
    assert json.loads(tab.run(WAYS)) == first(name)


def test_a_shortcut_sends_its_message_from_everywhere_and_shows_the_answer(tab, site):  # noqa: F811
    way(tab, "record")
    assert not tab.run(MODE)
    alt(tab, 5)
    assert until(lambda: site.eren.requests == ["Quiet mode"]) and tab.run(MODE)
    tab.run("document.getElementById('text').value = 'half a sentence'")
    tab.until("!document.getElementById('send').disabled")
    alt(tab, 1)
    assert until(lambda: site.eren.requests == ["Quiet mode", "Open OBS"])
    assert tab.run("document.getElementById('text').value") == "half a sentence"  # what is being written stays


def test_what_is_no_shortcut_sends_nothing(tab, site):  # noqa: F811
    way(tab, "record")
    alt(tab, 5, repeat=True)
    alt(tab, 5, modifiers=3)  # Ctrl and Alt together, as AltGr
    alt(tab, 5, modifiers=9)
    alt(tab, 5, code="Numpad")
    alt(tab, 9)  # Record has only five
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
    assert seen(tab, "#own-ways") and tab.text("h-quick") == "Your buttons in Record" and tab.run(f"{fields}.map(e => e.value)") == [*FIRST["record"], "", "", "", ""]
    tab.run(f"{fields}[0].value = 'Open <b>Brave</b>'; {fields}[1].value = ''; document.querySelector('#quick-form [type=submit]').click()")
    tab.until("!document.getElementById('own-ways').open")
    assert json.loads(tab.run(WAYS))[:2] == [["Alt+1", "Open <b>Brave</b>"], ["Alt+3", "Creation mode"]]  # words stay words, and the places stay
    alt(tab, 2)
    alt(tab, 1)
    assert until(lambda: site.eren.requests == ["Open <b>Brave</b>"])
    way(tab, "learn")
    assert json.loads(tab.run(WAYS)) == first("learn")  # only Record was changed
    way(tab, "record")
    tab.run("document.getElementById('change-ways').click(); document.getElementById('first-ways').click()")
    tab.until("!document.getElementById('own-ways').open")
    assert json.loads(tab.run(WAYS)) == first("record")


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


def test_a_command_that_eren_names_gets_a_button(tab, site):  # noqa: F811
    offered = "[...document.querySelectorAll('#talk .asked button')].map(e => e.textContent)"
    site.messages.on_result(question(1, 'I have deleted "photo list 2". To have it again, say "bring back photo list 2".', kind="code"))
    tab.until("document.querySelectorAll('#talk .asked button').length === 1")
    assert tab.run(offered) == ["Bring back photo list 2"]
    tab.run("document.querySelector('#talk .asked button').click()")
    assert until(lambda: site.eren.requests == ["Bring back photo list 2"])
    tab.until("document.querySelectorAll('#talk .asked').length === 0")
    site.messages.on_result(question(2, 'You can say "go back" now.', kind="chat"))  # the words of the AI model make no button
    tab.until("document.querySelectorAll('#talk li').length === 3")
    assert tab.run(offered) == []
    site.messages.on_result(question(3, 'Say "go on" to try again, or "skip it". Please answer yes or no.'))
    tab.until("document.querySelectorAll('#talk .asked button').length === 2")
    assert tab.run(offered) == ["Yes", "No"]  # a question has only its answers
