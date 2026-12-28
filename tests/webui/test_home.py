"""Web EH-1, EH-2 on the page: it tells where it is, follows EREN to another workspace with the same conversation, and shows the briefing."""

from __future__ import annotations

import json
import time

import pytest

from tests.webui.test_galaxy import learn  # noqa: F401
from tests.webui.test_messages import result
from tests.webui.test_page import boxes, brave, seen, site, size, tab, until, way  # noqa: F401
from webui import gate
from webui.gate import Refused


def finish(site, one) -> None:  # noqa: F811
    for observer in list(site.eren.observers):
        observer.on_result(one)


def told(site) -> dict:  # noqa: F811
    """Where the page has said last that it is."""
    known = [one for one in getattr(site.eren, "asked_home", []) if one.startswith("at ")]
    return json.loads(known[-1][3:]) if known else {}


def test_the_page_tells_where_it_is_and_no_name(learn, site):  # noqa: F811
    assert until(lambda: told(site) == {"place": "learn", "tab": "galaxy", "folder": "", "item": 0})
    learn.run("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'Images').click()")
    assert until(lambda: told(site).get("folder") == "Images")
    learn.until("document.querySelectorAll('#folder-items li').length === 5")
    learn.run("[...document.querySelectorAll('#folder-items button')].find(e => e.title === 'red.png').click()")
    assert until(lambda: told(site)["item"] == 21)
    learn.run("[...document.querySelectorAll('#folder-items button')].find(e => e.title === 'Trips').click()")
    assert until(lambda: told(site) == {"place": "learn", "tab": "galaxy", "folder": "20", "item": 0})
    learn.run("document.getElementById('tab-notes').click()")
    assert until(lambda: told(site)["tab"] == "notes")
    for name in ("develop", "record", "home", "create"):  # quickly: the last one counts
        way(learn, name)
    assert until(lambda: told(site) == {"place": "create", "tab": "notes", "folder": "", "item": 0})
    assert "red.png" not in str(site.eren.asked_home) and "Trips" not in str(site.eren.asked_home)


def test_the_description_that_is_open_is_the_chosen_file(learn, site):  # noqa: F811
    learn.run("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'Images').click()")
    learn.until("document.querySelectorAll('#folder-items .about').length > 1")
    learn.run("document.querySelectorAll('#folder-items .about')[1].click()")
    assert until(lambda: told(site)["item"] == 22)
    learn.run("document.getElementById('about-close').click()")
    assert until(lambda: told(site)["item"] == 0)


def test_the_page_follows_eren_and_the_conversation_comes_along(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    finish(site, result(1, "Can we switch to Develop?"))
    site.eren.go_to("develop")
    tab.until("document.body.dataset.place === 'develop' && location.hash === '#/develop'")
    assert seen(tab, "#talk") and "Can we switch to Develop?" in tab.text("talk") and tab.run("document.activeElement.id") == "text"
    site.eren.go_to("learn/notes")
    tab.until("document.body.dataset.place === 'learn' && !document.getElementById('notes').hidden")
    site.eren.go_to("home")
    tab.until("document.body.dataset.place === 'home'")
    assert seen(tab, "#talk")
    site.eren.go_to("missions")
    tab.until("document.body.classList.contains('missions-open')")


def test_a_page_that_opens_later_does_not_jump(site, brave):  # noqa: F811
    site.eren.go_to("develop")
    page = brave.tab(site.link())
    page.until("document.getElementById('core').innerText.includes('Ready')", 30)
    time.sleep(0.5)
    assert page.run("document.body.dataset.place") == "home"


def test_the_briefing_is_asked_for_and_shown_with_yes_and_no(brave, site):  # noqa: F811
    def greets() -> int:
        site.eren.offer("Yes", "No")
        finish(site, result(900, "Good morning. KYRON is ready.\nCan we switch to Record for step 2: <b>x</b>? Please answer yes or no."))
        return 900
    site.eren.greets = greets
    tab = brave.tab(site.link())
    tab.until("document.body.classList.contains('open')")
    assert "Good morning." in tab.text("talk") and "<b>x</b>" in tab.text("talk") and "yes or no" not in tab.text("talk")
    assert tab.run("[...document.querySelectorAll('#choices button')].map(e => e.textContent)") == ["Yes", "No"]
    assert site.eren.asked_home.count("hello") == 1


@pytest.mark.parametrize("answers", [False, True])
def test_the_briefing_is_spoken_at_the_first_click_unless_it_answers(brave, site, answers, monkeypatch):  # noqa: F811
    def greets() -> int:
        site.eren.offer("Yes", "No")
        finish(site, result(900, "Good morning. Can we switch to Record? Please answer yes or no."))
        return 900
    site.eren.greets, site.eren.voice, site.eren.sounds = greets, True, {}
    asked = []
    site.eren.sound = lambda request, piece: asked.append(request) or b""
    site.eren.speaks, site.eren.speaking_problem = lambda: True, lambda: ""
    tab = brave.tab(site.link())
    monkeypatch.setattr(tab, "run", lambda script: tab.ask("Runtime.evaluate", expression=script, returnByValue=True)["result"].get("value"))  # only looks: this is no action of the user
    tab.until("document.querySelectorAll('#choices button').length === 2", 30)
    time.sleep(0.4)
    assert asked == []  # Brave allows no sound before
    where = tab.run("(() => { const b = (" + ("document.querySelector('#choices button')" if answers else "document.getElementById('h-talk')") + ").getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; })()")
    for kind in ("mousePressed", "mouseReleased"):
        tab.ask("Input.dispatchMouseEvent", type=kind, x=where[0], y=where[1], button="left", clickCount=1)
    if answers:
        time.sleep(0.6)
        assert 900 not in asked
    else:
        assert until(lambda: asked[:1] == [900])


@pytest.mark.parametrize("content", ["at", "at x", "goodbye", ""])
def test_only_known_words_are_understood(content):
    from eren.core.web_facade import WebFacade

    class Bare(WebFacade):
        def __init__(self) -> None:
            self._places = self._plans = None
    if content.startswith("at "):
        return
    with pytest.raises(ValueError):
        Bare().home(content)


def test_the_request_is_a_post_with_one_text():
    assert gate._ROUTES["/api/home"] == ("POST", gate.Route.HOME) and gate._FIELDS[gate.Route.HOME] == ("do", str) and Refused
