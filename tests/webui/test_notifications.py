"""Web M5-D: notifications over the local server, on the page, and after a real start. All data is invented."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from eren.core.web_notifications import CRITICAL, INFORMATION, WARNING
from tests.webui.test_page import brave, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import Place, place  # noqa: F401 - the fixture
from tests.webui.test_shutdown import in_console
from tests.webui.test_startup import runtime  # noqa: F401 - the fixture

ROUTES = (("notes", {"show": "all"}), ("notes-read", {"up_to": 9}), ("notes-clear", {"up_to": 9}), ("notes-clear-critical", {"up_to": 9}),
          ("quiet", {"mode": "on"}))
FOREIGN = '<img src=x onerror="document.title=1"> <b>no</b>'


# -- the server ----------------------------------------------------------------------------------------------------------


def test_everything_needs_the_key(place):  # noqa: F811
    centre = place.eren.notifications()
    centre.add(CRITICAL, "a", "one")
    for route, content in ROUTES:
        assert place.post(f"/api/{route}", content, key=b"")[0] == 401, route
    assert centre.news().unread == 1 and not centre.news().quiet and len(centre.view()["notes"]) == 1


def test_reading_marking_clearing_and_quiet_mode(place):  # noqa: F811
    place.signed_in()
    centre = place.eren.notifications()
    for level in (INFORMATION, WARNING, CRITICAL):
        centre.add(level, "a", level)
    assert place.updates()["news"] == {"newest": 3, "unread": 3, "quiet": False}

    def notes(route: str, content: dict) -> list:
        status, _, body = place.post(f"/api/{route}", content)
        assert status == 200
        return [(note["text"], note["read"]) for note in json.loads(body)["notes"]]
    assert notes("notes", {"show": "all"}) == [("critical", False), ("warning", False), ("information", False)]
    assert notes("notes-read", {"up_to": 2}) == [("critical", False), ("warning", True), ("information", True)]
    assert notes("notes-clear", {"up_to": 3}) == [("critical", False)]
    assert notes("notes-clear-critical", {"up_to": 3}) == []
    assert notes("quiet", {"mode": "on"})[0][0] == "Quiet Mode was turned on." and place.updates()["news"]["quiet"]


@pytest.mark.parametrize("route, content", [
    ("notes", {"show": "other"}), ("notes", {}), ("notes-read", {"up_to": -1}), ("notes-read", {"up_to": "all"}),
    ("notes-read", {"up_to": True}), ("notes-clear", {"up_to": 1.5}), ("notes-clear-critical", {"everything": 1}),
    ("quiet", {"mode": "loud"}), ("quiet", {"mode": "on", "up_to": 1})])
def test_bad_content_changes_nothing(place, route, content):  # noqa: F811
    place.signed_in()
    place.eren.notifications().add(CRITICAL, "a", "one")
    assert place.post(f"/api/{route}", content)[0] == 400
    assert len(place.eren.notifications().view()["notes"]) == 1 and place.eren.notifications().news().unread == 1


# -- the page ------------------------------------------------------------------------------------------------------------


def lines(tab) -> list[str]:  # noqa: F811
    return tab.run("[...document.querySelectorAll('#alert-list li')].map(e => e.dataset.level + ': ' + e.querySelector('span').textContent)")


def click(tab, name: str) -> None:  # noqa: F811
    tab.run(f"document.getElementById('{name}').click()")


def test_bell_list_filters_marking_and_clearing(tab, site):  # noqa: F811
    centre = site.eren.notifications()
    assert seen(tab, "#bell") and tab.run("document.getElementById('unread').hidden")
    centre.add(INFORMATION, "EREN", "first")
    centre.add(WARNING, "AI model", FOREIGN)
    centre.add(CRITICAL, "Recovery", "third")
    tab.until("document.getElementById('unread').textContent === '3'")
    assert tab.run("document.getElementById('bell').getAttribute('aria-label')") == "Notifications, 3 unread"
    click(tab, "bell")
    tab.until("document.querySelectorAll('#alert-list li').length === 3")
    assert lines(tab) == ["critical: third", "warning: " + FOREIGN, "information: first"] and tab.run("document.title") == "KYRON"
    for kind, count in (("critical", 1), ("warning", 1), ("information", 1), ("unread", 3), ("all", 3)):
        tab.run(f"document.querySelector('[data-kind={kind}]').click()")
        assert len(lines(tab)) == count and tab.run("document.querySelectorAll('#alert-kinds [aria-pressed=true]').length") == 1
    click(tab, "read-alerts")
    tab.until("document.getElementById('unread').hidden && document.getElementById('read-alerts').disabled")
    tab.run("document.querySelector('[data-kind=unread]').click()")
    assert lines(tab) == [] and "Nothing here." in tab.text("alerts")
    tab.run("document.querySelector('[data-kind=all]').click()")
    click(tab, "clear-alerts")
    tab.until("document.querySelectorAll('#alert-list li').length === 1")
    click(tab, "clear-critical")
    assert "Really remove all critical" in tab.text("alerts") and len(centre.view()["notes"]) == 1
    click(tab, "sure-no")
    assert tab.run("document.getElementById('sure').hidden") and len(centre.view()["notes"]) == 1
    click(tab, "clear-critical")
    click(tab, "sure-yes")
    tab.until("document.querySelectorAll('#alert-list li').length === 0")
    assert centre.view()["notes"] == []


def test_what_came_after_the_list_was_shown_is_not_cleared(tab, site, monkeypatch):  # noqa: F811
    centre = site.eren.notifications()
    centre.add(WARNING, "a", "one")
    click(tab, "bell")
    tab.until("document.querySelectorAll('#alert-list li').length === 1")
    monkeypatch.setattr(centre, "_listeners", [])  # the page has not heard of it yet
    centre.add(WARNING, "a", "two")
    click(tab, "clear-alerts")
    tab.until("document.querySelector('#alert-list li span')?.textContent === 'two'")


def test_pop_ups_and_quiet_mode(tab, site):  # noqa: F811
    centre = site.eren.notifications()
    pops = "[...document.querySelectorAll('#pops > div')].map(e => e.dataset.level + ' ' + e.getAttribute('role'))"
    centre.add(INFORMATION, "a", "one")
    tab.until("document.getElementById('unread').textContent === '1'")
    centre.add(WARNING, "a", "two")
    tab.until("document.querySelectorAll('#pops > div').length === 1")
    centre.add(CRITICAL, "a", "three")
    tab.until("document.querySelectorAll('#pops > div').length === 2")
    assert tab.run(pops) == ["warning status", "critical alert"]
    tab.until("document.querySelectorAll('#pops > div').length === 1", 12)  # the warning goes, the critical one stays
    tab.run("document.querySelector('#pops button').click()")
    assert tab.run(pops) == []
    click(tab, "bell")
    tab.until("document.querySelectorAll('#alert-list li').length === 3")
    click(tab, "quiet-mode")
    tab.until("document.getElementById('quiet-mode').textContent === 'Quiet Mode: ON'")
    centre.add(WARNING, "a", "four")
    centre.add(CRITICAL, "a", "five")
    tab.until("document.querySelector('#pops [data-level=critical]') !== null")  # at once: a warning would go by itself later
    assert tab.run(pops) == ["critical alert"] and tab.run("document.getElementById('bell').classList.contains('still')")


def test_a_page_that_comes_later_shows_only_critical_unread_ones(brave, site):  # noqa: F811
    centre = site.eren.notifications()
    centre.add(CRITICAL, "a", "seen")
    centre.mark_read(1)
    centre.add(WARNING, "a", "warning")
    centre.add(CRITICAL, "Recovery", "restored")
    late = brave.tab(site.link())
    late.until("document.querySelector('#pops [data-level=critical]') !== null")
    assert late.run("document.querySelectorAll('#pops > div').length") == 1 and "restored" in late.text("pops") and late.run("document.getElementById('unread').textContent") == "2"


@pytest.mark.parametrize("width, height", [(1920, 1000), (1280, 720), (1000, 700), (1000, 560), (764, 491), (390, 800), (360, 560)])
def test_it_fits_everywhere_and_the_menu_keeps_its_look(tab, site, width, height):  # noqa: F811
    size(tab, width, height)
    for number in range(30):
        site.eren.notifications().add(WARNING if number % 2 else INFORMATION, "EREN", f"number {number} " + "long words " * 12)
    tab.until("document.getElementById('unread').textContent === '30'")
    for name in ("home", "learn", "system"):
        way(tab, name)
        tab.until("!document.getAnimations().some(e => e instanceof CSSTransition)")  # the colours of the menu fade
        assert seen(tab, "#bell") and seen(tab, ".go[data-place=system]") and tab.run("document.documentElement.scrollWidth <= innerWidth"), name
        assert tab.run("(() => { const r = document.getElementById('bell').getBoundingClientRect(), s = document.querySelector('#bell span')"
                       ".getBoundingClientRect(); return r.right <= innerWidth && r.bottom <= innerHeight && s.right <= r.right + 1; })()"), name
        look = "e => { const s = getComputedStyle(e); return [s.fontSize, s.color, s.paddingTop, s.flexDirection].join(); }"
        assert tab.run(f"({look})(document.getElementById('bell')) === ({look})(document.querySelector('.go:not([aria-current])'))")
        assert tab.run("getComputedStyle(document.querySelector('.go[aria-current]')).backgroundImage").startswith("linear-gradient")
    click(tab, "bell")
    tab.until("document.querySelectorAll('#alert-list li').length === 30")
    box = tab.run("(() => { const r = document.getElementById('alerts').getBoundingClientRect(); return [r.left, r.top, innerWidth - r.right, "
                  "innerHeight - r.bottom]; })()")
    assert min(box) >= 0 and seen(tab, "#close-alerts") and seen(tab, "#quiet-mode") and seen(tab, "#clear-critical")


def test_the_keys_of_the_workspaces_do_nothing_behind_the_window(tab):  # noqa: F811
    click(tab, "bell")
    tab.run("document.dispatchEvent(new KeyboardEvent('keydown', {key: '5', bubbles: true}))")
    assert tab.run("document.body.dataset.place") == "home"


# -- a real start --------------------------------------------------------------------------------------------------------


def test_the_recovery_report_of_a_real_start_is_kept(runtime: Path):  # noqa: F811
    script = r'''
core = startup.start()  # a first run that is not closed
os._exit(0)
'''
    assert in_console(script, runtime).returncode == 0
    script = r'''
def then_stop(core):
    def go():
        while not core.eren.news().unread:
            time.sleep(0.05)
        core.request_stop()
    threading.Thread(target=go, daemon=True).start()
when_started(then_stop)
command()
'''
    result = in_console(script, runtime)
    assert result.returncode == 0, result.stdout + result.stderr
    saved = json.loads((runtime / "data" / "notifications.json").read_text(encoding="utf-8"))["notes"]
    assert [(note["level"], note["source"]) for note in saved] == [("warning", "Recovery")] and "not closed properly" in saved[0]["text"]


def test_two_at_almost_the_same_time_pop_up_once_each_and_in_order(tab, site):  # noqa: F811
    centre = site.eren.notifications()
    real, asked = centre.view, []

    def slow() -> dict:  # the first answer comes last, and knows both already
        asked.append(1)
        if len(asked) == 1:
            until(lambda: centre.news().newest == 2, 5)
            time.sleep(0.6)
        return real()
    centre.view = slow
    centre.add(WARNING, "a", "one")
    assert until(lambda: asked, 5)
    centre.add(CRITICAL, "a", "two")
    tab.until("document.querySelectorAll('#pops > div').length >= 2")
    tab.run("new Promise(done => setTimeout(done, 900))")
    assert tab.run("[...document.querySelectorAll('#pops > div span')].map(e => e.textContent)") == ["one", "two"]
