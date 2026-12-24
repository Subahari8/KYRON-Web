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

from eren.core.contracts import FacadeState, FacadeStatus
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
        self.run("document.getElementById('text').focus()")
        self.ask("Input.insertText", text=text)
        if press:
            self.key(press, **more)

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
    opened.until("document.getElementById('core').innerText.includes('Ready')")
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
    tab.shows("old answer 3")
    tab.write("kept text", "")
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
        text = tab.text(f"place-{name}")
        assert name == "home" or "Coming soon" in text
        everything = str(tab.run("document.body.innerText")).replace("127.0.0.1:4710", "").replace("3D", "")
        assert not re.search(r"[0-9]", everything), (name, everything)  # no share, size, date or count
    way(tab, "learn")
    for name in ("notes", "flashcards", "galaxy"):
        tab.run(f"document.getElementById('tab-{name}').click()")
        assert "Coming soon" in tab.text(name)
        assert tab.run("[...document.querySelectorAll('[role=tabpanel]')].filter(e => !e.hidden)"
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
    way(tab, "projects")
    assert tab.run("document.getElementById('text').value") == "a begun text 3"
    lines = "document.getElementById('lines').getClientRects().length > 0"
    assert not tab.run(lines)
    press(tab, "k", ctrlKey=True)
    assert tab.run(lines) and tab.run("document.activeElement.id") == "text"
    assert "Nothing has been said yet" in tab.text("lines")
    press(tab, "Escape")
    assert not tab.run(lines)
    tab.run("document.getElementById('send').click()")
    assert until(lambda: site.eren.requests == ["a begun text 3"])
    tab.until(lines)  # after sending, it opens for the answer
    assert "a begun text 3" in tab.text("talk")
    way(tab, "create")
    site.messages.on_result(result(1, "the answer"))
    tab.until("document.getElementById('unfold').innerText === 'New answer'")
    tab.run("document.getElementById('unfold').click()")
    assert "the answer" in tab.text("talk") and tab.text("unfold") == "Conversation"


NEW = "document.getElementById('unfold').innerText === 'New answer'"
OPEN = "document.body.classList.contains('open')"


def test_only_an_answer_after_a_reload_is_announced_as_new(tab, site):
    """The conversation so far comes back with the reload; it is no news."""
    site.messages.on_result(result(1, "an old answer"))
    tab.shows("an old answer")
    way(tab, "learn")
    tab.ask("Page.reload")
    tab.until("document.readyState === 'complete' && document.querySelectorAll('#talk li').length === 1 && "
              "document.getElementById('core').innerText === 'Core: Ready'")
    assert places(tab)[0] == ["learn"] and tab.text("unfold") == "Conversation"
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
    assert tab.text("unfold") == "Conversation"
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
    assert places(tab)[0] == [then] and not tab.run(OPEN)
    if then != "home":
        site.messages.on_result(result(1, "the answer"))
        tab.until(NEW)  # so the answer is not missed


@pytest.mark.parametrize("name, says, not_any_more", [
    ("system", "", "The settings of KYRON"),
    ("projects", "The missions and files of one project.", "in one place"),
    ("record", "Record your screen and find the moments you marked.", "good moments"),
    ("learn", "Collect your notes and see how they connect.", "belongs together")])
def test_the_corrected_wording(tab, name, says, not_any_more):
    way(tab, name)
    assert says in tab.text(f"place-{name}") and not_any_more not in tab.text(f"place-{name}")


def test_settings_is_still_listed_as_coming_soon(tab):
    way(tab, "system")
    row = tab.run("[...document.querySelectorAll('#place-system .plan li')].map(e => [...e.children].map(c => c.innerText))"
                  ".find(cells => cells[0] === 'Settings')")
    assert row == ["Settings", "", "Coming soon"]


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
    way(tab, "system")
    tab.until("document.querySelector('.logo').naturalWidth > 0")
    assert tab.run("document.querySelector('.logo').src") == site.address + "/logo.webp"


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (360, 560)])
def test_everything_can_be_reached_at_every_size(tab, site, width, height):
    site.messages.on_result(result(1, "x" * 600))
    tab.shows("xxx")
    tab.ask("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
    inside = ("(() => [...document.querySelectorAll('.go, #text, #send, #notice, #core, #to-galaxy, #show-missions')]"
              ".filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < 0 || r.top < 0 "
              "|| r.right > innerWidth + 1 || r.bottom > innerHeight + 1); }).map(e => e.id || e.innerText))()")
    for name in PLACES:
        way(tab, name)
        assert tab.run(inside) == [] and tab.run("document.documentElement.scrollWidth <= innerWidth"), name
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


# -- the workspace Create ----------------------------------------------------------------------------

SECTIONS = ["Quick create", "Recent creations", "AI inspiration", "Quick actions", "Continue current project",
            "Favourite templates"]
MODE = "getComputedStyle(document.getElementById('talk-head')).display !== 'none'"  # the conversation fills the middle


def size(tab: Tab, width: int, height: int) -> None:
    tab.ask("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)


def seen(tab: Tab, selector: str) -> bool:
    """Whether a user really sees the element: it has a place, is visible and is not covered in its middle."""
    return tab.run(f"""(() => {{ const e = document.querySelector({json.dumps(selector)});
        const r = e.getBoundingClientRect();
        const top = document.elementFromPoint(r.x + r.width / 2, r.y + Math.min(r.height, innerHeight - r.y) / 2);
        return r.width > 0 && getComputedStyle(e).visibility === 'visible' && e.contains(top); }})()""")


@pytest.fixture
def create(tab) -> Tab:
    size(tab, 1920, 1080)
    way(tab, "create")
    return tab


def test_create_shows_its_sections_without_a_banner(create):
    titles = create.run("[...document.querySelectorAll('#place-create h2')].map(e => e.innerText)")
    assert titles == SECTIONS and create.run("document.querySelectorAll('#place-create h1').length") == 1
    assert "hub" not in create.text("place-create").lower()
    first = create.run("document.querySelector('#place-create h2').getBoundingClientRect().top")
    assert first < 160  # the sections begin right at the top


def test_create_offers_openshot_and_obs_and_says_that_they_are_not_connected(create):
    apps = create.run("[...document.querySelectorAll('#place-create .app')].map(e => e.innerText.split('\\n')"
                      ".map(s => s.trim()).filter(Boolean))")
    assert [app[0] for app in apps] == ["OpenShot", "OBS Studio"]
    assert all("Not connected" in app and "Coming soon" in app for app in apps)
    assert create.run("document.querySelectorAll('.app :is(a, button), button.app').length") == 0  # nothing to press


@pytest.mark.parametrize("name", ["Blender", "Adobe", "Premiere", "Godot", "After Effects", "Photoshop"])
def test_create_no_longer_offers_other_applications(create, name):
    assert name.lower() not in create.text("place-create").lower()


def test_create_invents_nothing(create):
    text = create.text("place-create")
    assert not re.search(r"[0-9]", text) and "\\" not in text and ".exe" not in text
    for title in ("Recent creations", "AI inspiration", "Continue current project", "Favourite templates"):
        assert "Coming soon" in create.run("[...document.querySelectorAll('#place-create section')].find("
                                           f"e => e.querySelector('h2').innerText === {json.dumps(title)}).innerText")


def test_ctrl_k_replaces_create_by_the_conversation_and_brings_it_back(create, site):
    site.messages.on_result(result(1, "an earlier answer"))
    create.until("document.querySelectorAll('#talk li').length === 1")
    assert seen(create, "#place-create h1") and not create.run(MODE)
    press(create, "k", ctrlKey=True)
    assert create.run(MODE) and seen(create, "#talk li") and not seen(create, "#place-create h1")
    hidden = "[...document.querySelectorAll('#place-create, #place-create *')]"
    assert create.run(hidden + ".every(e => getComputedStyle(e).visibility === 'hidden')")  # it does not shine through
    assert create.run("document.activeElement.id") == "text" and places(create)[1:] == [["create"], "#/create"]
    create.write("from Create")
    assert until(lambda: site.eren.requests == ["from Create"])
    create.shows("from Create")
    press(create, "k", ctrlKey=True)
    assert seen(create, "#place-create h1") and not create.run(MODE) and not seen(create, "#talk li")


def test_create_comes_back_as_it_was_left(create):
    size(create, 1280, 620)
    create.run("document.querySelector('#place-create').scrollTop = 90")
    create.run("document.querySelector('#place-create [data-go=projects]').focus({preventScroll: true})")
    create.run("document.getElementById('text').value = 'a begun text'")
    state = ("[document.getElementById('place-create').scrollTop, document.activeElement.dataset.go, "
             "document.getElementById('text').value, document.getElementById('stage').clientHeight, "
             "JSON.stringify(document.getElementById('form').getBoundingClientRect())]")
    before = create.run(state)
    assert before[0] == 90
    keys = ("void document.activeElement.dispatchEvent(new KeyboardEvent('keydown', "
            "{key: 'k', ctrlKey: true, bubbles: true}))")
    create.run(keys)
    assert create.run(MODE) and create.run("document.activeElement.id") == "text"
    during = create.run(state)
    assert during[2:] == before[2:]  # the message field has not moved and keeps its text
    create.run(keys)
    assert not create.run(MODE) and create.run(state) == before


@pytest.mark.parametrize("leave", ["Escape", "back", "unfold"])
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
                     "#notice", "#text"):
            assert seen(create, part), part
        press(create, "k", ctrlKey=True)
    press(create, "k", ctrlKey=True)
    assert create.run(MODE)
    way(create, "learn")  # the navigation also works from the conversation
    assert places(create)[0] == ["learn"] and not create.run(MODE) and seen(create, "#h-learn")
    way(create, "create")
    assert seen(create, "#place-create h1") and not create.run(MODE)


def test_the_quick_actions_only_lead_to_what_is_there(create):
    for name in ("record", "projects"):
        way(create, "create")
        create.run(f"document.querySelector('#place-create [data-go={name}]').click()")
        assert places(create)[0] == [name]


def test_the_conversation_is_one_and_the_same_everywhere(create, site):
    count = "['[role=log]', 'textarea', 'nav', 'aside'].map(e => document.querySelectorAll(e).length)"
    assert create.run(count) == [1, 1, 1, 1]
    press(create, "k", ctrlKey=True)
    create.write("one")
    assert until(lambda: site.eren.requests == ["one"])
    site.messages.on_result(result(1, "the answer"))
    create.shows("the answer")
    way(create, "home")
    assert [text for _, text in create.lines()] == ["You\none", "EREN\nthe answer"]


def test_ctrl_k_works_as_before_at_home_and_elsewhere(create, site):
    site.messages.on_result(result(1, "the answer"))
    way(create, "home")
    create.shows("the answer")
    press(create, "k", ctrlKey=True)
    assert create.run("document.activeElement.id") == "text" and seen(create, "#name") and seen(create, "#talk li")
    assert not create.run(MODE)
    way(create, "projects")
    press(create, "k", ctrlKey=True)
    assert seen(create, "#talk li") and seen(create, "#h-projects") and not create.run(MODE)  # over it, not instead


@pytest.mark.parametrize("width, height", [(1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (360, 560)])
def test_create_and_its_conversation_fit_every_size(create, site, width, height):
    site.messages.on_result(result(1, "x" * 900))
    size(create, width, height)
    create.until("document.querySelectorAll('#talk li').length === 1")
    if width <= 1240:  # there Mission Center has to slide away first
        create.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    for _ in range(2):
        assert create.run("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll("
                          "'#place-create, #lines, #talk')].every(e => e.scrollWidth <= e.clientWidth + 1)")
        assert create.run("[...document.querySelectorAll('#text, #send, #notice, .go')].every(e => {"
                          "const r = e.getBoundingClientRect(); "
                          "return r.left >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1; })")
        press(create, "k", ctrlKey=True)
    press(create, "k", ctrlKey=True)
    assert seen(create, "#back") and (width > 1240 or seen(create, "#show-missions"))
    cut = create.run("(() => { const a = document.getElementById('back').getBoundingClientRect(), "
                     "b = document.getElementById('show-missions').getBoundingClientRect(); "
                     "return b.width > 0 && a.right > b.left && a.bottom > b.top; })()")
    assert not cut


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
    tab.shows("news")
    site.messages.on_result(result(2, "more"))
    tab.shows("more")
    assert tab.text("model") == f"AI model: {shown}" + (" (what is wrong)" if value == "unavailable" else "")
