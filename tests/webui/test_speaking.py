"""Web VO2: the page speaks EREN's answers in a real Brave, without a sound; EREN is a stand-in."""

from __future__ import annotations

import array
import threading

import pytest

from eren.core.contracts import FacadeState, FacadeStatus
from eren.voice.listening import NOTHING, Heard
from tests.webui import test_page
from tests.webui.test_messages import FakeEren, result
from tests.webui.test_page import Brave, seen, site, size, tab, until  # noqa: F401 - fixtures and helpers
from tests.webui.test_voice import hold, key, mouse

ON = "document.getElementById('aloud').getAttribute('aria-pressed') === 'true'"
HEARD = "JSON.stringify(window.heard)"
WATCH = """window.heard = []; window.silenced = 0; window.until = 0; window.overlaps = 0; {
  const start = AudioBufferSourceNode.prototype.start, stop = AudioBufferSourceNode.prototype.stop;
  AudioBufferSourceNode.prototype.start = function () { window.heard.push(this.buffer.length);
    const now = this.context.currentTime; window.overlaps += now < window.until - 0.03; window.until = now + this.buffer.duration;
    return start.call(this); };
  AudioBufferSourceNode.prototype.stop = function () { window.silenced += 1; window.until = 0; return stop.call(this); };
} 0"""


@pytest.fixture(scope="module")
def brave(tmp_path_factory):
    before = test_page.SWITCHES
    test_page.SWITCHES = (*before, "--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")
    try:
        started = Brave(tmp_path_factory.mktemp("brave"))
    finally:
        test_page.SWITCHES = before
    yield started
    started.end()


@pytest.fixture(autouse=True)
def mouth(monkeypatch) -> list[tuple[int, int]]:
    """EREN speaks: every answer has two sentences of 0.2 seconds, or as the test wants; the list gets what was asked for."""
    asked: list[tuple[int, int]] = []

    def sound(self, request: int, piece: int) -> bytes:
        asked.append((request, piece))
        if getattr(self, "slow", None) is not None:
            self.slow.wait(10)
        lengths = getattr(self, "lengths", (4800, 4801))
        return array.array("h", [0] * lengths[piece]).tobytes() if piece < len(lengths) else b""

    def set_speaks(self, on: bool) -> tuple[bool, str]:
        if getattr(self, "refuses", ""):
            return False, self.refuses
        self.loud = on
        return True, ""
    for name, value in (("sound", sound), ("set_speaks", set_speaks), ("speaks", lambda self: getattr(self, "loud", False)),
                        ("speaking_problem", lambda self: getattr(self, "dumb", "")), ("voice_problem", lambda self: ""),
                        ("hear", lambda self, sound: Heard(problem=NOTHING))):
        monkeypatch.setattr(FakeEren, name, value, raising=False)
    return asked


def loud(tab) -> None:  # noqa: F811
    tab.talk()
    tab.run(WATCH)
    tab.run("document.getElementById('aloud').click()")
    tab.until(ON)


def tell(tab, site, number: int) -> None:  # noqa: F811
    """Send a message from the page and answer it."""
    tab.write(f"message {number}")
    assert until(lambda: len(site.eren.requests) == number)
    site.messages.on_result(result(number, f"answer {number}"))
    tab.shows(f"answer {number}")


def test_off_at_first_and_then_every_sentence_of_the_own_answer(tab, site, mouth):  # noqa: F811
    tab.talk()
    assert seen(tab, "#aloud") and tab.text("aloud").strip() == "Voice off"
    tell(tab, site, 1)
    tab.run("new Promise(done => setTimeout(done, 200))")
    assert mouth == []
    loud(tab)
    tell(tab, site, 2)
    tab.until(f"{HEARD} === '[4800,4801]'")
    assert tab.run("window.overlaps") == 0
    assert until(lambda: mouth == [(2, 0), (2, 1), (2, 2)]) and tab.text("aloud").strip() == "Voice on"


def test_an_answer_for_another_page_is_not_spoken_here(tab, site, mouth):  # noqa: F811
    loud(tab)
    site.messages.on_result(result(7, "for another page"))
    tab.shows("for another page")
    tab.run("new Promise(done => setTimeout(done, 200))")
    assert mouth == []


def test_after_a_reload_nothing_old_is_spoken(tab, site, mouth):  # noqa: F811
    loud(tab)
    tell(tab, site, 1)
    assert until(lambda: len(mouth) == 3)
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.querySelectorAll('#talk li').length === 2")
    tab.until(ON)  # KYRON knows it, not the page
    tab.run("new Promise(done => setTimeout(done, 200))")
    assert len(mouth) == 3


def test_one_answer_after_another(tab, site, mouth):  # noqa: F811
    loud(tab)
    site.eren.lengths = (9600,)
    for number in (1, 2):
        tab.write(f"message {number}")
        assert until(lambda number=number: len(site.eren.requests) == number)
        tab.until("document.getElementById('text').value === '' && !document.getElementById('send').disabled")
    site.messages.on_result(result(2, "answer 2"))
    site.messages.on_result(result(1, "answer 1"))
    tab.until("window.heard.length === 2")
    assert [number for number, piece in mouth if piece == 0] == [2, 1] and tab.run("[window.silenced, window.overlaps]") == [0, 0]


@pytest.mark.parametrize("how", ["escape", "stop button", "message", "microphone", "voice off", "gaming"])
def test_silence_at_once(tab, site, mouth, how):  # noqa: F811
    loud(tab)
    site.eren.lengths = (240000, 240000)  # ten seconds each
    tell(tab, site, 1)
    tab.until("window.heard.length === 1")
    if how == "escape":
        key(tab, "rawKeyDown", "Escape", 27)
        assert tab.run("document.body.classList.contains('open')")  # the first one is only for the voice
    elif how == "stop button":
        tab.run("document.getElementById('halt').click()")
    elif how == "message":
        tab.write("stop")
    elif how == "microphone":
        hold(tab, 0.1)
    elif how == "voice off":
        tab.run("document.getElementById('aloud').click()")
    else:
        site.eren.now = "gaming"
        site.messages.on_status(FacadeStatus(FacadeState.IDLE))
    tab.until("window.silenced === 1")
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert tab.run("window.heard.length") == 1
    if how == "microphone":
        mouse(tab, "mouseReleased")


def test_silence_while_kyron_still_makes_the_sound(tab, site, mouth):  # noqa: F811
    loud(tab)
    site.eren.slow = threading.Event()
    tell(tab, site, 1)
    assert until(lambda: mouth == [(1, 0)])
    key(tab, "rawKeyDown", "Escape", 27)
    site.eren.slow.set()
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert tab.run(HEARD) == "[]" and mouth == [(1, 0)]


def test_a_problem_is_told_and_the_text_stays(tab, site, mouth):  # noqa: F811
    site.eren.refuses = "I could not save this setting, so nothing was changed."
    tab.talk()
    tab.run("document.getElementById('aloud').click()")
    tab.shows("could not save this setting")
    assert not tab.run(ON)
    site.eren.refuses = ""
    loud(tab)
    site.eren.lengths = ()
    tell(tab, site, 1)
    tab.write("typing goes on")
    assert until(lambda: len(site.eren.requests) == 2)


def test_without_the_voice_the_button_is_off_and_says_why(brave, site):  # noqa: F811
    site.eren.dumb = "My voice is not available: invented."
    opened = brave.tab(site.link())
    opened.until("document.getElementById('core').innerText.includes('Ready')")
    assert opened.run("(b => [b.disabled, b.title])(document.getElementById('aloud'))") == [True, "My voice is not available: invented."]


@pytest.mark.parametrize("width, height", [(1920, 1000), (1240, 700), (1000, 560), (764, 500), (390, 800), (360, 560)])
def test_the_button_fits(tab, width, height):  # noqa: F811
    size(tab, width, height)
    tab.talk()
    box = tab.run("(b => [b.left, b.right, b.top, innerWidth])(document.getElementById('aloud').getBoundingClientRect())")
    aside = tab.run("(b => [b.left, b.width])(document.getElementById('show-missions').getBoundingClientRect())")
    assert aside[1] == 0 or box[1] <= aside[0], "it lies under Mission Center"
    assert seen(tab, "#aloud") and box[0] >= 0 and box[1] <= box[3] and box[2] >= 0
    assert tab.run("document.documentElement.scrollWidth <= innerWidth")
