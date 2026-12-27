"""KYRON Web V1, M2 step 4: the page, in the real Brave, invisible and with an empty profile of its own.

The user's own Brave is never touched. No outside address can be reached, all data is invented, and exactly the
started browser is ended. Without Brave these tests are skipped, not passed.
"""

from __future__ import annotations

import http.server
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import pytest
import websocket

from eren.ai.runtime import RuntimeState
from eren.core.contracts import FacadeState, FacadeStatus
from eren.engines.apps import APPS
from tests.webui.test_messages import result
from tests.webui.test_server import Place, threads, until
from tests.webui.test_startup import REPO_ROOT
from webui import gate, server

BRAVE = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / r"BraveSoftware\Brave-Browser\Application\brave.exe"
pytestmark = pytest.mark.skipif(not BRAVE.is_file(), reason="Brave is not installed here")
SWITCHES = ("--headless=new", "--remote-debugging-port=0", "--no-first-run", "--no-default-browser-check",
            "--disable-component-update", "--disable-background-networking", "--disable-sync",
            "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1")
OLD_WORDS = "EREN is " + "ready"


class Target:
    """One connection to the browser or to one of its tabs."""

    def __init__(self, address: str) -> None:
        self._socket = websocket.create_connection(address, suppress_origin=True, timeout=20)
        self._number = 0

    def ask(self, method: str, **parameters: object) -> dict:
        self._number += 1
        self._socket.send(json.dumps({"id": self._number, "method": method, "params": parameters}))
        while True:
            answer = json.loads(self._socket.recv())
            if answer.get("id") == self._number:
                assert "error" not in answer, answer
                return answer["result"]


class Tab(Target):
    """One tab."""

    def run(self, script: str) -> object:
        """Return the value of ``script``, as if typed into the browser's console by the user."""
        answer = self.ask("Runtime.evaluate", expression=script, awaitPromise=True, returnByValue=True,
            userGesture=True)
        assert "exceptionDetails" not in answer, answer["exceptionDetails"]
        return answer["result"].get("value")

    def go(self, address: str) -> None:
        self.ask("Page.navigate", url=address)

    def until(self, script: str, seconds: float = 10) -> None:
        def true() -> bool:
            try:
                return bool(self.run(script))
            except AssertionError:  # the page is just changing
                return False
        assert until(true, seconds), f"never true: {script}\n{self.run('document.body && document.body.innerText')}"

    def shows(self, text: str, seconds: float = 10) -> None:
        self.until(f"document.body.innerText.includes({json.dumps(text)})", seconds)

    def text(self, name: str) -> str:
        return str(self.run(f"document.getElementById({json.dumps(name)}).innerText"))

    def write(self, text: str, press: str = "Enter", **more: object) -> None:
        """Type ``text`` into the message field and press a key, as a user does."""
        self.talk()
        self.run("document.getElementById('text').focus()")
        self.ask("Input.insertText", text=text)
        if press:
            self.key(press, **more)

    def talk(self) -> None:
        """Open the conversation with Ctrl+K, unless it is open already."""
        if not self.run("document.getElementById('lines').getClientRects().length > 0"):
            for kind in ("rawKeyDown", "keyUp"):
                self.ask("Input.dispatchKeyEvent", type=kind, key="k", code="KeyK", windowsVirtualKeyCode=75, modifiers=2)

    def key(self, name: str, **more: object) -> None:
        code = {"Enter": 13, "Tab": 9}[name]
        for kind in ("keyDown", "keyUp"):
            self.ask("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code,
                     **({"text": "\r"} if name == "Enter" and kind == "keyDown" else {}), **more)

    def lines(self) -> list[list[str]]:
        return self.run("[...document.querySelectorAll('#talk li')].map(e => [e.className, e.innerText])")


class Brave:
    """The started browser."""

    def __init__(self, profile: Path) -> None:
        self.process = subprocess.Popen([str(BRAVE), *SWITCHES, f"--user-data-dir={profile}", "about:blank"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._note = profile / "DevToolsActivePort"
        try:
            self._browser = self._connected()
        except BaseException:
            self.process.kill()
            self.process.wait(15)
            raise

    def _connected(self) -> Target:
        found: list[str] = []

        def noted() -> bool:
            try:
                found[:] = self._note.read_text().split()
            except OSError:  # not there yet, or Brave is just writing it
                return False
            return len(found) == 2
        assert until(noted, 30), "Brave did not start"
        self._root = f"ws://127.0.0.1:{found[0]}"
        return Target(self._root + found[1])

    def user(self) -> str:
        """Return a new, empty browser context, as a new user of the browser."""
        return self._browser.ask("Target.createBrowserContext")["browserContextId"]

    def tab(self, address: str, user: str | None = None) -> Tab:
        made = self._browser.ask("Target.createTarget", url=address, browserContextId=user or self.user())
        return Tab(f"{self._root}/devtools/page/{made['targetId']}")

    def others(self, user: str) -> list[Tab]:
        infos = self._browser.ask("Target.getTargets")["targetInfos"]
        return [Tab(f"{self._root}/devtools/page/{i['targetId']}") for i in infos
                if i.get("browserContextId") == user and i["type"] == "page"]

    def end(self, polite: float = 5) -> None:
        try:
            self._browser.ask("Browser.close")
            self.process.wait(polite)
        except subprocess.TimeoutExpired:
            pass  # it is ended by force below
        finally:
            self.process.kill()
            self.process.wait(15)


@pytest.fixture(scope="module")
def brave(tmp_path_factory: pytest.TempPathFactory):
    started = Brave(tmp_path_factory.mktemp("brave"))
    yield started
    started.end()


class Site(Place):
    """A running server whose rules expect its test port, as a real one expects the real port."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, port: int = 0) -> None:
        super().__init__(port)
        monkeypatch.setattr(gate, "HOST", f"127.0.0.1:{self.port}")
        monkeypatch.setattr(gate, "ORIGIN", self.address)

    @property
    def address(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def link(self) -> str:
        return f"{self.address}/#{self.sign_in.new_code()}"


@pytest.fixture
def site(monkeypatch):
    made = Site(monkeypatch)
    yield made
    made.server.stop()
    assert until(lambda: not threads()), threads()


@pytest.fixture
def tab(brave, site) -> Tab:
    opened = brave.tab(site.link())
    opened.until("document.getElementById('core').innerText.includes('Ready')", 30)  # measured: 0.2 s alone, up to 9 s beside five other browsers
    return opened


# -- the normal way --------------------------------------------------------------------------------


def test_sign_in_message_and_answer(tab, site):
    assert tab.run("location.href") == site.address + "/"  # the code is gone at once
    assert tab.text("notice") == "Test version. Please use invented data only."
    assert tab.text("model") == "AI model: Not connected" and tab.run("document.title") == "KYRON"
    tab.write("hello \u00fc \u65e5 \U0001f600")
    assert until(lambda: site.eren.requests == ["hello \u00fc \u65e5 \U0001f600"])
    tab.until("document.getElementById('text').value === ''")
    site.messages.on_result(result(1, "answer\nin two lines"))
    tab.shows("in two lines")
    assert tab.lines() == [["message", "You\nhello \u00fc \u65e5 \U0001f600"], ["answer", "EREN\nanswer\nin two lines"]]
    assert OLD_WORDS not in str(tab.run("document.documentElement.outerHTML"))


def test_while_eren_works_the_page_says_so_and_the_answer_can_be_stopped(tab, site):
    assert not seen(tab, "#busy")
    tab.write("one")
    tab.until("document.querySelectorAll('#talk .message').length === 1")
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING, 0, 1))
    tab.until("getComputedStyle(document.getElementById('busy')).visibility === 'visible' && "
              "document.getElementById('busy').getClientRects().length > 0")
    assert "EREN is working on an answer." in tab.text("busy")
    site.eren.step = "Step 2 of 3"
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING, 0, 1))
    tab.until("document.getElementById('busy').innerText.includes('EREN is working: step 2 of 3.')")
    site.eren.step = ""
    tab.run("document.getElementById('halt').click()")
    assert until(lambda: getattr(site.eren, "cancelled", []) == [1])
    site.messages.on_result(result(1, "I stopped this answer."))
    site.messages.on_status(FacadeStatus(FacadeState.IDLE))
    tab.shows("I stopped this answer.")
    tab.until("document.getElementById('busy').hidden")


def test_an_answer_that_comes_later_shows_its_question(tab, site):
    """Since M5-H a command can be answered before an earlier message to the AI model."""
    tab.write("tell me a <b>story</b>")
    tab.until("document.querySelectorAll('#talk .message').length === 1")
    tab.write("mute")
    tab.until("document.querySelectorAll('#talk .message').length === 2")
    site.messages.on_result(result(2, "The sound is off."))
    site.messages.on_result(result(1, "Once upon a time"))
    tab.shows("Once upon a time")
    assert tab.run("[...document.querySelectorAll('#talk .answer')].map(e => (e.querySelector('q') || {}).textContent || '')") == [
        "", "tell me a <b>story</b>"]


@pytest.mark.parametrize("state, external, words", [
    (RuntimeState.CHECKING, False, "Preparing"), (RuntimeState.LOADING, False, "Preparing"),
    (RuntimeState.AVAILABLE, True, "Available"), (RuntimeState.READY, False, "Ready"),
    (RuntimeState.STOPPED_RUNNING, True, "Unavailable (EREN's AI is not available"),
    (RuntimeState.MODEL_MISSING, False, "Unavailable (EREN's AI is not available")])
def test_the_page_shows_every_state_of_the_model(tab, site, state, external, words):
    site.eren.report_model(state, external=external)
    tab.until(f"document.getElementById('model').innerText.includes({json.dumps(words)})")


def test_the_button_sends_and_shift_enter_makes_a_new_line(tab, site):
    tab.write("one", "Enter", modifiers=8)
    tab.write("two", "")
    assert tab.run("document.getElementById('text').value") == "one\ntwo" and site.eren.requests == []
    tab.run("document.getElementById('send').click()")
    assert until(lambda: site.eren.requests == ["one\ntwo"])


def test_enter_that_only_finishes_a_word_does_not_send(tab, site):
    """Input methods, for example for Tamil or Japanese, use Enter to accept a word."""
    tab.write("word", "")
    tab.run("document.getElementById('text').dispatchEvent(new KeyboardEvent('keydown',"
            "{key: 'Enter', isComposing: true, bubbles: true, cancelable: true}))")
    time.sleep(0.3)
    assert site.eren.requests == []


def test_a_reload_keeps_session_and_conversation(tab, site):
    tab.write("one")
    tab.shows("one")
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.querySelectorAll('#talk li').length === 1")
    tab.write("two")
    assert until(lambda: site.eren.requests == ["one", "two"])


def test_a_browser_that_does_not_start_properly_is_ended(tmp_path, monkeypatch):
    """Nobody else could end it: the test that wanted it never gets it."""
    started: list[Brave] = []
    real = Brave._connected

    def broken(self) -> Target:
        started.append(self)
        real(self)
        raise LookupError("invented")

    monkeypatch.setattr(Brave, "_connected", broken)
    with pytest.raises(LookupError):
        Brave(tmp_path / "profile")
    assert started[0].process.poll() is not None
    list_all = "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'brave.exe' } | ForEach-Object { $_.CommandLine }"
    assert until(lambda: str(tmp_path) not in subprocess.run(["powershell", "-NoProfile", "-Command", list_all],
                                                              capture_output=True, text=True, timeout=60).stdout)


def test_a_note_that_brave_is_still_writing_is_read_again(tmp_path, monkeypatch):
    real, refused = Path.read_text, []

    def busy(self, *arguments, **more) -> str:
        if self.name == "DevToolsActivePort" and len(refused) < 3:
            refused.append(self)
            raise PermissionError(13, "Permission denied")
        return real(self, *arguments, **more)

    monkeypatch.setattr(Path, "read_text", busy)
    started = Brave(tmp_path / "profile")
    started.end()
    assert len(refused) == 3 and started.process.poll() is not None


def test_a_browser_that_does_not_close_when_asked_is_ended_by_force(tmp_path, monkeypatch):
    """Brave can miss the request if it comes while it is still starting."""
    started = Brave(tmp_path / "profile")
    try:
        monkeypatch.setattr(started._browser, "ask", lambda *_a, **_k: {})
        started.end(polite=0.5)
        assert started.process.poll() is not None
    finally:
        started.process.kill()


def test_two_tabs_with_their_own_links_show_the_same(brave, site, tab):
    second = brave.tab(site.link())
    tab.write("from the first")
    second.until("document.getElementById('core') && document.getElementById('core').innerText.includes('Ready')")
    second.talk()
    second.shows("from the first")
    second.write("from the second")
    for each in (tab, second):  # one of them may get it a moment later
        each.shows("from the second")
    assert tab.lines() == second.lines()


def test_a_tab_opened_from_the_page_is_signed_in_and_a_fresh_one_is_not(brave, site):
    user = brave.user()
    first = brave.tab(site.link(), user)
    first.until("document.getElementById('core').innerText.includes('Ready')")
    first.run("void window.open('/')")
    assert until(lambda: len(brave.others(user)) == 2)
    assert until(lambda: all("Ready" in str(each.run("document.body.innerText")) for each in brave.others(user)))
    fresh = brave.tab(site.address + "/", user)
    fresh.shows("Press Enter in KYRON's window")
    assert fresh.run("document.getElementById('text').disabled") is True


def test_a_new_link_in_the_same_tab_works(tab, site):
    """Only the part after # changes then, and the browser does not load the page again."""
    tab.write("one")
    tab.shows("one")
    tab.go(site.link())
    tab.until("location.hash === '' && document.getElementById('core').innerText === 'Core: Ready'")
    tab.write("two")
    assert until(lambda: site.eren.requests == ["one", "two"])
    tab.shows("two")
    assert [text for _, text in tab.lines()] == ["You\none", "You\ntwo"]


def test_nothing_can_be_sent_while_a_new_link_signs_in(tab, site, monkeypatch):
    """It would go out without a key, and the refusal would end the new session."""
    real, go_on = server.LocalServer._result, threading.Event()

    def slow(self, client, route, body):
        if route is gate.Route.SIGN_IN:
            go_on.wait(10)
        return real(self, client, route, body)

    monkeypatch.setattr(server.LocalServer, "_result", slow)
    tab.go(site.link())
    tab.until("location.hash === ''")
    assert tab.run("document.getElementById('text').disabled") and tab.text("core") == "Core: Unknown"
    go_on.set()
    tab.until("!document.getElementById('text').disabled")
    tab.write("one")
    assert until(lambda: site.eren.requests == ["one"])


# -- links that do not work ------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["used", "replaced", "invented", "too long"])
def test_a_link_that_does_not_work(brave, site, kind):
    link = site.link()
    if kind == "used":
        site.sign_in.exchange(link.split("#")[1])
    elif kind == "replaced":
        site.link()
    else:
        link = site.address + "/#" + ("invented" if kind == "invented" else "x" * 20000)
    tab = brave.tab(link)
    tab.shows("This link no longer works. Press Enter in KYRON's window for a new one.")
    assert tab.run("location.hash") == "" and tab.text("model") == "AI model: Not connected"
    assert tab.run("sessionStorage.length") == 0 and tab.run("document.getElementById('text').disabled") is True


# -- states ----------------------------------------------------------------------------------------


def test_erens_state_and_the_model_are_shown_apart(tab, site):
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    tab.until("document.getElementById('core').innerText === 'Core: Working'")
    assert tab.text("model") == "AI model: Not connected" and not tab.run("document.getElementById('text').disabled")


def test_kyron_stopped_and_started_again_under_an_open_page(brave, monkeypatch):
    site = Site(monkeypatch)
    tab = brave.tab(site.link())
    tab.until("document.getElementById('core').innerText.includes('Ready')")
    for number in range(1, 4):
        site.messages.on_result(result(number, f"old answer {number}"))
    tab.talk()
    tab.shows("old answer 3")
    tab.write("kept text", "")
    assert until(lambda: site.server._waiting._value < server.MAX_WAITING)  # between two questions the page could only see that the connection is gone
    site.server.stop()
    tab.shows("KYRON was stopped. Start it again and use the new link.")
    assert tab.text("core") == "Core: Stopped" and tab.text("model") == "AI model: Not connected"
    assert tab.run("document.getElementById('text').disabled") and tab.run("document.getElementById('text').value") == "kept text"
    assert tab.run("sessionStorage.length") == 0
    again = Site(monkeypatch, site.port)
    try:
        tab.go(again.link())  # in the same tab, without loading the page again
        tab.until("document.getElementById('core').innerText.includes('Ready')")
        assert tab.run("document.getElementById('text').value") == "kept text"
        tab.talk()
        tab.key("Enter")
        assert until(lambda: again.eren.requests == ["kept text"])
        tab.shows("kept text")
        assert tab.lines() == [["message", "You\nkept text"]]  # the new run counts from the beginning again
        fresh = brave.tab(again.address + "/")
        fresh.shows("Not signed in. Press Enter in KYRON's window for a new link.")
    finally:
        again.server.stop()


def test_the_key_of_an_earlier_run_is_worthless(brave, monkeypatch):
    """KYRON was ended by force, so the page could not be told; then it was started again."""
    site = Site(monkeypatch)
    tab = brave.tab(site.link())
    tab.until("document.getElementById('core').innerText.includes('Ready')")
    with monkeypatch.context() as patch:
        patch.setattr(server, "_response", lambda *_: b"")
        site.server.stop()
        tab.shows("No connection to KYRON. Trying again")
    again = Site(monkeypatch, site.port)
    try:
        tab.shows("Session ended. Press Enter in KYRON's window for a new link.", 15)
        assert tab.run("sessionStorage.length") == 0 and again.eren.requests == []
        assert tab.text("core") == "Core: Unknown" and tab.run("document.getElementById('text').disabled")
    finally:
        again.server.stop()


def test_a_lost_connection_is_shown_and_comes_back(tab, site, monkeypatch):
    real = server.LocalServer._answer

    def broken(self, client):
        raise server._Gone

    monkeypatch.setattr(server.LocalServer, "_answer", broken)
    site.messages.on_result(result(1, "first"))
    tab.shows("No connection to KYRON. Trying again")
    assert tab.text("core") == "Core: Unknown" and tab.run("document.getElementById('text').disabled")
    monkeypatch.setattr(server.LocalServer, "_answer", real)
    tab.until("document.getElementById('core').innerText === 'Core: Ready'", 12)  # at most the longest pause
    tab.talk()
    assert [text for _, text in tab.lines()] == ["EREN\nfirst"]
    assert "No connection" not in tab.text("note") and not tab.run("document.getElementById('text').disabled")


def test_a_message_is_never_sent_twice_by_itself(tab, site, monkeypatch):
    """EREN gets it, but the page never hears of that."""
    real = server.LocalServer._result

    def lost(self, client, route, body):
        done = real(self, client, route, body)
        if route is gate.Route.MESSAGE:
            raise server._Gone
        return done

    monkeypatch.setattr(server.LocalServer, "_result", lost)
    tab.write("only once")
    tab.shows("It is unknown whether EREN received your message.")
    time.sleep(3)
    assert site.eren.requests == ["only once"] and tab.run("document.getElementById('text').value") == "only once"


@pytest.mark.parametrize("text, told", [("   ", ""), ("x" * 2001, "at most 2,000 characters"),
                                        ("\U0001f600" * 2001, "at most 2,000 characters")])
def test_what_cannot_be_sent_is_told_before(tab, site, text, told):
    tab.write(text)
    time.sleep(0.3)
    assert told in tab.text("note") and site.eren.requests == []
    assert tab.run("document.getElementById('text').value") == text


def test_the_longest_message_in_the_longest_signs_is_sent(tab, site):
    tab.write("\U0001f600" * 2000)
    assert until(lambda: site.eren.requests == ["\U0001f600" * 2000])


def test_errors_of_the_server_keep_the_text(tab, site, monkeypatch):
    def broken(_text):
        raise LookupError("PRIVATE-MARK")

    monkeypatch.setattr(site.messages, "send", broken)
    tab.write("one")
    tab.shows("KYRON could not handle this.")
    assert "PRIVATE" not in str(tab.run("document.body.innerText")) and tab.run("document.getElementById('text').value") == "one"
    monkeypatch.undo()


def test_too_many_tabs(brave, site):
    user, link = brave.user(), site.link()
    first = brave.tab(link, user)
    first.until("document.getElementById('core').innerText.includes('Ready')")
    for _ in range(server.MAX_WAITING):
        first.run("void window.open('/')")
    tabs = []
    assert until(lambda: len(brave.others(user)) == 1 + server.MAX_WAITING)
    tabs = brave.others(user)
    assert until(lambda: any("Too many KYRON tabs are open" in str(t.run("document.body.innerText")) for t in tabs))
    first.write("still possible")
    assert until(lambda: site.eren.requests == ["still possible"])


def test_dropped_messages_are_told(brave, site):
    for number in range(site.messages._limit + 5):
        site.messages.on_result(result(number, f"answer {number}"))
    tab = brave.tab(site.link())
    tab.shows("Older messages are no longer shown.")
    assert len(tab.lines()) == site.messages._limit


# -- the dashboard ---------------------------------------------------------------------------------

PLACES = ["home", "create", "develop", "record", "learn", "projects", "system"]
SEEN = "PLACES.filter(p => document.getElementById('place-' + p).getClientRects().length)"


def places(tab: Tab) -> object:
    """The workspaces that can be seen, the marked way and the address."""
    return tab.run(f"(() => {{ const PLACES = {PLACES}; return [{SEEN}, "
                   "[...document.querySelectorAll('.go[aria-current]')].map(e => e.dataset.place), location.hash]; })()")


def press(tab: Tab, key: str, **more: object) -> None:
    tab.run("document.activeElement.blur()")
    tab.run(f"void document.body.dispatchEvent(new KeyboardEvent('keydown', {{key: {json.dumps(key)}, bubbles: true, "
            f"cancelable: true, ...{json.dumps(more)}}}))")


def way(tab: Tab, name: str) -> None:
    tab.run(f"document.querySelector('.go[data-place={name}]').click()")


def test_every_workspace_opens_by_mouse_and_key_and_stays_after_a_reload(tab):
    for number, name in enumerate(PLACES, 1):
        expected = [[name], [name], "" if name == "home" else f"#/{name}"]
        press(tab, "1" if name != "home" else "2")
        press(tab, str(number))
        assert places(tab) == expected
        way(tab, "system" if name != "system" else "home")
        way(tab, name)
        assert places(tab) == expected and tab.run("document.title") == "KYRON"
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.getElementById('core').innerText === 'Core: Ready'")
    assert places(tab) == [["system"], ["system"], "#/system"]  # and it was no code: the page is still signed in


def test_back_leads_to_the_workspace_before(tab):
    way(tab, "learn")
    way(tab, "record")
    for expected in ("learn", "home"):
        tab.run("history.back()")
        tab.until(f"document.body.dataset.place === '{expected}'")
        assert places(tab)[0] == [expected]
    assert tab.text("core") == "Core: Ready"


@pytest.mark.parametrize("address", ["#/invented", "#/", "#/HOME", "#/constructor", "#/learn/x"])
def test_an_unknown_workspace_is_home_and_no_code(brave, site, address):
    user = brave.user()
    first = brave.tab(site.link(), user)
    first.until("document.getElementById('core').innerText.includes('Ready')")
    first.run(f"location.hash = {json.dumps(address)}")
    time.sleep(0.3)
    assert places(first)[0] == ["home"] and first.text("core") == "Core: Ready" and first.text("note") == ""


def test_a_new_link_works_from_every_workspace(tab, site):
    way(tab, "learn")
    tab.go(site.link())
    tab.until("location.hash === '' && document.getElementById('core').innerText === 'Core: Ready'")
    assert places(tab)[0] == ["home"]


def test_what_does_not_work_yet_says_so_and_nothing_is_invented(tab):
    assert "Coming soon" in str(tab.run("document.getElementById('missions').textContent"))
    for name in PLACES:
        way(tab, name)
        if name == "develop" and seen(tab, "#side-tabs"):  # in a narrow window half of it lies behind the other side
            tab.run("document.querySelector('#side-tabs [data-side=tools]').click()")
        text = tab.text(f"place-{name}")
        assert name in ("home", "projects", "system") or "Coming soon" in (text if name != "develop" else str(tab.run("document.getElementById('place-develop').textContent")))
        everything = str(tab.run("document.body.innerText")).replace("127.0.0.1:4710", "").replace("3D", "")
        assert not re.search(r"[0-9]", everything), (name, everything)  # no share, size, date or count
    way(tab, "learn")
    for name in ("notes", "cards", "flashcards", "galaxy"):
        tab.run(f"document.getElementById('tab-{name}').click()")
        assert ("Coming soon" in tab.text(name)) is (name == "galaxy")  # EREN's experience works since Web E1, notes since NO-1
        assert tab.run("[...document.querySelectorAll('#place-learn [role=tabpanel]')].filter(e => !e.hidden)"
                       ".map(e => e.id)") == [name]


def test_home_leads_to_the_knowledge_galaxy(tab):
    way(tab, "learn")
    tab.run("document.getElementById('tab-notes').click()")
    way(tab, "home")
    tab.run("document.getElementById('to-galaxy').click()")
    assert places(tab)[0] == ["learn"] and "Your notes will appear here" in tab.text("galaxy")


def test_the_conversation_goes_along_into_every_workspace(tab, site):
    tab.write("a begun text 3", "")  # the number is text, not a way to another workspace
    assert places(tab)[0] == ["home"]
    press(tab, "Escape")
    way(tab, "projects")
    assert tab.run("document.getElementById('text').value") == "a begun text 3" and not tab.run(MODE)
    press(tab, "k", ctrlKey=True)
    assert tab.run(MODE) and tab.run("document.activeElement.id") == "text"
    assert "Nothing has been said yet" in tab.text("lines")
    tab.run("document.getElementById('send').click()")
    assert until(lambda: site.eren.requests == ["a begun text 3"])
    tab.until("document.getElementById('talk').innerText.includes('a begun text 3')")
    way(tab, "create")
    assert tab.run(MODE) and tab.text("h-talk") == "EREN in Create"  # the dock goes along (Owner, 2026-12-27)
    site.messages.on_result(result(1, "the answer"))
    tab.shows("the answer")
    assert not tab.run(NEW)
    tab.run("document.getElementById('back').click()")
    site.messages.on_result(result(2, "another answer"))
    tab.until(NEW)
    tab.run("document.getElementById('news').click()")
    assert tab.run(MODE) and "another answer" in tab.text("talk") and not tab.run(NEW)


MODE = "document.getElementById('lines').getClientRects().length > 0"  # the conversation is in the middle of the window
NEW = "document.getElementById('news').getClientRects().length > 0"  # the status bar tells of a new answer
OPEN = "document.body.classList.contains('open')"


def test_only_an_answer_after_a_reload_is_announced_as_new(tab, site):
    """The conversation so far comes back with the reload; it is no news."""
    tab.talk()
    site.messages.on_result(result(1, "an old answer"))
    tab.shows("an old answer")
    way(tab, "learn")
    tab.run("document.getElementById('back').click()")
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.querySelectorAll('#talk li').length === 1 && "
              "document.getElementById('core').innerText === 'Core: Ready'")
    assert places(tab)[0] == ["learn"] and not tab.run(MODE) and not tab.run(NEW)
    site.messages.on_result(result(2, "a new answer"))
    tab.until(NEW)


def test_an_answer_that_came_while_the_connection_was_lost_is_announced(tab, site, monkeypatch):
    """That is no reload: the page has not shown it before."""
    way(tab, "learn")
    real = server.LocalServer._answer

    def broken(self, client):
        raise server._Gone

    monkeypatch.setattr(server.LocalServer, "_answer", broken)
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING))  # ends the request that is still waiting
    tab.shows("No connection to KYRON. Trying again")
    site.messages.on_result(result(1, "came meanwhile"))
    assert not tab.run(NEW)
    monkeypatch.setattr(server.LocalServer, "_answer", real)
    tab.until(NEW, 12)


@pytest.mark.parametrize("start, then", [("home", "system"), ("create", "learn"), ("create", "home")])
def test_the_conversation_does_not_open_over_a_workspace_chosen_meanwhile(tab, site, monkeypatch, start, then):
    """The workspace is changed after a message was sent and before KYRON has confirmed it."""
    real, confirm = server.LocalServer._result, threading.Event()

    def slow(self, client, route, body):
        done = real(self, client, route, body)
        if route is gate.Route.MESSAGE:
            confirm.wait(10)
        return done

    monkeypatch.setattr(server.LocalServer, "_result", slow)
    way(tab, start)
    tab.write("one")
    assert until(lambda: site.eren.requests == ["one"])
    way(tab, then)
    confirm.set()
    tab.until("document.getElementById('text').value === ''")  # confirmed
    assert places(tab)[0] == [then] and tab.run(OPEN) == (then != "home")  # the dock stands beside it, never over it
    assert tab.run("getComputedStyle(document.getElementById('stage')).visibility") == "visible"
    site.messages.on_result(result(1, "the answer"))
    tab.until(NEW if then == "home" else "document.getElementById('talk').innerText.includes('the answer')")  # so the answer is not missed


@pytest.mark.parametrize("name, says, not_any_more", [
    ("system", "", "The settings of KYRON"),
    ("projects", "", "in one place"),
    ("record", "", "good moments"),
    ("learn", "Your notes will appear here as stars.", "belongs together")])
def test_the_corrected_wording(tab, name, says, not_any_more):
    size(tab, 1366, 768)
    way(tab, name)
    assert says in tab.text(f"place-{name}") and not_any_more not in tab.text(f"place-{name}")


def test_settings_is_a_real_button_since_the_quick_tools_work(tab):  # Web SY-8; it was "Coming soon" before
    way(tab, "system")
    size(tab, 1920, 1080)
    tools = tab.text("quick-tools")
    assert "Settings" in tools and "Coming soon" not in tools
    assert tab.run("[...document.querySelectorAll('#quick-tools li')].every(e => e.querySelector('button[data-tool]:not(:disabled)'))")


APP_ROWS = ("[...document.querySelectorAll('#app-list li')].map(e => [e.querySelector('b').textContent, "
            "e.querySelector('small').textContent, e.querySelector('button').textContent])")


def show_apps(tab: Tab) -> None:
    way(tab, "system")
    tab.run("document.getElementById('show-apps').click()")
    tab.until("document.querySelectorAll('#app-list li').length === 15")


def test_the_fifteen_applications_and_their_settings(tab, site):
    """Web M5-A: ON or OFF for EREN, and whether the application is installed, are two different things."""
    show_apps(tab)
    rows = tab.run(APP_ROWS)
    assert [row[0] for row in rows] == list(APPS.values()) and all(row[2] == "OFF" for row in rows)
    assert dict((row[0], row[1]) for row in rows)["Blender"] == "Not installed" and rows[0][1] == "Installed"
    tab.run("document.querySelector('[data-app=vlc]').focus(); document.querySelector('[data-app=vlc]').click()")
    tab.until("document.querySelector('[data-app=vlc]').textContent === 'ON'")
    assert site.eren.on == {"vlc"} and [row[0] for row in tab.run(APP_ROWS) if row[2] == "ON"] == ["VLC media player"]
    assert tab.run("document.activeElement.dataset.app") == "vlc"
    assert tab.run("document.activeElement.getAttribute('aria-checked')") == "true"
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.getElementById('core').innerText === 'Core: Ready'")
    show_apps(tab)
    assert tab.run("document.querySelector('[data-app=vlc]').textContent") == "ON" and site.eren.requests == []


def test_a_setting_that_was_not_saved_stays_and_is_told(tab, site):
    show_apps(tab)
    site.eren.disk_full = True
    tab.run("document.querySelector('[data-app=steam]').click()")
    tab.until("document.getElementById('app-note').textContent === 'The setting could not be saved. Nothing was changed.'")
    assert tab.run("document.querySelector('[data-app=steam]').textContent") == "OFF"


def test_damaged_settings_are_explained_and_only_the_user_starts_again(tab, site):
    note = "The file with your application settings is damaged. For safety every application counts as OFF."
    site.eren.settings = (note, False, True)
    show_apps(tab)
    assert tab.text("app-why") == note and seen(tab, "#reset-apps")
    assert tab.run("[...document.querySelectorAll('#app-list button')].every(e => e.disabled && e.textContent === 'OFF')")
    assert tab.run(APP_ROWS)[0][1] == "Installed"  # OFF for safety is not "not installed"
    tab.run("document.getElementById('reset-apps').click()")
    tab.until("document.getElementById('app-problem').hidden")
    assert tab.run("[...document.querySelectorAll('#app-list button')].every(e => !e.disabled && e.textContent === 'OFF')")


def test_settings_that_cannot_be_read_now_offer_no_new_start(tab, site):
    site.eren.settings = ("Your application settings cannot be read now.", False, False)
    show_apps(tab)
    assert seen(tab, "#app-why") and tab.run("document.getElementById('reset-apps').hidden")


def test_the_applications_have_the_keyboard_until_they_are_closed(tab):
    show_apps(tab)
    press(tab, "3")
    press(tab, "k", ctrlKey=True)
    assert places(tab)[0] == ["system"] and not tab.run("document.body.classList.contains('open')")
    tab.run("document.getElementById('close-apps').click()")
    assert not tab.run("document.getElementById('apps').open")
    press(tab, "3")
    assert places(tab)[0] == ["develop"]


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (768, 1024), (390, 844), (360, 560)])
def test_the_applications_fit_every_window(tab, width, height):
    size(tab, width, height)
    way(tab, "system")
    assert seen(tab, "#show-apps")
    show_apps(tab)
    assert tab.run("(() => { const r = document.getElementById('apps').getBoundingClientRect(); "
                   "return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; })()")
    assert tab.run("(() => { const e = document.getElementById('app-list'); return e.scrollWidth <= e.clientWidth; })()")
    assert seen(tab, "#close-apps")


def test_erens_core_shows_the_real_state(brave, site, tab):
    assert tab.text("state") == "Ready" and tab.run("document.body.dataset.core") == "ready"
    stranger = brave.tab(site.address + "/")
    stranger.shows("Not signed in.")
    assert stranger.text("state") == "Not connected" and stranger.run("document.body.dataset.core") == "unknown"
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    tab.until("document.getElementById('state').innerText === 'Working'")
    way(tab, "system")
    assert (tab.text("system-core"), tab.text("system-model")) == ("Working", "Not connected")
    way(tab, "home")
    site.server.stop()
    tab.until("document.getElementById('state').innerText === 'Stopped'")


def picture(tab: Tab, name: str) -> object:
    return tab.run(f"document.getElementById('{name}').toDataURL()")


def test_only_the_wave_moves_and_only_while_eren_works(tab, site):
    ring, wave = picture(tab, "ring"), picture(tab, "wave")
    time.sleep(0.4)
    assert (picture(tab, "ring"), picture(tab, "wave")) == (ring, wave)
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    tab.until("document.getElementById('state').innerText === 'Working'")
    ring, wave = picture(tab, "ring"), picture(tab, "wave")
    tab.until(f"document.getElementById('wave').toDataURL() !== {json.dumps(wave)}")
    assert picture(tab, "ring") == ring


def test_nothing_moves_if_windows_shall_show_fewer_animations(tab, site):
    tab.ask("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    tab.until("document.getElementById('state').innerText === 'Working'")
    wave = picture(tab, "wave")
    time.sleep(0.4)
    assert picture(tab, "wave") == wave
    assert tab.run("document.getAnimations().length") == 0


def test_the_logo_is_shown_in_system(tab, site):
    size(tab, 1920, 1080)
    way(tab, "system")
    tab.until("document.querySelector('.logo').naturalWidth > 0")
    assert tab.run("document.querySelector('.logo').src") == site.address + "/logo.webp"


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (360, 560)])
def test_everything_can_be_reached_at_every_size(tab, site, width, height):
    site.messages.on_result(result(1, "x" * 600))
    tab.until("document.querySelectorAll('#talk li').length === 1")
    tab.ask("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
    inside = ("(() => [...document.querySelectorAll('.go, #text, #send, #notice, #core, #to-galaxy, #show-missions')]"
              ".filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < 0 || r.top < 0 "
              "|| r.right > innerWidth + 1 || r.bottom > innerHeight + 1); }).map(e => e.id || e.innerText))()")
    for name in PLACES:
        way(tab, name)
        for _ in range(2):  # without and with the conversation
            assert tab.run(inside) == [] and tab.run("document.documentElement.scrollWidth <= innerWidth"), name
            press(tab, "k", ctrlKey=True)
    shown = "document.getElementById('missions').getBoundingClientRect().left < innerWidth && " \
            "getComputedStyle(document.getElementById('missions')).visibility === 'visible'"
    if width <= 1240:
        assert not tab.run(shown)
        tab.run("document.getElementById('show-missions').click()")
        tab.until(shown)
        press(tab, "Escape")
        tab.until(f"!({shown})")
    else:
        assert tab.run(shown)


ASIDES = {
    "record": ["Record control", "Scene management", "Audio levels", "Recent recordings"],
    "projects": ["Project details", "Project actions", "Project assets"],
    "system": ["System controls", "System security", "System maintenance", "Backup & restore"],
    "learn": ["Learning cards", "EREN experience", "Summaries", "Recently added"],
}


def size(tab: Tab, width: int, height: int) -> None:
    tab.ask("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)


def seen(tab: Tab, selector: str) -> bool:
    """Whether a user really sees the element: it has a place, is visible and is not covered in its middle."""
    return tab.run(f"""(() => {{ const e = document.querySelector({json.dumps(selector)});
        const r = e.getBoundingClientRect();
        const top = document.elementFromPoint(r.x + r.width / 2, r.y + Math.min(r.height, innerHeight - r.y) / 2);
        return r.width > 0 && getComputedStyle(e).visibility === 'visible' && e.contains(top); }})()""")


# -- the one conversation in all seven workspaces -----------------------------------------------------

AROUND = ["#side .go[data-place=home]", "#side .go[data-place=system]", "#missions h2", "#core", "#model", "#notice"]
WORKSPACE = "[...document.querySelectorAll('#stage *')].filter(e => e.getClientRects().length)"


@pytest.mark.parametrize("name", PLACES)
def test_the_conversation_is_hidden_until_ctrl_k_and_after_it(tab, site, name):
    size(tab, 1920, 1080)
    way(tab, name)
    if name == "learn":
        tab.run("document.getElementById('tab-notes').click()")
    for _ in range(2):
        assert not tab.run(MODE)
        if name == "home":  # only Home has the message field, as a part of the workspace
            assert seen(tab, "#text") and not seen(tab, "#back")
        else:
            assert tab.run("[...document.querySelectorAll('#conversation *')].every(e => !e.getClientRects().length)")
            assert tab.run("document.getElementById('stage').clientHeight === "
                           "document.querySelector('main').clientHeight")
        assert tab.run(WORKSPACE + ".some(e => getComputedStyle(e).visibility === 'visible')")
        assert all(seen(tab, part) for part in AROUND)
        press(tab, "k", ctrlKey=True)
        assert tab.run(MODE) and seen(tab, "#text") and seen(tab, "#back")
        assert tab.run("document.activeElement.id") == "text" and tab.text("back") == ("Back to Home" if name == "home" else "Close")
        around = [part for part in AROUND if name == "home" or part != "#missions h2"]  # the dock takes the place of Mission Center
        assert all(seen(tab, part) for part in around) and places(tab)[0] == [name]
        if name == "home":
            assert tab.run(WORKSPACE + ".every(e => getComputedStyle(e).visibility === 'hidden')")  # replaced, not covered
        else:
            stage, dock = boxes(tab, "#stage", "#conversation")
            assert stage["right"] <= dock["left"] + 1 and stage["width"] > 1300 and dock["width"] > 300  # both, and nothing is covered
            assert tab.run(WORKSPACE + ".some(e => getComputedStyle(e).visibility === 'visible')")
        press(tab, "k", ctrlKey=True)
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.getElementById('core').innerText === 'Core: Ready'")
    assert places(tab)[0] == [name] and not tab.run(MODE)


@pytest.mark.parametrize("name", PLACES)
def test_ctrl_k_brings_every_workspace_back_as_it_was(tab, name):
    size(tab, 1280, 300)  # lower than any real window, so that there is something to scroll
    way(tab, name)
    if name == "learn":
        tab.run("document.getElementById('tab-notes').click()")
    tab.run("document.querySelector('#stage > :not([hidden])').scrollTop = 40")
    tab.run(f"document.querySelector('.go[data-place={name}]').focus()")
    state = ("JSON.stringify([document.activeElement.dataset.place, document.querySelector('#stage > :not([hidden])')"
             ".scrollTop, " + WORKSPACE + ".map(e => [e.id, e.getBoundingClientRect(), e.innerText])])")
    if name == "system":
        tab.until("document.querySelector('#rings small').textContent !== 'Not measured'")  # it goes on measuring beside the dock
    before = tab.run(state)
    assert name != "create" or json.loads(before)[1] == 40  # Develop fits without scrolling since Web V1
    press(tab, "k", ctrlKey=True)
    assert tab.run(MODE)
    press(tab, "k", ctrlKey=True)
    after = tab.run(state)
    assert not tab.run(MODE) and after == before, [pair for pair in zip(json.loads(before)[2], json.loads(after)[2]) if pair[0] != pair[1]][:3]


SIZES = [(1920, 1080), (1366, 768), (1280, 720), (1024, 768), (768, 1024), (390, 844), (360, 560)]


@pytest.mark.parametrize("width, height", SIZES)
def test_no_workspace_has_to_be_scrolled(tab, width, height):
    size(tab, width, height)
    cut = ("[...document.querySelectorAll('#stage > :not([hidden]), #stage > :not([hidden]) :is(section, header, h2, "
           "[role=tabpanel], .app)')].filter(e => e.getClientRects().length && (e.scrollHeight > e.clientHeight + 1 || "
           "e.scrollWidth > e.clientWidth + 1)).map(e => [e.id || e.textContent.trim().slice(0, 20), e.scrollHeight, "
           "e.clientHeight, e.scrollWidth, e.clientWidth])")
    for name in PLACES:
        way(tab, name)
        for tab_ in ("notes", "cards", "flashcards", "galaxy") if name == "learn" else [None]:
            if tab_:
                tab.run(f"document.getElementById('tab-{tab_}').click()")
            assert tab.run(cut) == [], name
            titles = "[...document.querySelectorAll('#stage > :not([hidden]) :is(h2, .plan b)')]"
            there = titles + ".filter(e => e.closest('[hidden]') || e.getClientRects().length).map(e => e.textContent)"
            found = tab.run(there)
            if name == "develop" and seen(tab, "#side-tabs"):  # since Web V1 one column beside the tall editor, with two sides
                tab.run("document.querySelector('#side-tabs [data-side=tools]').click()")
                assert tab.run(cut) == [], name
                found += tab.run(there)
                # in a low window the list of files needs the room
                found += [title for title, least in (("Code snippets", 800), ("Recent files", 640)) if height <= least]
            assert set(found) == set(tab.run(titles + ".map(e => e.textContent)")), name  # all there
    way(tab, "system")
    assert tab.run("document.querySelector('.logo').getBoundingClientRect().bottom <= "
                   "document.getElementById('stage').getBoundingClientRect().bottom")


SPILLED = """[...document.querySelectorAll('#stage > :not([hidden]) *, #missions *')].filter(e =>
    !e.closest('#name') && e.getClientRects().length && getComputedStyle(e).visibility === 'visible'
    && [...e.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())).map(e => {
    const words = document.createRange(); words.selectNodeContents(e);
    const text = words.getBoundingClientRect(), box = e.closest('li, button, .cells div, .rows div, .fact, section, div, aside')
        .getBoundingClientRect();
    const card = e.closest('section, .fact') || document.body, frame = card.getBoundingClientRect();
    const margin = parseFloat(getComputedStyle(card).paddingRight); // the free edge inside a card stays free as well
    return [e.textContent.trim().slice(0, 24), Math.round(Math.max(text.right - box.right, box.left - text.left,
        text.right - frame.right + margin))]; })
    .filter(one => one[1] > 1)"""


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 1080), (1536, 730), (1320, 768), (1300, 900), (1280, 1080), (1260, 900),
                                           (1241, 720), (1241, 768), (1241, 1080), (901, 768), (900, 1080), (721, 1080),
                                           (721, 768), (721, 600)])
def test_no_text_sticks_out_of_its_box(tab, width, height):
    size(tab, width, height)
    if width <= 1240:  # there the column at the side has to slide away first
        tab.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    for name in PLACES:
        way(tab, name)
        for tab_ in ("notes", "cards", "flashcards", "galaxy") if name == "learn" else [None]:
            if tab_:
                tab.run(f"document.getElementById('tab-{tab_}').click()")
            assert tab.run(SPILLED) == [], (name, tab_)


def test_what_kyron_has_to_tell_is_seen_without_the_conversation(tab, site):
    """The hidden conversation must not hide that nothing works any more."""
    site.server.stop()
    tab.until("document.getElementById('core').innerText !== 'Core: Ready'")
    for _ in range(2):
        tab.until("document.getElementById('note').textContent !== ''")
        assert seen(tab, "#note")
        press(tab, "k", ctrlKey=True)


@pytest.mark.parametrize("width, height", SIZES)
def test_mission_center_has_the_same_cards_in_every_workspace(tab, width, height):
    size(tab, width, height)
    cards = ("[...document.querySelectorAll('#missions section')].filter(e => e.getClientRects().length).map(e => {"
             "const s = getComputedStyle(e), h = getComputedStyle(e.querySelector('h3')); return [s.borderRadius, "
             "s.borderTopWidth, s.backgroundColor, h.textTransform, e.querySelectorAll(':scope > .icon').length, "
             "e.scrollHeight <= e.clientHeight + 1 && e.scrollWidth <= e.clientWidth + 1]; })")
    looks = []
    for name in PLACES:
        way(tab, name)
        if name == "learn":
            tab.run("document.getElementById('tab-notes').click()")  # the galaxy has no column at the side
        if width <= 1240:
            tab.run("document.getElementById('show-missions').click()")
        found = tab.run(cards)
        assert len(found) >= (3 if name == "projects" else 4) and all(card[3:] == ["uppercase", 1, True] for card in found), (name, found)
        looks += found
        assert tab.run("(e => e.scrollHeight <= e.clientHeight && e.scrollWidth <= e.clientWidth)"
                       "(document.getElementById('missions'))"), name
        rings = tab.run("[...document.querySelectorAll('#missions .share')].map(e => e.getBoundingClientRect().width)"
                        ".filter(Boolean)")
        assert len(rings) == (name in ("home", "create", "develop")) and all(ring > 240 for ring in rings)
        assert not re.search("[0-9]", tab.text("missions"))  # an empty ring, no invented share
    assert all(look == looks[0] for look in looks)
    if width <= 1240:
        tab.until("document.getElementById('close-missions').getBoundingClientRect().right <= innerWidth")
        assert seen(tab, "#close-missions")


@pytest.mark.parametrize("width, height", SIZES)
def test_home_has_the_input_under_eren(tab, width, height):
    size(tab, width, height)
    tools = "[...document.querySelectorAll('#tools button')].map(e => [e.innerText.trim(), e.disabled])"
    assert tab.run(tools) == [["Type", False], ["File", True], ["Image", True], ["PDF", True], ["Code", True]]
    assert seen(tab, "#text") and seen(tab, "#send") and tab.run("document.getElementById('mic')") is None  # no voice input (Web QM-1)
    said = tab.run("document.getElementById('conversation').innerText")
    assert "coming soon" in said.lower() and "listening" not in tab.run("document.body.innerText").lower()
    core, field, main = boxes(tab, "#name", "#form", "main")
    assert core["bottom"] <= field["top"] and field["left"] >= main["left"] and field["right"] <= main["right"]
    tab.run("document.querySelector('#tools button').click()")
    assert tab.run("document.activeElement.id") == "text" and not tab.run(MODE)


def test_a_message_from_home_opens_the_conversation_for_the_answer(tab, site):
    tab.run("document.getElementById('text').focus()")
    tab.ask("Input.insertText", text="from Home")
    tab.key("Enter")
    assert until(lambda: site.eren.requests == ["from Home"])
    tab.until(MODE)
    site.messages.on_result(result(1, "the answer"))
    tab.shows("the answer")
    assert not seen(tab, "#tools button") and tab.run("document.querySelectorAll('textarea:not(#lesson-solution, #jot-text, #fc-question, #fc-answer)').length") == 1
    press(tab, "k", ctrlKey=True)
    assert not tab.run(MODE) and seen(tab, "#text") and seen(tab, "#name") and not tab.run(NEW)


def test_a_new_answer_is_told_in_the_status_bar_also_at_home(tab, site):
    assert not tab.run(NEW)
    site.messages.on_result(result(1, "the answer"))
    tab.until(NEW)
    assert not tab.run(MODE) and seen(tab, "#news") and "the answer" not in tab.run("document.body.innerText")
    press(tab, "k", ctrlKey=True)
    assert seen(tab, "#talk li") and not tab.run(NEW)


# -- the workspace Create ----------------------------------------------------------------------------

SECTIONS = ["Quick create", "Recent creations", "AI inspiration", "Quick actions", "Continue current project",
            "Favourite templates"]


def boxes(tab: Tab, *selectors: str) -> list[dict]:
    return tab.run(f"{json.dumps(selectors)}.map(s => document.querySelector(s).getBoundingClientRect().toJSON())")


@pytest.fixture
def create(tab) -> Tab:
    size(tab, 1920, 1080)
    way(tab, "create")
    return tab


def test_create_shows_its_sections(create):
    titles = create.run("[...document.querySelectorAll('#place-create h2')].map(e => e.textContent)")
    assert titles == SECTIONS and create.run("document.querySelectorAll('#place-create h1').length") == 1


def test_the_create_hub_tells_honestly_about_project_stage_and_recommendation(create):
    assert create.run("document.getElementById('h-create').textContent") == "Create Hub"
    found = create.run("[...document.querySelectorAll('#making > div')].map(e => [...e.children].map(c => "
                       "c.innerText.split('\\n').filter(Boolean)))")
    assert found == [[["CURRENT PROJECT"], ["None open"]],
                     [["CURRENT STAGE"], ["Ideation", "Planning", "Creation", "Editing", "Export"]],
                     [["AI RECOMMENDATION"], ["EREN can suggest a next step once its AI model is connected."]]]
    # no stage is claimed: none is marked, and all look alike
    assert create.run("document.querySelectorAll('#making [aria-current]').length") == 0
    looks = create.run("[...document.querySelectorAll('#making li')].map(e => [getComputedStyle(e).color, "
                       "getComputedStyle(e.querySelector('i')).borderColor])")
    assert len(looks) == 5 and all(look == looks[0] for look in looks)
    buttons = create.run("[...document.querySelectorAll('#create-hub button')].map(e => [e.innerText, e.disabled])")
    assert buttons == [["Go to Projects", False], ["Not now", True]]
    create.run("document.querySelector('#create-hub button').click()")
    assert places(create)[0] == ["projects"]


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_the_create_hub_is_a_real_header_at_every_size(create, width, height):
    size(create, width, height)
    if width <= 1240:
        create.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    hub, words, making, quick = boxes(create, "#create-hub", "#create-hub .words", "#making", "#quick")
    assert abs(hub["width"] - quick["width"]) < 1 and hub["bottom"] <= quick["top"]  # the whole width, above the rest
    assert seen(create, "#h-create") and "None open" in create.text("making")
    if width > 720:
        art, end = boxes(create, "#create-hub .art", "#create-hub .pair")
        assert hub["height"] >= 130 and 90 <= art["width"] and art["right"] <= min(words["left"], making["left"])
        assert all(inner["top"] >= hub["top"] and inner["bottom"] <= hub["bottom"] for inner in (art, words, making, end))
        assert "Export" in create.text("making") and "AI model" in create.text("making")
        assert seen(create, "#create-hub button")
    assert create.run("(e => e.scrollHeight <= e.clientHeight)(document.getElementById('place-create'))")
    titles = create.run("[...document.querySelectorAll('#place-create h2')].every(e => e.getClientRects().length)")
    assert titles  # every section is still below it


def test_create_is_laid_out_like_the_reference(create):
    quick, recent, ideas, actions, current, templates, stage = boxes(
        create, "#quick", "#recent-creations", "#ideas", "#quick-actions", "#current", "#templates", "#stage")
    whole = quick["width"]
    for row in ([recent, ideas, actions], [current, templates]):  # under the quick start: three beside each other, two
        assert len({round(e["top"]) for e in row}) == len({round(e["bottom"]) for e in row}) == 1
        assert all(one["right"] <= next_["left"] for one, next_ in zip(row, row[1:]))
        assert abs(row[0]["left"] - quick["left"]) < 1 and abs(row[-1]["right"] - quick["right"]) < 1
    assert quick["bottom"] <= recent["top"] and recent["bottom"] <= current["top"]
    assert 0.38 < current["width"] / whole < 0.45 and 0.30 < recent["width"] / whole < 0.37
    assert create.run("(e => e.scrollHeight <= e.clientHeight)(document.getElementById('place-create'))")
    assert stage["bottom"] - templates["bottom"] < 30  # it fills the window


def test_create_offers_openshot_and_obs_and_says_that_they_are_not_connected(create):
    tiles = create.run("[...document.querySelectorAll('#place-create .app')].map(e => e.innerText.split('\\n')"
                       ".map(s => s.trim()).filter(Boolean))")
    assert [tile[0] for tile in tiles] == ["OpenShot", "OBS Studio", "New folder", "Import assets"]
    assert all("Coming soon" in tile for tile in tiles)
    assert ["Not connected" in tile for tile in tiles] == [True, True, False, False]  # two applications, two actions
    assert create.run("document.querySelectorAll('.app :is(a, button), button.app').length") == 0  # nothing to press
    assert create.run("[...document.querySelectorAll('#current button')].map(e => [e.innerText, e.disabled])") == [
        ["Continue", True], ["Project details", True]]


@pytest.mark.parametrize("name", ["Blender", "Adobe", "Premiere", "Godot", "After Effects", "Photoshop"])
def test_create_no_longer_offers_other_applications(create, name):
    assert name.lower() not in create.text("place-create").lower()


def test_create_invents_nothing(create):
    text = create.text("place-create")
    assert not re.search(r"[0-9]", text) and "\\" not in text and ".exe" not in text
    for title in ("Recent creations", "AI inspiration", "Continue current project", "Favourite templates"):
        assert "Coming soon" in create.run("[...document.querySelectorAll('#place-create section')].find("
                                           f"e => e.querySelector('h2').textContent === {json.dumps(title)}).innerText")


def test_ctrl_k_opens_the_dock_beside_create_and_closes_it(create, site):
    site.messages.on_result(result(1, "an earlier answer"))
    create.until("document.querySelectorAll('#talk li').length === 1")
    assert seen(create, "#place-create h1") and not create.run(MODE)
    press(create, "k", ctrlKey=True)
    assert create.run(MODE) and seen(create, "#talk li") and seen(create, "#place-create h1")  # beside each other
    assert create.run("document.activeElement.id") == "text" and places(create)[1:] == [["create"], "#/create"]
    create.write("from Create")
    assert until(lambda: site.eren.requests == ["from Create"])
    create.shows("from Create")
    press(create, "k", ctrlKey=True)
    assert seen(create, "#place-create h1") and not create.run(MODE) and not seen(create, "#talk li")


def test_create_comes_back_as_it_was_left(create):
    size(create, 1280, 330)  # lower than any real window, so that there is something to scroll
    create.run("document.querySelector('#place-create').scrollTop = 90")
    create.run("document.querySelector('#quick-actions [data-go=projects]').focus({preventScroll: true})")
    create.run("document.getElementById('text').value = 'a begun text'")
    state = ("[document.getElementById('place-create').scrollTop, document.activeElement.dataset.go, "
             "document.getElementById('text').value, document.getElementById('stage').clientHeight]")
    before = create.run(state)
    assert before[0] == 90
    keys = ("void document.activeElement.dispatchEvent(new KeyboardEvent('keydown', "
            "{key: 'k', ctrlKey: true, bubbles: true}))")
    create.run(keys)
    assert create.run(MODE) and create.run("document.activeElement.id") == "text"
    during = create.run(state)
    assert during[2:] == before[2:]  # the begun text and the size of the workspace stay
    create.run(keys)
    assert not create.run(MODE) and create.run(state) == before


@pytest.mark.parametrize("leave", ["Escape", "back"])
def test_there_are_other_ways_back_to_create(create, leave):
    create.run("document.querySelector('#place-create [data-go=conversation]').click()")
    assert create.run(MODE) and create.run("document.activeElement.id") == "text"
    if leave == "Escape":
        press(create, "Escape")
    else:
        create.run(f"document.getElementById('{leave}').click()")
    assert not create.run(MODE) and seen(create, "#place-create h1")


def test_navigation_missions_and_status_stay_visible_in_both_modes(create):
    for _ in range(2):
        for part in ("#side .go[data-place=home]", "#side .go[data-place=system]", "#missions h2", "#core", "#model",
                     "#notice"):
            assert seen(create, part) or (part == "#missions h2" and create.run(MODE)), part  # there the dock stands
        press(create, "k", ctrlKey=True)
    press(create, "k", ctrlKey=True)
    assert create.run(MODE)
    way(create, "learn")  # the navigation also works from the conversation
    assert places(create)[0] == ["learn"] and create.run(MODE) and seen(create, "#h-learn")
    way(create, "create")
    assert seen(create, "#place-create h1") and create.run(MODE)


def test_the_quick_actions_only_lead_to_what_is_there(create):
    for name in ("record", "projects"):
        way(create, "create")
        create.run(f"document.querySelector('#quick-actions [data-go={name}]').click()")
        assert places(create)[0] == [name]


def test_the_conversation_is_one_and_the_same_everywhere(create, site):
    count = "['[role=log]', 'textarea:not(#lesson-solution, #jot-text, #fc-question, #fc-answer)', 'nav', 'aside'].map(e => document.querySelectorAll(e).length)"
    assert create.run(count) == [1, 1, 1, 1]
    press(create, "k", ctrlKey=True)
    create.write("one")
    assert until(lambda: site.eren.requests == ["one"])
    site.messages.on_result(result(1, "the answer"))
    create.shows("the answer")
    way(create, "home")
    create.talk()
    assert [text for _, text in create.lines()] == ["You\none", "EREN\nthe answer"]


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (360, 560)])
def test_create_and_its_conversation_fit_every_size(create, site, width, height):
    site.messages.on_result(result(1, "x" * 900))
    size(create, width, height)
    create.until("document.querySelectorAll('#talk li').length === 1")
    if width <= 1240:  # there Mission Center has to slide away first
        create.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    for _ in range(2):
        assert create.run("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll("
                          "'#place-create, #place-create section, #lines, #talk')]"
                          ".every(e => e.scrollWidth <= e.clientWidth + 1 && (e.localName !== 'section' "
                          "|| e.id === 'place-create' || e.scrollHeight <= e.clientHeight + 1))")
        assert create.run("[...document.querySelectorAll('#text, #send, #notice, .go')].every(e => {"
                          "const r = e.getBoundingClientRect(); "
                          "return !r.width || r.left >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1; })")
        press(create, "k", ctrlKey=True)
    press(create, "k", ctrlKey=True)
    assert seen(create, "#back")
    cut = create.run("(() => { const a = document.getElementById('back').getBoundingClientRect(), "
                     "b = document.getElementById('show-missions').getBoundingClientRect(); "
                     "return b.width > 0 && a.right > b.left && a.bottom > b.top; })()")
    assert not cut


# -- the workspace Develop ---------------------------------------------------------------------------

PANELS = ["Project files", "Recent files", "Code snippets", "Output", "EREN", "Problems", "Tests", "Git"]  # since Web V1; the editor itself has no title


@pytest.fixture
def develop(tab) -> Tab:
    size(tab, 1920, 1080)
    way(tab, "develop")
    return tab


def test_develop_shows_all_its_sections(develop):
    words = "e => e.textContent"  # on the screen some titles are in capitals
    assert develop.run("document.getElementById('h-develop').textContent") == "Develop"
    assert develop.run(f"[...document.querySelectorAll('#place-develop h2')].map({words})") == PANELS
    assert develop.run("document.querySelectorAll('#place-develop #editor iframe').length") == 1


def test_develop_gives_the_editor_the_whole_height(develop):
    """The Owner's wish of 2026-12-26: a tall editor for easy coding, everything else around it."""
    hub, files, editor, tools, stage = boxes(develop, "#hub", "#code-files", "#editor", "#code-tools", "#stage")
    whole = hub["width"]
    assert hub["bottom"] <= editor["top"] and hub["height"] < 60  # one line
    assert files["right"] <= editor["left"] and editor["right"] <= tools["left"]
    assert abs(files["top"] - editor["top"]) < 1 and abs(tools["bottom"] - editor["bottom"]) < 1
    assert editor["height"] > 0.85 * stage["height"] and editor["height"] > editor["width"]  # taller than wide
    assert 0.60 < editor["width"] / whole < 0.75
    assert develop.run("(e => e.scrollHeight <= e.clientHeight)(document.getElementById('place-develop'))")
    left = boxes(develop, "#explorer", "#recent", "#snippets")
    right = boxes(develop, "#change", "#problems", "#testing", "#git")
    for column in (left, right):
        assert [e["top"] for e in column] == sorted(e["top"] for e in column) and len({round(e["left"]) for e in column}) == 1


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_the_header_of_develop_is_at_the_top_at_every_size(develop, width, height):
    size(develop, width, height)
    if width <= 1240:
        develop.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    hub, title, project, bench = boxes(develop, "#hub", "#h-develop", "#choose-project", "#bench")
    assert hub["bottom"] <= bench["top"] and abs(hub["width"] - bench["width"]) < 1 and seen(develop, "#h-develop")
    assert title["right"] <= project["left"] and project["right"] <= hub["right"] and project["height"] < 40
    if width > 720:
        ways = boxes(develop, "#code-ways", "#save-file", "#in-vscode", "#wide")
        assert all(e["right"] <= hub["right"] and e["bottom"] <= hub["bottom"] and e["height"] < 40 for e in ways)
        assert project["right"] <= ways[0]["left"]
    assert develop.run("(e => e.scrollHeight <= e.clientHeight)(document.getElementById('place-develop'))")


def test_without_a_project_nothing_can_be_run_and_debugging_says_why_not(develop):
    names = "[...document.querySelectorAll('#runs button')].map(e => [e.innerText, e.disabled])"
    assert develop.run(names) == [[name, True] for name in ("Run", "Test", "Debug")]  # without a project
    assert "Python extension" in develop.run("document.querySelector('#runs .debug').title")  # why it is not possible


def test_develop_says_honestly_what_it_cannot_do(develop):
    texts = {name: develop.text(name) for name in ("change", "problems", "testing", "git", "snippets")}
    assert "Coming soon" in texts["snippets"] and "Coming soon" not in texts["change"], texts  # running, testing and Git work since Web V2, programs since V3
    assert "after your yes" in texts["change"] and "Not checked" in texts["problems"] and "Not run" in texts["testing"]
    assert "No project is open" in texts["git"]
    assert "No project is open" in develop.text("explorer") and "No file is open" in develop.text("editor")
    assert develop.run("['save-file', 'in-vscode', 'new-file'].every(e => document.getElementById(e).disabled)")


def test_develop_invents_nothing(develop):
    everything = develop.run("document.getElementById('place-develop').textContent + "
                             "document.getElementById('missions-develop').textContent")
    assert not re.search(r"[0-9]|\\|/|\.(py|js|exe|json)|passed|failed|commit [a-f]|main\b", everything), everything


def test_develop_asks_the_server_only_for_projects_and_the_editor(develop, site):
    """No terminal and no file address behind the scenes. Typing is only possible in the locked frame (tests/webui/test_develop.py)."""
    assert develop.run("document.querySelectorAll('#place-develop :is(input:not(#given), textarea, select, [contenteditable], form, a)').length") == 0  # "given" lets the user choose files for a program
    develop.run("document.querySelectorAll('#place-develop button').forEach(e => e.click())")
    develop.run("document.getElementById('projects').close()")
    time.sleep(0.3)
    asked = develop.run("performance.getEntriesByType('resource').map(e => new URL(e.name).pathname)")
    known = {"/api/sign-in", "/api/updates", "/api/missions", "/api/health", "/api/experience", "/app.js", "/style.css", "/logo.webp",
             "/api/code", "/api/quick", "/api/home", "/editor/"}
    assert set(asked) - {"/favicon.ico"} <= known  # Brave itself looks for a favicon, in every workspace
    assert sorted(site.eren.asked_code) == ["place develop", "results", "show"]  # the first two go out together
    script = (REPO_ROOT / "webui" / "static" / "app.js").read_text(encoding="utf-8")
    assert set(re.findall(r'ask\("([a-z-]+)"', script)) == {
        "sign-in", "updates", "message", "cancel", "apps", "system", "missions", "health", "experience", "speaks", "speaks-alerts",
        "code", "quick", "home"}  # cancel since M4, apps since Web M5-A, speaks since VO2 and VO3, code since Web V1
    assert set(re.findall(r'"(apps?-?[a-z]*)"(?=[,:]| :)', "".join(re.findall(r"ask_apps\(.*", script)))) == {
        "apps", "app-on", "app-off", "apps-reset"}  # Web M5-A
    assert set(re.findall(r'ask_alerts\("([a-z-]+)"', script)) == {
        "notes", "notes-read", "notes-clear", "notes-clear-critical", "quiet"}  # Web M5-D
    assert {route for route, _ in gate._ROUTES.items()} == {
        "/", "/app.js", "/style.css", "/logo.webp", "/api/sign-in", "/api/message", "/api/updates",
        "/api/cancel", "/api/apps", "/api/app-on", "/api/app-off", "/api/apps-reset",  # Web M5-A: only permissions, nothing that opens
        "/api/notes", "/api/notes-read", "/api/notes-clear", "/api/notes-clear-critical", "/api/quiet",  # Web M5-D
        "/api/system",  # Web M5-F1: only reads how busy the computer is
        "/api/missions",  # Web MC-1: only reads
        "/api/health",  # Web HC-1: only looks
        "/api/stars", "/api/knowledge", "/api/picture", "/api/open-item", "/api/make-folders", "/api/describe",  # Web K1 and K2: the galaxy; no path is taken or given
        "/api/experience",  # Web E1: the cards of what EREN has learned; it does no command
        "/api/give",  # Web V3: a copy of a file that the user has chosen, for a program of EREN
        "/api/quick", "/api/home",  # Web QM-1: the messages on the user's own buttons
        "/api/speaks", "/api/speak",  # Web VO2: the voice on or off, and the sound of EREN's own answers
        "/api/speaks-alerts",  # Web VO3: spoken alerts on or off
        "/api/code", "/editor/"}  # Web V1: the user's own projects by numbers, and the locked page of the editor
    assert site.eren.requests == []


def test_mission_center_fits_create_and_develop_and_shows_the_missions_elsewhere(develop):
    titles = ("[...document.querySelectorAll('#missions h3')].filter(e => e.getClientRects().length)"
              ".map(e => e.textContent)")
    missions = ["Current mission", "Current task", "Progress", "Next actions", "Activity feed"]
    assert develop.run("document.querySelectorAll('aside').length") == 1 and seen(develop, "#missions h2")
    assert develop.run(titles) == ["Active project", "Progress", "Recent commits", "Development tools", "Next steps"]
    creation = ["Active project", "Creation queue", "Progress", "Assets needed", "Next steps"]
    for name in PLACES:
        if name != "develop":
            way(develop, name)
            if name == "learn":
                develop.run("document.getElementById('tab-notes').click()")
            assert develop.run("document.querySelector('#missions h2').textContent") == (
                "Learning" if name == "learn" else "Mission Center")
            assert develop.run(titles) == {"home": missions, "create": creation, **ASIDES}[name], name


def test_ctrl_k_opens_the_dock_beside_develop_and_leaves_it_as_it_was(develop, site):
    size(develop, 1280, 620)
    develop.run("document.querySelector('#side-tabs [data-side=tools]').click()")
    develop.run("document.getElementById('choose-project').focus({preventScroll: true})")
    develop.run("document.getElementById('text').value = 'a begun text'")
    state = ("[document.activeElement.id, "
             "document.getElementById('bench').dataset.side, document.getElementById('text').value]")
    before = develop.run(state)
    assert before[:2] == ["choose-project", "tools"]
    keys = ("void document.activeElement.dispatchEvent(new KeyboardEvent('keydown', "
            "{key: 'k', ctrlKey: true, bubbles: true}))")
    develop.run(keys)
    assert develop.run(MODE) and develop.run("document.activeElement.id") == "text"
    assert develop.text("back") == "Close" and develop.run(state)[1:] == before[1:] and seen(develop, "#h-develop")
    develop.run(keys)
    assert not develop.run(MODE) and develop.run(state) == before


@pytest.mark.parametrize("leave", ["Escape", "back"])
def test_there_are_other_ways_back_to_develop(develop, leave):
    press(develop, "k", ctrlKey=True)
    assert develop.run(MODE)
    if leave == "Escape":
        press(develop, "Escape")
    else:
        develop.run(f"document.getElementById('{leave}').click()")
    assert not develop.run(MODE) and seen(develop, "#h-develop")


def test_navigation_missions_and_status_stay_visible_around_develop(develop, site):
    for _ in range(2):
        for part in ("#side .go[data-place=home]", "#side .go[data-place=system]", "#missions h2", "#core", "#model",
                     "#notice"):
            assert seen(develop, part) or (part == "#missions h2" and develop.run(MODE)), part  # there the dock stands
        press(develop, "k", ctrlKey=True)
    press(develop, "k", ctrlKey=True)
    develop.write("from Develop")
    assert until(lambda: site.eren.requests == ["from Develop"])
    site.messages.on_result(result(1, "the answer"))
    develop.shows("the answer")
    way(develop, "create")  # the same conversation, beside Create
    assert seen(develop, "#h-create") and develop.run(MODE) and develop.text("h-talk") == "EREN in Create" and "the answer" in develop.text("talk")
    way(develop, "home")
    assert not develop.run(MODE) and seen(develop, "#name")
    develop.talk()
    assert len(develop.lines()) == 2


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (360, 560)])
def test_develop_and_its_conversation_fit_every_size(develop, width, height):
    size(develop, width, height)
    if width <= 1240:
        develop.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    assert develop.run("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll("
                       "'#place-develop, #place-develop section')].every(e => e.scrollWidth <= e.clientWidth + 1 "
                       "&& (e.id === 'place-develop' || e.scrollHeight <= e.clientHeight + 1))")
    # nothing is cut off or lies over something else
    panels = boxes(develop, "#hub", *(name for name in ("#explorer", "#editor", "#recent", "#snippets", "#change", "#problems", "#testing", "#git")
                                      if develop.run(f"document.querySelector('{name}').getClientRects().length") > 0))
    assert len(panels) >= 3
    assert all(a["width"] > 100 and a["height"] > 20 for a in panels)
    assert all(a["right"] <= b["left"] + 1 or b["right"] <= a["left"] + 1 or a["bottom"] <= b["top"] + 1
               or b["bottom"] <= a["top"] + 1 for a in panels for b in panels if a is not b)
    press(develop, "k", ctrlKey=True)
    assert develop.run(MODE) and seen(develop, "#back") and seen(develop, "#text")
    if width > 720:
        assert seen(develop, "#h-develop")  # the workspace stays in sight


# -- the headers of Record, Projects and System --------------------------------------------------------

HUBS = {
    "record": ("Recording Hub", "Capture. Create. (Streaming planned for later)", {
        "Recording status": ["Not connected", "File size", "None", "Frame rate", "None"],
        "Session info": ["Project", "None", "Scene", "None", "Resolution", "None", "Frame rate", "None"],
        "Next step": ["Connect OBS Studio", "KYRON cannot start a recording yet.", "Start recording", "Coming soon"]}),
    "projects": ("Projects Hub", "Your work. Organized. Always ready.", {
        "Total projects": ["None yet", "All time"], "Active projects": ["None yet", "In progress"],
        "Completed projects": ["None yet", "Completed"], "Total size": ["Not measured", "Across all projects"],
        "This month": ["None yet", "Activity"]}),
    "system": ("System Hub", "Optimize. Secure. Maintain.", {
        "System health": ["Not checked", "Press Check health"], "Uptime": ["Not measured", "Since the last start"],
        "Updates": ["Not checked", "Windows updates"], "Security": ["Not checked", "Firewall, antivirus"]}),
}


@pytest.mark.parametrize("name", HUBS)
def test_the_header_tells_only_what_is_known(tab, name):
    size(tab, 1920, 1080)
    way(tab, name)
    title, slogan, facts = HUBS[name]
    assert tab.run(f"document.getElementById('h-{name}').textContent") == title
    assert tab.run(f"document.querySelector('#place-{name} .hub .words p').textContent") == slogan
    found = tab.run(f"[...document.querySelectorAll('#place-{name} .fact')].map(e => [e.querySelector('h3').textContent, "
                    "e.innerText.split('\\n').map(s => s.trim()).filter(Boolean).slice(1)])")
    assert [[one, [word.lower() for word in words]] for one, words in found] == [
        [one, [word.lower() for word in words]] for one, words in facts.items()]
    header = tab.run(f"document.querySelector('#place-{name} .hub').innerText").lower()
    for claim in ("live", "excellent", "protected", "up to date", "no threats", "running", "stop recording"):
        assert claim not in header, claim
    assert not re.search(r"[0-9%]", header)
    assert tab.run(f"[...document.querySelectorAll('#place-{name} .hub button')].filter(e => !e.disabled).map(e => e.id)") == (
        ["show-apps", "show-health"] if name == "system" else [])  # those that work: Web M5-A and HC-1


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
@pytest.mark.parametrize("name", HUBS)
def test_the_header_is_at_the_top_at_every_size(tab, name, width, height):
    size(tab, width, height)
    way(tab, name)
    if width <= 1240:
        tab.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    hub, words, below = boxes(tab, *(f"#place-{name} {part}" for part in (".hub", ".words", ".row")))
    assert hub["bottom"] <= below["top"] and seen(tab, f"#h-{name}")
    if width > 720:
        art, *facts = boxes(tab, f"#place-{name} .hub .art", *(
            f"#place-{name} .fact:nth-child({number + 1})" for number in range(len(HUBS[name][2]))))
        assert hub["height"] >= 120 and art["width"] >= 90 and art["right"] <= words["left"] + 1
        assert len({round(e["top"]) for e in facts}) == 1  # beside each other
        assert all(hub["left"] <= e["left"] and e["right"] <= hub["right"] and e["bottom"] <= hub["bottom"] for e in facts)
        assert tab.run(f"[...document.querySelectorAll('#place-{name} .fact')].every(e => "
                       "e.scrollWidth <= e.clientWidth + 1 && e.scrollHeight <= e.clientHeight + 1)")


BOARDS = {
    "projects": [["Recent projects"], ["Project plan", "Activity timeline", "Project overview"],  # the types went for the plan, see PROJECTS_PLAN.md
                 ["Quick filters", "Favourite projects", "Project shortcuts", "Storage usage"]],
    "system": [["Performance overview", "Storage overview"], ["System information", "Startup apps", "Network overview"],
               ["Drivers", "Quick tools", "Power management"]],
}


@pytest.mark.parametrize("name", BOARDS)
def test_the_workspace_has_the_sections_of_its_reference(tab, name):
    size(tab, 1920, 1080)
    way(tab, name)
    rows = tab.run(f"[...document.querySelectorAll('#place-{name} .row')].map(e => "
                   "[...e.querySelectorAll('h2')].map(c => c.textContent))")
    assert rows == BOARDS[name]
    places_ = tab.run(f"[...document.querySelectorAll('#place-{name} .row')].map(e => [...e.children].map(c => "
                      "c.getBoundingClientRect().toJSON()))")
    for row in places_:  # the sections of a row stand beside each other and end at the same height
        assert len({round(e["top"]) for e in row}) == len({round(e["bottom"]) for e in row}) == 1
        assert all(one["right"] <= next_["left"] for one, next_ in zip(row, row[1:]))
    assert all(one[0]["bottom"] <= next_[0]["top"] for one, next_ in zip(places_, places_[1:]))
    assert tab.run("document.getElementById('stage').getBoundingClientRect().bottom") - places_[-1][0]["bottom"] < 30


def test_record_is_laid_out_like_its_reference(tab):
    size(tab, 1920, 1080)
    way(tab, "record")
    assert tab.run("[...document.querySelectorAll('#place-record h2')].map(e => e.textContent)") == [
        "Preview", "Audio mixer", "Scene sources", "Recording metrics", "Quick actions", "Recording schedule",
        "Export presets"]
    assert tab.run("[...document.querySelectorAll('#place-record h2')].every(e => e.querySelector('.icon'))")
    preview, mixer, sources, metrics, quick, schedule, presets, stage = boxes(
        tab, *(f"#place-record .row > section:nth-child({number})" for number in range(1, 8)), "#stage")
    assert preview["width"] > 0.6 * (mixer["right"] - preview["left"]) and preview["height"] > 0.4 * stage["height"]
    for one in (mixer, sources, schedule, presets):  # the stack at the right
        assert one["left"] >= preview["right"] and abs(one["right"] - mixer["right"]) < 1
    assert mixer["bottom"] <= sources["top"] and abs(sources["bottom"] - preview["bottom"]) < 1
    assert schedule["bottom"] <= presets["top"] and abs(presets["bottom"] - metrics["bottom"]) < 1
    assert metrics["top"] >= preview["bottom"] and metrics["right"] <= quick["left"]
    assert abs(quick["right"] - preview["right"]) < 1 and stage["bottom"] - presets["bottom"] < 30


def test_the_recent_recordings_fill_what_is_free(tab):
    for width, height in ((1920, 1080), (1366, 768), (390, 844)):
        size(tab, width, height)
        way(tab, "record")
        if width <= 1240:
            tab.run("document.getElementById('show-missions').click()")
            tab.until("document.getElementById('missions').getBoundingClientRect().right <= innerWidth")
        one, aside = boxes(tab, "#recent-recordings", "#missions")
        assert "None yet" in tab.text("recent-recordings") and aside["bottom"] - one["bottom"] < 20
        assert tab.run("(e => e.scrollHeight <= e.clientHeight)(document.getElementById('missions'))")
    assert tab.text("core") == "Core: Ready" and "Not connected" in tab.run(
        "document.querySelector('#place-record .state').textContent")  # looking at the panel claims no recording


@pytest.mark.parametrize("name", ["record", "system"])  # Projects works since Web PR-1: tests/webui/test_projects.py
def test_the_workspace_pretends_nothing(tab, name):
    size(tab, 1920, 1080)
    way(tab, name)
    sections = tab.run(f"[...document.querySelectorAll('#place-{name} .row > section, #missions-{name} > section')]"
                       ".filter(e => e.getClientRects().length && !e.querySelector('[data-tool]')).map(e => e.innerText)")  # those only open windows of Windows
    honest = ("coming soon", "not connected", "not measured", "not available", "not checked", "none yet")
    assert all(any(word in text.lower() for word in honest) for text in sections), sections
    values = tab.run(f"[...document.querySelectorAll(':is(#place-{name}, #missions-{name}) :is(dd:not(.known), .rings small, "
                     ".mixer small, .fact > b)')].map(e => e.textContent)")
    assert len(values) > 15 and set(values) <= {"None", "None yet", "Not known", "Not connected", "Not measured", "Not available", "Not checked",
                                                "Coming soon", "Connect OBS Studio"}, values  # not one invented value
    said = tab.run(f"document.getElementById('place-{name}').textContent + "
                   f"document.getElementById('missions-{name}').textContent").lower()
    for claim in ("excellent", "up to date", "protected", "successful", "fully charged", "blender", "godot", "premiere",
                  "adobe", "photoshop", "unreal", "sync to", "github", "collaboration", "samurai", "tsushima"):
        assert claim not in said, claim
    assert tab.run(f"[...document.querySelectorAll('#place-{name} button, #missions-{name} button:not(.turn)')]"
                   ".filter(e => !e.disabled).map(e => e.id)") == (
                       ["show-apps", "show-health", "measure-places", "startup-page", "network-page", "tool-settings", "tool-control-panel", "tool-terminal", "tool-task-manager", "tool-device-manager", "tool-system-restore",
                        "clean-page", "starts-page", "updates-page", "power-page"] if name == "system" else [])  # Web M5-A, HC-1, SY-1 to SY-8
    assert tab.run(f"document.querySelectorAll(':is(#place-{name}, #missions-{name}) "
                   ":is(input, textarea, select, form, a, iframe)').length") == 0


def test_nothing_on_the_page_offers_to_listen(tab):
    said = tab.run("document.body.textContent").lower()
    for words in ("voice command", "voice marker", "hold to talk", "eren, mark this"):
        assert words not in said, words
    assert tab.run("navigator.mediaDevices.getUserMedia({audio: true}).then(() => 'open', error => error.name)") == "NotAllowedError"
    assert tab.run("fetch('/').then(reply => reply.headers.get('Permissions-Policy'))") == "microphone=(), camera=()"  # the page itself forbids it
    size(tab, 1920, 1080)
    way(tab, "system")
    assert (tab.text("system-core"), tab.text("system-model")) == ("Ready", "Not connected")  # these are real


# -- the workspace Learn -----------------------------------------------------------------------------

KNOWLEDGE = ["Notes", "Learning cards", "EREN experience", "Projects", "Flashcards", "Resources", "Videos", "Folders",
             "Images", "References"]
COLLECTIONS = ["Gameplay", "Self content"]
WITH_PANEL = [name for name in KNOWLEDGE if name not in ("EREN experience", "Notes", "Learning cards", "Flashcards", "Projects")] + COLLECTIONS  # those lead to a page of their own


@pytest.fixture
def learn(tab) -> Tab:
    size(tab, 1920, 1080)
    way(tab, "learn")
    return tab


def test_learn_has_four_tabs_and_begins_with_the_galaxy(learn):
    tabs = "[...document.querySelectorAll('#place-learn [role=tab]')].map(e => e.textContent.trim())"
    assert learn.run(tabs) == ["Knowledge Galaxy", "Notes", "Flashcards", "Experience"] and learn.text("h-learn") == "Learn"
    assert seen(learn, "#galaxy canvas") or seen(learn, "#galaxy")
    assert not learn.run("document.getElementById('missions').getClientRects().length")


@pytest.mark.parametrize("width, height", SIZES)
def test_the_galaxy_fills_the_window(learn, width, height):
    size(learn, width, height)
    # the browser tells the page of the new size only after its next picture; then the sky is drawn again
    learn.until("(e => e.width === e.clientWidth && e.height === e.clientHeight)(document.getElementById('sky'))")
    galaxy, main = boxes(learn, "#galaxy", "main")
    assert main["right"] >= width - 1 and galaxy["width"] >= main["width"] - 1  # no column at the side
    assert galaxy["height"] >= main["height"] - (70 if width > 720 else 120) and galaxy["bottom"] <= main["bottom"] + 1
    assert learn.run("document.querySelectorAll('#galaxy section').length") == 0  # and no cards in it
    assert seen(learn, "#core") and seen(learn, ".go[data-place=home]")
    assert not learn.run("document.getElementById('show-missions').getClientRects().length")
    stars = learn.run("[...document.querySelectorAll('.star, #galaxy-tools, #galaxy-about, #heart')]"
                      ".map(e => [e.textContent.trim().slice(0, 20), e.getBoundingClientRect().toJSON()])")
    assert len(stars) == len(KNOWLEDGE) + len(COLLECTIONS) + 3
    for number, (name, one) in enumerate(stars):  # each one is whole and free of the others
        assert one["left"] >= galaxy["left"] - 1 and one["right"] <= galaxy["right"] + 1, name
        assert one["top"] >= galaxy["top"] - 1 and one["bottom"] <= galaxy["bottom"] + 1, name
        for other, two in stars[number + 1:]:
            assert (one["right"] <= two["left"] + 1 or two["right"] <= one["left"] + 1 or one["bottom"] <= two["top"] + 1
                    or two["bottom"] <= one["top"] + 1), (name, other)


def test_the_galaxy_shows_the_kinds_of_knowledge_and_the_collections_as_empty(learn):
    names = "[...document.querySelectorAll('.star%s')].map(e => e.textContent.trim())"
    assert learn.run(names % ":not(.own)") == KNOWLEDGE and learn.run(names % ".own") == COLLECTIONS
    assert "Your notes will appear here" in learn.text("galaxy-about") and "Coming soon" in learn.text("galaxy-about")
    for number in range(len(KNOWLEDGE) + len(COLLECTIONS)):
        learn.run(f"document.querySelectorAll('.star')[{number}].click()")
        learn.run("document.getElementById('tab-galaxy').click()")  # one star leads to its cards (Web E1)
        name = learn.run(f"document.querySelectorAll('.star')[{number}].textContent.trim()")
        learn.until("document.getElementById('galaxy-about').textContent.includes('Empty')")
        assert learn.text("galaxy-about").startswith(name)
        assert learn.run("[...document.querySelectorAll('.star[aria-pressed=true]')].map(e => e.textContent.trim())") == [name]
    assert not re.search("[0-9]", learn.text("galaxy"))


def test_the_galaxy_can_be_made_larger_and_smaller(learn):
    where = ("JSON.stringify([...document.querySelectorAll('.star, #heart')].map(e => e.getBoundingClientRect()))")
    first, sky = learn.run(where), picture(learn, "sky")
    learn.run("document.getElementById('nearer').click()")
    assert learn.run(where) != first and picture(learn, "sky") != sky  # stars and their links go together
    outer = "(e => [e.x, e.y])(document.querySelector('.star[data-x=\"0.92\"]').getBoundingClientRect())"
    larger = learn.run(outer)
    learn.run("document.getElementById('whole').click()")
    assert learn.run(where) == first and larger[0] > learn.run(outer)[0] + 40  # the outer ones had gone outwards
    for _ in range(20):
        learn.run("document.getElementById('farther').click()")
    assert learn.run("document.querySelector('#heart').getBoundingClientRect().width") > 30


# the floating panel with the contents of a star

STAR = "[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === %s)"
FOLDERS = "[...document.querySelectorAll('#folder-items button')].map(e => e.querySelector('span').textContent)"
OPEN_PANEL = "document.getElementById('folder').getClientRects().length > 0"


def choose(tab: Tab, name: str) -> None:
    tab.run(STAR % json.dumps(name) + ".click()")


def mouse(tab: Tab, *points: tuple[float, float]) -> None:
    """Press at the first point, move over the others and let go at the last."""
    for kind, (x, y) in [("mouseMoved", points[0]), ("mousePressed", points[0]),
                         *(("mouseMoved", point) for point in points[1:]), ("mouseReleased", points[-1])]:
        tab.ask("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left",
                buttons=0 if kind == "mouseReleased" or (kind, (x, y)) == ("mouseMoved", points[0]) else 1, clickCount=1)


def middle(tab: Tab, selector: str) -> tuple[float, float]:
    box, = boxes(tab, selector)
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def panel_is_free(tab: Tab) -> bool:
    """The panel lies in the galaxy and not over KYRON in its middle."""
    panel, galaxy, heart = boxes(tab, "#folder", "#galaxy", "#heart")
    inside = (panel["left"] >= galaxy["left"] - 1 and panel["right"] <= galaxy["right"] + 1
              and panel["top"] >= galaxy["top"] - 1 and panel["bottom"] <= galaxy["bottom"] + 1)
    return inside and (panel["right"] <= heart["left"] + 1 or panel["left"] >= heart["right"] - 1
                       or panel["bottom"] <= heart["top"] + 1 or panel["top"] >= heart["bottom"] - 1)


def test_a_star_opens_its_panel_over_the_galaxy_and_closing_gives_the_galaxy_back(learn):
    address, where = learn.run("location.href"), "JSON.stringify([...document.querySelectorAll('.star, #heart')]" \
                     ".map(e => e.getBoundingClientRect()))"
    before = learn.run(where)
    assert not learn.run(OPEN_PANEL)
    x, y = learn.run("(r => [r.x + r.width / 2, r.y + r.height / 2])(" + STAR % '"References"' + ".getBoundingClientRect())")
    mouse(learn, (x, y))  # one real click
    assert learn.run(OPEN_PANEL) and learn.text("folder-name") == "References" and panel_is_free(learn)
    assert learn.run("location.href") == address and learn.run(where) == before and seen(learn, "#heart")
    look = learn.run("(s => [s.backgroundColor, s.backdropFilter])(getComputedStyle(document.getElementById('folder')))")
    assert re.fullmatch(r"rgba\(.*, 0\.\d+\)", look[0]) and "blur" in look[1]  # the galaxy shines through
    learn.run("document.getElementById('folder-close').click()")
    assert not learn.run(OPEN_PANEL) and learn.run(where) == before
    assert learn.run("document.activeElement.textContent.trim()") == "References"  # the keyboard is back at the star


def test_on_a_large_screen_the_panel_opens_beside_its_star(learn):
    for name in WITH_PANEL:
        choose(learn, name)
        star = learn.run(STAR % json.dumps(name) + ".getBoundingClientRect().toJSON()")
        box, = boxes(learn, "#folder")
        assert (box["left"] >= star["right"] or box["right"] <= star["left"] or box["top"] >= star["bottom"]
                or box["bottom"] <= star["top"]), name
        assert box["width"] >= 330 and box["height"] >= 300, name


def test_folders_are_browsed_inside_the_panel_and_back(learn):
    choose(learn, "References")
    assert learn.run(FOLDERS) == COLLECTIONS and learn.run("document.getElementById('folder-back').disabled")
    learn.run("document.querySelector('#folder-items button').click()")
    assert learn.text("folder-name") == "Gameplay" and "References" in learn.text("folder-path")
    assert learn.run(FOLDERS) == ["Videos", "Pictures", "Documents", "Other files"]
    learn.run("document.querySelectorAll('#folder-items button')[1].click()")
    assert learn.text("folder-name") == "Pictures" and learn.run(FOLDERS) == []
    assert "Nothing is here yet" in learn.text("folder")
    learn.run("document.getElementById('folder-back').click()")
    assert learn.text("folder-name") == "Gameplay"
    learn.run("document.getElementById('folder-back').click()")
    assert learn.text("folder-name") == "References" and learn.run(FOLDERS) == COLLECTIONS
    choose(learn, "Self content")  # a collection opens inside References, so Back leads there
    assert learn.text("folder-name") == "Self content"
    learn.run("document.getElementById('folder-back').click()")
    assert learn.text("folder-name") == "References"


def test_the_panel_invents_no_content(learn):
    for name in WITH_PANEL:
        choose(learn, name)
        real = name in COLLECTIONS + ["References", "Videos", "Images", "Resources", "Folders"]  # Web K1
        learn.until("document.getElementById('folder-hint').textContent !== 'Looking...'")
        said = learn.text("folder")
        assert not re.search(r"[0-9]|items|\.(mp4|png|jpg|pdf|txt)", said) and ("Coming soon" in said) != real, (name, said)
        assert learn.run("[...document.querySelectorAll('#folder-items small')].every(e => e.textContent === 'Empty')")
        assert learn.text("galaxy-about").startswith(name)  # the box below still tells about the star
    assert learn.run("document.querySelectorAll('#folder :is(img, a, iframe)').length") == 0


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730)])
def test_the_panel_of_every_star_leaves_kyron_free_at_every_size(learn, width, height):
    size(learn, width, height)
    learn.until("(e => e.width === e.clientWidth && e.height === e.clientHeight)(document.getElementById('sky'))")
    for name in WITH_PANEL:
        choose(learn, name)
        assert panel_is_free(learn), name
        assert seen(learn, "#folder-close") and seen(learn, "#folder-name") and seen(learn, "#heart"), name
        assert learn.run("(e => e.scrollWidth <= e.clientWidth)(document.getElementById('folder'))"), name
        learn.run("document.getElementById('folder-close').click()")


def test_the_panel_can_be_moved_but_never_over_kyron(learn):
    choose(learn, "References")
    first, = boxes(learn, "#folder")
    x, y = middle(learn, "#folder-name")
    mouse(learn, (x, y), (x - 30, y - 20), (x - 90, y - 60))
    second, = boxes(learn, "#folder")
    assert abs(second["x"] - max(first["x"] - 90, 208)) < 12 and abs(second["y"] - (first["y"] - 60)) < 12
    x, y = middle(learn, "#folder-name")
    mouse(learn, (x, y), (x + 200, y), middle(learn, "#heart"))
    assert panel_is_free(learn)
    mouse(learn, middle(learn, "#folder-name"), (1900, 1000), (4000, 4000))
    assert panel_is_free(learn)
    learn.run("document.getElementById('folder-move').focus()")
    before, = boxes(learn, "#folder")
    learn.run("void document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp', bubbles: true}))")
    after, = boxes(learn, "#folder")
    assert after["y"] < before["y"] and after["width"] == before["width"] and panel_is_free(learn)


def test_the_panel_can_be_made_larger_and_smaller(learn):
    choose(learn, "Resources")
    first, = boxes(learn, "#folder")
    x, y = middle(learn, "#folder-grip")
    mouse(learn, (x, y), (x - 40, y - 30), (x - 80, y - 60))
    second, = boxes(learn, "#folder")
    assert abs(second["width"] - first["width"] + 80) < 6 and abs(second["height"] - first["height"] + 60) < 6
    x, y = middle(learn, "#folder-grip")
    mouse(learn, (x, y), (x - 900, y - 900))
    small, = boxes(learn, "#folder")
    assert small["width"] >= 240 and small["height"] >= 130 and seen(learn, "#folder-close")
    learn.run("document.getElementById('folder-grip').focus()")
    learn.run("void document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true}))")
    assert boxes(learn, "#folder")[0]["width"] > small["width"] and panel_is_free(learn)
    learn.run("document.getElementById('folder-size').click()")
    large, = boxes(learn, "#folder")
    assert large["width"] > small["width"] and large["height"] > small["height"] and panel_is_free(learn)


def test_the_panel_works_with_the_keyboard_alone(learn):
    learn.run(STAR % '"References"' + ".focus()")
    learn.key("Enter")
    assert learn.run(OPEN_PANEL) and learn.run("document.getElementById('folder').contains(document.activeElement)")
    for _ in range(12):  # the Tab key reaches the first folder
        if learn.run("!!document.activeElement.closest('#folder-items')"):
            break
        learn.key("Tab")
    learn.key("Enter")
    assert learn.text("folder-name") == "Gameplay"
    assert learn.run("document.getElementById('folder').contains(document.activeElement)")  # it is not lost
    press(learn, "Escape")
    assert not learn.run(OPEN_PANEL) and learn.run("document.activeElement.textContent.trim()") == "References"


def test_the_galaxy_still_works_under_the_panel(learn):
    choose(learn, "References")
    for button in ("nearer", "nearer", "nearer", "farther", "whole"):
        learn.run(f"document.getElementById('{button}').click()")
        assert learn.run(OPEN_PANEL) and panel_is_free(learn), button
    learn.run("document.getElementById('folder-list').click()")
    assert learn.run("document.getElementById('folder-list').getAttribute('aria-pressed')") == "true"
    lit = "['folder-grid', 'folder-list'].map(e => getComputedStyle(document.getElementById(e)).backgroundColor)"
    assert len(set(learn.run(lit))) == 2  # the chosen view is highlighted
    tops = learn.run("[...document.querySelectorAll('#folder-items button')].map(e => e.getBoundingClientRect().top)")
    assert len(set(tops)) == len(COLLECTIONS)  # one below the other
    press(learn, "k", ctrlKey=True)
    assert learn.run(MODE) and seen(learn, "#folder")  # the galaxy stays in sight beside the dock
    press(learn, "k", ctrlKey=True)
    assert seen(learn, "#folder-name")
    way(learn, "home")
    way(learn, "learn")
    assert seen(learn, "#folder-name")  # as it was left


def test_the_notes_begin_empty_and_claim_none(learn):  # they work since Web NO-1: tests/webui/test_own_notes.py
    learn.run("document.getElementById('tab-notes').click()")
    titles = "[...document.querySelectorAll('#%s h2')].map(e => e.textContent)"
    assert learn.run(titles % "notes") == ["Notes", "Note", "Related notes", "Collections", "Removed notes"]
    text = learn.text("notes")
    for word in ("None yet", "New note", "No note is open", "Nothing was removed"):
        assert word in text, word
    assert "Coming soon" not in text and not seen(learn, "#jot-save") and not seen(learn, "#jot-text")
    assert seen(learn, "#missions h2") and learn.text("missions").startswith("LEARNING")


def test_a_card_shows_front_and_back_and_is_only_an_example(learn):
    learn.run("document.getElementById('tab-flashcards').click()")
    for width, height in reversed(SIZES):
        size(learn, width, height)
        if width <= 1240:  # there the column at the side has to slide away first
            learn.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
        assert seen(learn, "#flip"), width  # it can be turned in every window
    assert "EXAMPLE" in learn.text("example") and "not a real experience" in learn.text("example")
    assert "Why did the video export fail?" in learn.text("example") and "Lesson" not in learn.text("example")
    learn.run("document.getElementById('flip').click()")
    back = learn.text("example")
    assert all(word in back for word in ("Problem", "Cause", "Solution", "Verification", "Lesson"))
    assert "Why did" not in back and learn.text("flip") == "Show the front"
    learn.run("document.getElementById('flip').click()")
    assert "Why did the video export fail?" in learn.text("example")
    fields = learn.run("[...document.querySelectorAll('#fields li')].map(e => e.textContent)")
    assert fields == ["Problem", "Cause", "Solution", "Application", "Verification", "How often it helped", "History with dates"]
    library = learn.text("library")
    assert "Verified experience" in library and "Unverified notes" in library and library.count("None yet") == 2
    assert "Only a solution that was checked" in library


# -- attacks ---------------------------------------------------------------------------------------

HOSTILE = ["<script>window.hit=1</script>", "<img src=x onerror='window.hit=1'>", "<svg onload=window.hit=1>",
           "javascript:window.hit=1", "</li><iframe srcdoc='<script>parent.hit=1</script>'></iframe>", "{{hit=1}} ${hit=1}"]


def test_text_is_only_ever_text(tab, site):
    for number, text in enumerate(HOSTILE, 1):
        tab.write(text)
        assert until(lambda: len(site.eren.requests) == number)
        tab.until("document.getElementById('text').value === ''")
        site.messages.on_result(result(number, text))
    tab.until(f"document.querySelectorAll('#talk li').length === {2 * len(HOSTILE)}")
    assert [text.split("\n", 1)[1] for _, text in tab.lines()] == [text for text in HOSTILE for _ in range(2)]
    assert tab.run("window.hit") is None and tab.run("document.querySelectorAll('#talk script, #talk img, #talk svg, "
                                                     "#talk iframe, #talk a').length") == 0


def test_the_browser_itself_enforces_the_rules(tab):
    seen = tab.run("""(async () => {
        const broken = [], out = {};
        document.addEventListener('securitypolicyviolation', e => broken.push(e.effectiveDirective));
        const attempt = async (name, action) => { try { await action(); out[name] = 'allowed'; } catch (e) { out[name] = e.name; } };
        await attempt('html', () => { document.body.innerHTML = '<b>x</b>'; });
        await attempt('script text', () => { document.createElement('script').textContent = 'window.hit = 1'; });
        await attempt('script address', () => { document.createElement('script').src = '/app.js'; });
        await attempt('eval', () => (0, setTimeout)('window.hit = 1', 0));
        await attempt('other server', () => fetch('http://127.0.0.1:9/'));
        document.body.append(Object.assign(new Image(), {src: 'http://127.0.0.1:9/x.png'}));
        const frame = document.createElement('iframe'); frame.src = 'http://127.0.0.1:9/'; document.body.append(frame);
        document.getElementById('talk').setAttribute('style', 'color: red');
        const form = document.createElement('form'); form.action = 'http://127.0.0.1:9/'; form.method = 'post';
        document.body.append(form); form.submit();
        await new Promise(done => setTimeout(done, 500));
        return [out, [...new Set(broken)].sort(), window.hit === undefined, location.pathname];
    })()""")
    out, broken, quiet, where = seen
    assert set(out.values()) == {"TypeError"} and quiet and where == "/", seen
    assert {"connect-src", "img-src", "frame-src", "form-action", "style-src-attr",
            "require-trusted-types-for"} <= set(broken), broken


EVIL = b"""<!doctype html><title>evil</title><p id=out>working</p><script>
const out = {}, home = 'http://127.0.0.1:PORT';
const attempt = async (name, action) => { try { out[name] = await action(); } catch (e) { out[name] = e.name; } };
const load = (kind,
    put) => new Promise(done => { const e = document.createElement(kind); e.onload = () => done('loaded');
    e.onerror = () => done('refused'); put(e); document.body.append(e); });
(async () => {
  await attempt('read page', async () => (await fetch(home + '/')).status);
  await attempt('read api', async () => (await fetch(home + '/api/updates', {method: 'POST', body: '{"after":0}',
      headers: {'Content-Type': 'application/json', 'X-KYRON-Key': 'KEYHERE'}})).status);
  await attempt('blind send', async () => (await fetch(home + '/api/message', {method: 'POST', mode: 'no-cors',
      body: '{"text":"evil"}'})).type);
  await attempt('script', () => load('script', e => { e.src = home + '/app.js'; }));
  await attempt('logo', () => load('img', e => { e.src = home + '/logo.webp'; }));
  await attempt('window', async () => { const w = open(home + '/'); await new Promise(d => setTimeout(d, 700));
      try { return w.document.title; } catch (e) { return e.name; } });
  const frame = document.createElement('iframe'); frame.src = home + '/'; document.body.append(frame);
  await new Promise(d => setTimeout(d, 700));
  await attempt('frame', async () => frame.contentWindow.length + ' ' + frame.contentDocument);
  const form = document.createElement('form'); form.method = 'post'; form.action = home + '/api/message'; form.target = 'x';
  form.enctype = 'text/plain'; const i = document.createElement('input'); i.name = '{"text":"evil","a":"'; i.value = '"}';
  form.append(i); document.body.append(form); form.submit(); await new Promise(d => setTimeout(d, 500));
  document.getElementById('out').textContent = JSON.stringify(out);
})();
</script>"""


def test_another_website_can_neither_read_nor_send(brave, site):
    """The worst case: a page on this very computer that even knows the key."""
    key = site.sign_in.exchange(site.sign_in.new_code())
    page = EVIL.replace(b"PORT", str(site.port).encode()).replace(b"KEYHERE", key.encode())

    class Evil(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *arguments: object) -> None:
            return

    evil = http.server.HTTPServer(("127.0.0.1", 0), Evil)
    thread = threading.Thread(target=evil.serve_forever, daemon=True)
    thread.start()
    try:
        tab = brave.tab(f"http://127.0.0.1:{evil.server_port}/")
        tab.until("document.getElementById('out') && document.getElementById('out').textContent.startsWith('{')", 20)
        seen = json.loads(tab.text("out"))
    finally:
        evil.shutdown()
        evil.server_close()
        thread.join()
    assert seen["read page"] == seen["read api"] == "TypeError" and seen["script"] == seen["logo"] == "refused", seen
    assert seen["blind send"] in ("opaque", "TypeError") and seen["window"] != "KYRON", seen
    assert seen["frame"] == "0 null", seen
    assert site.eren.requests == []


def test_key_and_code_are_nowhere_to_be_seen(brave, site, caplog):
    link = site.link()
    code = link.split("#")[1]
    tab = brave.tab(link)
    tab.until("document.getElementById('core').innerText.includes('Ready')")
    key = str(tab.run("sessionStorage.getItem(sessionStorage.key(0))"))
    assert site.sign_in.knows(key) and tab.run("sessionStorage.length") == 1
    assert tab.run("localStorage.length") == 0 and tab.run("document.cookie") == ""
    page = str(tab.run("document.documentElement.outerHTML")) + str(tab.run("location.href"))
    # Brave itself remembers which address was typed; the code in it has been used and is worthless
    history = json.dumps([entry["url"] for entry in tab.ask("Page.getNavigationHistory")["entries"]])
    used = str(tab.run("JSON.stringify(performance.getEntriesByType('resource').map(e => e.name))"))
    assert not any(value in page + history + used + caplog.text for value in (key, code))


def test_nothing_comes_from_elsewhere(tab, site):
    names = json.loads(str(tab.run("JSON.stringify(performance.getEntriesByType('resource').map(e => e.name))")))
    assert names and all(name.startswith(site.address + "/") for name in names)
    for name in ("index.html", "app.js", "style.css"):
        text = (REPO_ROOT / "webui" / "static" / name).read_text(encoding="utf-8")
        assert "http" not in text and "//" not in text.replace("// ", "") and OLD_WORDS not in text, name


def test_brave_keeps_its_shields(tab):
    """No switch of these tests lowers them, and the page needs no exception."""
    assert tab.run("navigator.brave.isBrave()") is True
    assert not any("shield" in switch.lower() or "disable-web-security" in switch for switch in SWITCHES)


def test_the_script_replaces_nothing_of_the_browser(tab):
    assert tab.run("['open', 'close', 'stop', 'fetch', 'status', 'name', 'ask', 'send', 'key', 'session', 'show']"
                   ".filter(n => typeof window[n] === 'function' && !String(window[n]).includes('[native code]'))") == []


def test_the_page_fits_a_small_window(tab, site):
    site.messages.on_result(result(1, "x" * 600))
    tab.ask("Emulation.setDeviceMetricsOverride", width=360, height=560, deviceScaleFactor=1, mobile=False)
    tab.talk()
    tab.shows("xxx")
    assert tab.run("document.documentElement.scrollWidth <= 360 && document.getElementById('send')"
                   ".getBoundingClientRect().bottom <= 560") is True


@pytest.mark.parametrize("value, shown", [("not_connected", "Not connected"), ("preparing", "Preparing"),
                                          ("available", "Available"), ("ready", "Ready"), ("unavailable",
                                              "Unavailable"),
                                          ("invented", "Unavailable")])
def test_the_later_values_of_the_model_are_known(tab, site, monkeypatch, value, shown):
    """In M2 the server only ever says "not_connected"; the page need not change when a model comes."""
    real = server.LocalServer._result

    def other(self, client, route, body):
        done = real(self, client, route, body)
        if route is not gate.Route.UPDATES:
            return done
        content = json.loads(done.body)
        content["model"] = {"state": value, "problem": "what is wrong" if value == "unavailable" else ""}
        return server._json(content)

    monkeypatch.setattr(server.LocalServer, "_result", other)
    site.messages.on_result(result(1, "news"))
    tab.talk()
    tab.shows("news")
    site.messages.on_result(result(2, "more"))
    tab.shows("more")
    assert tab.text("model") == f"AI model: {shown}" + (" (what is wrong)" if value == "unavailable" else "")
