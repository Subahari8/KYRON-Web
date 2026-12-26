"""Web HC-1: the health check over the local server and on the page. All data is invented."""

from __future__ import annotations

import json
import time

import pytest

from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import place  # noqa: F401 - the fixture

FOREIGN = '<img src=x onerror="document.title=1">'
LIST = "[...document.querySelectorAll('#health-list li')].map(e => [e.dataset.state, ...[...e.children].map(c => c.textContent)])"


def row(name: str, state: str = "ok", words: str = "Fine.", help: str = "") -> dict:  # noqa: A002
    return {"name": name, "state": state, "words": words, "help": help}


def test_it_needs_the_key_and_the_right_content(place):  # noqa: F811
    for what in ("show", "check"):
        assert place.post("/api/health", {"do": what})[0] == 401
    place.signed_in()
    for content in ({"do": "repair"}, {"do": 1}, {}, {"do": "check", "more": 1}, {"show": "all"}):
        assert place.post("/api/health", content)[0] == 400
    assert not hasattr(place.eren, "checks")
    status, _, body = place.post("/api/health", {"do": "show"})
    assert status == 200 and json.loads(body)["rows"] == [] and not hasattr(place.eren, "checks")
    assert place.post("/api/health", {"do": "check"})[0] == 200 and place.eren.checks == 1


def test_a_waiting_page_hears_of_a_result(place):  # noqa: F811
    place.signed_in()
    before = place.updates()
    place.eren.report_health(running=True)
    after = place.updates(before["latest"])
    assert after["health"] == before["health"] + 1 and after["events"] == []


def test_the_button_checks_and_the_result_is_shown(tab, site):  # noqa: F811
    size(tab, 1366, 768)
    way(tab, "system")
    fact = "[...document.querySelectorAll('#health-fact b, #health-fact small')].map(e => e.textContent)"
    assert tab.run(fact) == ["Not checked", "Press Check health"] and seen(tab, "#show-health") and not hasattr(site.eren, "checks")
    tab.run("document.getElementById('show-health').click()")
    assert until(lambda: getattr(site.eren, "checks", 0) == 1)
    site.eren.report_health(running=True, rows=[row("Disk space")])
    tab.until("document.getElementById('check-health').disabled")
    assert tab.text("health-now").startswith("Checking.") and tab.run(fact)[0] == "Checking" and len(tab.run(LIST)) == 1
    site.eren.report_health(at=time.time(), state="problem", rows=[row("Disk space"), row("AI answer", "problem", "No answer.", "Check again."),
                                                                  row("Voice", "warning"), row("Other", "skipped")])
    tab.until("!document.getElementById('check-health').disabled")
    assert tab.run(LIST) == [["ok", "Disk space", "OK", "Fine."], ["problem", "AI answer", "Problem", "No answer. Check again."],
                             ["warning", "Voice", "Warning", "Fine."], ["skipped", "Other", "Not checked", "Fine."]]
    assert tab.run(fact)[0] == "Problem found" and tab.run(fact)[1].startswith("Checked ") and tab.text("health-now").startswith("Problem found. Checked")
    tab.run("document.getElementById('check-health').click()")
    assert until(lambda: site.eren.checks == 2)
    tab.run("document.getElementById('close-health').click()")
    assert not tab.run("document.getElementById('health').open")


def test_opening_the_page_or_system_checks_nothing(tab, site):  # noqa: F811
    for name in ("system", "home", "system"):
        way(tab, name)
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert not hasattr(site.eren, "checks")


def test_a_later_page_sees_the_last_result(tab, site):  # noqa: F811
    site.eren.report_health(at=time.time(), state="ok", rows=[row("Disk space")])
    tab.until("document.querySelector('#health-fact b').textContent === 'Everything is fine'")
    tab.run("location.reload()")
    tab.until("document.querySelector('#health-fact b').textContent === 'Everything is fine'")


def test_foreign_words_stay_words(tab, site):  # noqa: F811
    site.eren.report_health(at=1.0, state=FOREIGN, rows=[row(FOREIGN, FOREIGN, FOREIGN, FOREIGN)])
    tab.until(LIST + ".length === 1")
    assert tab.run("document.querySelectorAll('#health img').length") == 0 and tab.run(LIST)[0][2] == "Not checked"


@pytest.mark.parametrize("width, height", SIZES)
def test_the_panel_and_the_button_fit_every_window(tab, site, width, height):  # noqa: F811
    size(tab, width, height)
    site.eren.report_health(at=time.time(), state="warning", rows=[row(f"Conversation model {'abcdefghijkl'[at]}", "warning", "A long line of words. " * 5)
                                                                  for at in range(12)])
    tab.until(LIST + ".length === 12")
    way(tab, "system")
    assert seen(tab, "#show-health") and seen(tab, "#show-apps")
    tab.run("document.getElementById('show-health').click()")
    assert tab.run("(b => b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight)"
                   "(document.getElementById('health').getBoundingClientRect())")
    assert seen(tab, "#check-health") and tab.run("(e => e.scrollWidth <= e.clientWidth)(document.getElementById('health-list'))")
