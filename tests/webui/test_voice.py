"""Web VO1: the microphone button in a real Brave with an artificial microphone; EREN is a stand-in."""

from __future__ import annotations

import json
import threading

import pytest

from eren.voice.listening import NOTHING, Heard
from tests.webui import test_page
from tests.webui.test_messages import FakeEren
from tests.webui.test_page import Brave, seen, site, tab, until, way  # noqa: F401 - fixtures and helpers

MIC = "document.getElementById('mic')"
FIELD = "document.getElementById('text').value"
HELD = f"{MIC}.getAttribute('aria-pressed') === 'true' && document.getElementById('note').innerText.includes('Listening')"


@pytest.fixture(scope="module")
def brave(tmp_path_factory):
    before = test_page.SWITCHES
    test_page.SWITCHES = (*before, "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")
    try:
        started = Brave(tmp_path_factory.mktemp("brave"))
    finally:
        test_page.SWITCHES = before
    yield started
    started.end()


@pytest.fixture(autouse=True)
def ears(monkeypatch) -> list[int]:
    """EREN hears; the list gets the length of each recording."""
    heard: list[int] = []

    def hear(self, sound: bytes) -> Heard:
        heard.append(len(sound))
        if getattr(self, "slow", None) is not None:
            self.slow.wait(10)
        return getattr(self, "answer", Heard("Open notepad."))
    monkeypatch.setattr(FakeEren, "hear", hear, raising=False)
    monkeypatch.setattr(FakeEren, "voice_problem", lambda self: getattr(self, "no_voice", ""), raising=False)
    return heard


def mouse(tab, kind: str, x: float | None = None, y: float | None = None) -> None:  # noqa: F811
    middle = tab.run(f"(b => [b.x + b.width / 2, b.y + b.height / 2])({MIC}.getBoundingClientRect())")
    tab.ask("Input.dispatchMouseEvent", type=kind, x=middle[0] if x is None else x, y=middle[1] if y is None else y, button="left", clickCount=1)


def key(tab, kind: str, name: str, code: int) -> None:  # noqa: F811
    tab.ask("Input.dispatchKeyEvent", type=kind, key=name, code="Space" if name == " " else name, windowsVirtualKeyCode=code)


def hold(tab, seconds: float = 0.6) -> None:  # noqa: F811
    mouse(tab, "mousePressed")
    tab.until(HELD)
    tab.run(f"new Promise(done => setTimeout(done, {seconds * 1000}))")


def no_microphone_open(tab) -> bool:  # noqa: F811
    return tab.run("window.tracks.length > 0 && window.tracks.every(track => track.readyState === 'ended')")


def watch(tab) -> None:  # noqa: F811
    """Remember every microphone that the page opens."""
    tab.run("window.tracks = []; { const real = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);"
            "navigator.mediaDevices.getUserMedia = async what => { const stream = await real(what); window.tracks.push(...stream.getTracks()); return stream; }; } 0")


def test_hold_speak_release_and_the_text_waits_in_the_field(tab, site, ears):  # noqa: F811
    watch(tab)
    tab.run("document.getElementById('text').value = 'Please'")
    hold(tab)
    assert ears == []  # nothing is sent while the button is held
    mouse(tab, "mouseReleased", 5, 5)  # also when the pointer has left the button
    tab.until(f"{FIELD} === 'Please Open notepad.'")
    assert len(ears) == 1 and 12000 < ears[0] < 64000 and ears[0] % 2 == 0
    assert no_microphone_open(tab) and site.eren.requests == [] and tab.text("note") == ""
    assert tab.run("document.activeElement.id") == "text"
    tab.key("Enter")
    assert until(lambda: site.eren.requests == ["Please Open notepad."])


def test_the_same_with_the_space_bar_and_in_the_conversation(tab, site, ears):  # noqa: F811
    way(tab, "record")
    tab.talk()
    assert seen(tab, "#mic")
    tab.run(f"{MIC}.focus()")
    for _ in range(3):  # a held key repeats itself
        key(tab, "rawKeyDown", " ", 32)
    tab.until(HELD)
    tab.run("new Promise(done => setTimeout(done, 500))")
    key(tab, "keyUp", " ", 32)
    tab.until(f"{FIELD} === 'Open notepad.'")
    assert len(ears) == 1 and site.eren.requests == []


@pytest.mark.parametrize("how", ["escape", "another window", "hidden", "lost"])
def test_a_recording_is_discarded(tab, site, ears, how):  # noqa: F811
    watch(tab)
    hold(tab, 0.2)
    if how == "escape":
        key(tab, "rawKeyDown", "Escape", 27)
    elif how == "another window":
        tab.run("window.dispatchEvent(new Event('blur'))")
    elif how == "hidden":
        tab.run("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange')); delete document.hidden")
    else:
        site.server.stop()
    tab.until(f"{MIC}.getAttribute('aria-pressed') === 'false'")
    mouse(tab, "mouseReleased")
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert ears == [] and tab.run(FIELD) == "" and no_microphone_open(tab)


def test_it_ends_by_itself_after_the_longest_time(tab, ears):  # noqa: F811
    tab.run("{ const real = window.setTimeout; window.setTimeout = (what, time, ...more) => real(what, time === 10000 ? 400 : time, ...more); } 0")
    mouse(tab, "mousePressed")
    tab.until(f"{FIELD} === 'Open notepad.'")
    mouse(tab, "mouseReleased")
    assert len(ears) == 1


def test_what_kyron_answers_is_told(tab, site, ears):  # noqa: F811
    site.eren.answer = Heard(problem=NOTHING)
    hold(tab)
    mouse(tab, "mouseReleased")
    tab.shows(NOTHING)
    assert tab.run(FIELD) == "" and not tab.run(f"{MIC}.disabled")
    site.eren.answer = Heard("<img src=x onerror=alert(1)>")
    hold(tab)
    mouse(tab, "mouseReleased")
    tab.until(f"{FIELD} === {json.dumps('<img src=x onerror=alert(1)>')}")


def test_no_second_recording_while_kyron_works_on_one(tab, site, ears):  # noqa: F811
    site.eren.slow = threading.Event()
    hold(tab)
    mouse(tab, "mouseReleased")
    tab.shows("Understanding")
    assert tab.run(f"{MIC}.disabled")
    mouse(tab, "mousePressed")
    mouse(tab, "mouseReleased")
    site.eren.slow.set()
    tab.until(f"{FIELD} === 'Open notepad.' && !{MIC}.disabled")
    assert len(ears) == 1


@pytest.mark.parametrize("name, words", [("NotAllowedError", "does not let this page"), ("NotFoundError", "No microphone"),
                                         ("NotReadableError", "Another program"), ("Error", "cannot be used")])
def test_without_a_microphone_the_page_says_what_to_do(tab, ears, name, words):  # noqa: F811
    tab.run(f"navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', '{name}')); 0")
    mouse(tab, "mousePressed")
    tab.shows(words)
    mouse(tab, "mouseReleased")
    assert ears == [] and tab.run(f"{MIC}.getAttribute('aria-pressed')") == "false"


def test_a_release_before_the_microphone_is_open(tab, ears):  # noqa: F811
    """The first time, Brave asks, and nobody holds a button meanwhile."""
    watch(tab)
    tab.run("{ const real = navigator.mediaDevices.getUserMedia; navigator.mediaDevices.getUserMedia = async what => {"
            "await new Promise(done => setTimeout(done, 400)); return real(what); }; } 0")
    mouse(tab, "mousePressed")
    mouse(tab, "mouseReleased")
    tab.shows("Now hold the button while you speak.")
    tab.until("window.tracks.length === 1 && window.tracks[0].readyState === 'ended'")
    assert ears == []


def test_without_voice_the_button_is_off_and_says_why(monkeypatch, brave, site):  # noqa: F811
    site.eren.no_voice = "Voice is not available: invented."
    opened = brave.tab(site.link())
    opened.until("document.getElementById('core').innerText.includes('Ready')")
    assert opened.run(f"[{MIC}.disabled, {MIC}.title]") == [True, "Voice is not available: invented."]
    opened.write("typing works")
    assert until(lambda: site.eren.requests == ["typing works"])
