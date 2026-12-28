"""Web M5-F1: the mode in the bottom line and the real values on the System page. All values are invented."""

from __future__ import annotations

import json

import pytest

from eren.core.contracts import FacadeState, FacadeStatus
from eren.core.web_notifications import CRITICAL, WARNING
from eren.engines.system import SystemValues
from tests.webui.test_page import brave, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import place  # noqa: F401 - the fixture

VALUES = SystemValues(12, 41, 50, 0, 8.0, 16.0, 5.0, 6.0, 61)
RINGS = "[...document.querySelectorAll('#rings li')].map(e => [e.querySelector('b').textContent, e.querySelector('small').textContent, " \
        "e.querySelector('.share').getAttribute('stroke-dasharray')])"


def change_mode(site, mode: str) -> None:  # noqa: F811
    site.eren.now = mode
    for observer in list(site.eren.observers):
        observer.on_status(FacadeStatus(FacadeState.IDLE))


def look_again(tab) -> None:  # noqa: F811
    """As if the user came back to this tab; then the page measures at once, if it measures at all."""
    tab.run("document.dispatchEvent(new Event('visibilitychange')); new Promise(done => setTimeout(done, 400))")


def test_the_values_need_the_key_and_the_right_content(place):  # noqa: F811
    assert place.post("/api/system", {"show": "all"})[0] == 401
    place.signed_in()
    place.eren.values = VALUES
    status, _, body = place.post("/api/system", {"show": "all"})
    assert status == 200 and json.loads(body) == vars(VALUES)
    for content in ({"show": "me"}, {"show": 1}, {}, {"show": "all", "more": 1}):
        assert place.post("/api/system", content)[0] == 400
    assert place.eren.looks == 1


def test_a_new_mode_reaches_a_waiting_page(place):  # noqa: F811
    place.signed_in()
    latest = place.updates()["latest"]
    change_mode(place, "gaming")
    news = place.updates(latest)
    assert (news["mode"], news["latest"]) == ("gaming", latest + 1)


def test_the_mode_is_shown_and_gaming_lets_only_critical_ones_pop_up(tab, site):  # noqa: F811
    mode = "document.querySelector('#mode b').textContent"
    tab.until(f"{mode} === 'Normal'")
    change_mode(site, "gaming")
    tab.until(f"{mode} === 'Gaming'")
    centre = site.eren.notifications()
    centre.add(WARNING, "a", "one")
    centre.add(CRITICAL, "a", "two")
    tab.until("document.querySelector('#pops [data-level=critical]') !== null")
    assert tab.run("document.querySelectorAll('#pops > div').length") == 1 and tab.text("unread") == "2"
    change_mode(site, "creation")
    tab.until(f"{mode} === 'Editing'")
    centre.add(WARNING, "a", "while editing")  # as in Gaming Mode (IX-11)
    tab.until("document.getElementById('unread').textContent === '3'")
    assert tab.run("document.querySelector('#pops [data-level=warning]')") is None
    change_mode(site, "normal")
    tab.until(f"{mode} === 'Normal'")
    centre.add(WARNING, "a", "three")
    tab.until("document.querySelector('#pops [data-level=warning]') !== null")


def test_real_values_only_while_the_system_page_is_open(tab, site):  # noqa: F811
    site.eren.values = VALUES
    look_again(tab)
    assert getattr(site.eren, "looks", 0) == 0
    way(tab, "system")
    tab.until("document.querySelector('#rings small').textContent === '12%'")
    assert tab.run(RINGS) == [["CPU", "12%", "12 100"], ["GPU", "41%", "41 100"], ["RAM", "50%", "50 100"], ["Disk", "0%", "0 100"]]
    assert "Coming soon" not in tab.run("document.getElementById('rings').closest('section').textContent")
    tab.talk()  # the dock stands beside it, so the values are still in sight
    looks = site.eren.looks
    look_again(tab)
    assert until(lambda: site.eren.looks > looks)
    way(tab, "learn")
    looks = site.eren.looks
    look_again(tab)
    assert site.eren.looks == looks


def test_what_is_missing_is_not_available_and_never_zero(tab, site):  # noqa: F811
    way(tab, "system")
    tab.until("document.querySelector('#rings small').textContent === 'Not available'")
    assert [ring[1:] for ring in tab.run(RINGS)] == [["Not available", "0 100"]] * 4
    site.eren.values = VALUES
    look_again(tab)
    tab.until("document.querySelector('#rings small').textContent === '12%'")


@pytest.mark.parametrize("width, height", [(1920, 1000), (1280, 720), (1000, 560), (390, 800), (360, 560)])
def test_it_fits_everywhere(tab, site, width, height):  # noqa: F811
    size(tab, width, height)
    site.eren.values = SystemValues(processor=100, memory=100)
    change_mode(site, "creation")
    way(tab, "system")
    tab.until("document.querySelector('#rings small').textContent === '100%'")
    assert seen(tab, "#mode") and tab.run("document.documentElement.scrollWidth <= innerWidth")
    assert seen(tab, "#rings li:last-child small") == (height >= 640)  # a lower window has no room without scrolling
    assert tab.run("[...document.querySelectorAll('#rings li, #rings small')].every(e => e.scrollWidth <= e.clientWidth + 1)")
