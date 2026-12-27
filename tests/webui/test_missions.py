"""Web MC-1: Mission Center over the local server and on the page. All data is invented."""

from __future__ import annotations

import json
import time

import pytest

from tests.webui.test_page import SIZES, brave, press, seen, site, size, tab, way  # noqa: F401 - fixtures
from tests.webui.test_server import Place, place  # noqa: F401 - the fixture

FOREIGN = '<img src=x onerror="document.title=1"> <b>no</b>'
FEED = "[...document.querySelectorAll('#feed li')].map(e => [...e.children].map(c => c.textContent))"
LIST = "[...document.querySelectorAll('#mission-list li')].map(e => e.dataset.result + ': ' + e.querySelector('span').textContent)"


def one(what: str, result: str = "done", *, ago: float = 60, took: float | None = 0.4, steps=("done",), reason: str = "") -> dict:
    return {"what": what, "result": result, "began": time.time() - ago, "took": took, "steps": list(steps), "reason": reason}


def many(count: int) -> list[dict]:
    return [one(f"Mission {'abcdefghij'[at // 10]}{'abcdefghij'[at % 10]}", ("done", "failed", "stopped", "unknown")[at % 4],
                reason="" if at % 4 == 0 else "Invented reason.") for at in range(count)]


# -- the server ----------------------------------------------------------------------------------------------------------


def test_the_list_needs_the_key_and_the_right_content(place):  # noqa: F811
    place.eren.report_missions(ended=many(3))
    assert place.post("/api/missions", {"show": "all"})[0] == 401
    place.signed_in()
    status, _, body = place.post("/api/missions", {"show": "all"})
    assert status == 200 and json.loads(body) == place.eren.missions
    for content in ({"show": "me"}, {"show": 1}, {}, {"show": "all", "more": 1}):
        assert place.post("/api/missions", content)[0] == 400


def test_a_waiting_page_hears_of_a_change(place):  # noqa: F811
    place.signed_in()
    before = place.updates()
    place.eren.report_missions(ended=many(1))
    after = place.updates(before["latest"])
    assert after["missions"] == before["missions"] + 1 and after["latest"] > before["latest"] and after["events"] == []
    place.messages.close()
    place.eren.report_missions()
    assert place.messages.updates(0, 0).missions == after["missions"]


# -- the page ------------------------------------------------------------------------------------------------------------


def test_home_shows_the_last_ten_and_see_more_shows_all(tab, site):  # noqa: F811
    size(tab, 1366, 768)
    tab.until("document.getElementById('mission-now').textContent === 'Nothing is running.'")
    assert not seen(tab, "#feed") and "Nothing has been done" in tab.text("no-missions")
    site.eren.report_missions(now=one("Open Notepad", "running", took=None), waiting=[one("Mute the system", "waiting", took=None)], ended=many(50))
    tab.until(FEED + ".length === 10")
    assert tab.text("mission-now") == "Open Notepad." and tab.text("mission-next") == "Mute the system."
    result, clock, what = tab.run(FEED)[1]
    assert (result, what) == ("Failed", "Mission ab") and ":" in clock
    assert not seen(tab, "#missions header .soon") and seen(tab, "#feed") and seen(tab, "#more-missions")
    tab.run("document.getElementById('more-missions').click()")
    tab.until("document.getElementById('all-missions').open")
    assert len(tab.run(LIST)) == 50
    assert "Took less than a second. Invented reason." in tab.text("mission-list")


def test_the_filters(tab, site):  # noqa: F811
    site.eren.report_missions(ended=many(8))
    tab.until(FEED + ".length === 8")
    tab.run("document.getElementById('more-missions').click()")
    for kind, results in (("done", {"done"}), ("failed", {"failed", "unknown"}), ("stopped", {"stopped"}),
                          ("all", {"done", "failed", "stopped", "unknown"})):
        tab.run(f"document.querySelector('#mission-kinds [data-kind={kind}]').click()")
        assert {line.split(":")[0] for line in tab.run(LIST)} == results
        assert tab.run("document.querySelector('#mission-kinds [aria-pressed=true]').dataset.kind") == kind
    site.eren.report_missions(ended=[one("Only one")])  # an open panel follows
    tab.until(LIST + ".length === 1")
    tab.run("document.querySelector('#mission-kinds [data-kind=stopped]').click()")
    assert tab.run(LIST) == [] and seen(tab, "#none-like-that")


def test_details_are_told_in_words(tab, site):  # noqa: F811
    site.eren.report_missions(ended=[one("Sort downloads", "stopped", took=61.2, steps=("done", "stopped", "waiting"), reason="You stopped it."),
                                     one("Old one", ago=3 * 86400, took=1.2)])
    tab.until(FEED + ".length === 2")
    text = tab.run("document.querySelector('#mission-list li p').textContent")
    assert text == "Took 61 seconds. Step 1: done. Step 2: stopped. Step 3: waiting. You stopped it."
    assert tab.run("document.querySelectorAll('#mission-list li p')[1].textContent") == "Took 1 second."
    assert len(tab.run(FEED)[1][1]) > 8  # with its day


def test_steps_move_the_ring(tab, site):  # noqa: F811
    from eren.core.contracts import FacadeState, FacadeStatus

    def step(text: str) -> None:
        site.eren.step = text
        for observer in list(site.eren.observers):
            observer.on_status(FacadeStatus(FacadeState.PROCESSING if text else FacadeState.IDLE))
    size(tab, 1366, 768)
    ring = "document.getElementById('mission-share').getAttribute('stroke-dasharray')"
    assert tab.text("mission-step") == "No steps now." and tab.run(ring) == "0 100"
    step("Step 3 of 5")
    tab.until("document.getElementById('mission-step').textContent === 'Step 3 of 5.'")
    assert tab.text("mission-progress") == "2 of 5 steps are done." and tab.run(ring) == "40 100"
    step("")
    tab.until("document.getElementById('mission-step').textContent === 'No steps now.'")
    assert tab.run(ring) == "0 100"


def test_foreign_words_stay_words(tab, site):  # noqa: F811
    size(tab, 1366, 768)
    site.eren.report_missions(now=one(FOREIGN), waiting=[one(FOREIGN)], ended=[one(FOREIGN, FOREIGN, reason=FOREIGN)])
    tab.until(FEED + ".length === 1")
    assert tab.run("document.querySelectorAll('#missions img, #all-missions img, #feed li span b').length") == 0
    assert tab.run("document.title") != "1" and FOREIGN in tab.text("feed")


@pytest.mark.parametrize("width, height", SIZES)
def test_a_full_list_fits_every_window(tab, site, width, height):  # noqa: F811
    size(tab, width, height)
    site.eren.report_missions(now=one("Open another window of Visual Studio Code"), waiting=[one("Increase the volume by 10")] * 2,
                              ended=[one("Open another window of Visual Studio Code", "unknown", ago=9 * 86400)] * 50)
    tab.until(FEED + ".length === 10")
    if width <= 1240:
        tab.run("document.getElementById('show-missions').click()")
        tab.until("document.getElementById('close-missions').getBoundingClientRect().right <= innerWidth")
    assert tab.run("(e => e.scrollHeight <= e.clientHeight + 1 && e.scrollWidth <= e.clientWidth + 1)(document.getElementById('missions'))")
    assert tab.run("[...document.querySelectorAll('#missions-now section')].every(e => e.scrollHeight <= e.clientHeight + 1 && "
                   "e.scrollWidth <= e.clientWidth + 1)")
    assert tab.run("document.getElementById('feed').clientHeight") >= 36 and seen(tab, "#more-missions")
    tab.run("document.getElementById('more-missions').click()")
    assert tab.run("(b => b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight)"
                   "(document.getElementById('all-missions').getBoundingClientRect())")
    assert tab.run("(e => e.scrollHeight > e.clientHeight && e.scrollWidth <= e.clientWidth)(document.getElementById('mission-list'))")


def test_the_panel_has_the_keyboard_until_it_is_closed(tab, site):  # noqa: F811
    size(tab, 1366, 768)
    site.eren.report_missions(ended=many(2))
    tab.until(FEED + ".length === 2")
    tab.run("document.getElementById('more-missions').focus(); document.getElementById('more-missions').click()")
    assert tab.run("document.getElementById('all-missions').contains(document.activeElement)")
    tab.run("document.getElementById('close-all-missions').click()")
    assert not tab.run("document.getElementById('all-missions').open") and tab.run("document.activeElement.id") == "more-missions"


def test_only_home_shows_them_and_the_others_say_coming_soon(tab, site):  # noqa: F811
    site.eren.report_missions(ended=many(2))
    tab.until(FEED + ".length === 2")
    for name in ("create", "develop"):  # Projects is connected since Web PR-1, System since SY-6, Record since CR-10
        way(tab, name)
        assert not tab.run("document.querySelector('#missions header .soon').hidden") and not seen(tab, "#feed"), name
    way(tab, "home")
    assert tab.run("document.querySelector('#missions header .soon').hidden")


def test_the_page_asks_only_when_something_has_changed(tab, site):  # noqa: F811
    tab.until("document.getElementById('mission-now').textContent === 'Nothing is running.'")  # the page's first question is over
    asked = []
    real = site.eren.mission_list
    site.eren.mission_list = lambda: asked.append(1) or real()
    for name in ("system", "home"):
        way(tab, name)
    from eren.core.contracts import FacadeState, FacadeStatus
    for state in (FacadeState.PROCESSING, FacadeState.IDLE):
        for observer in list(site.eren.observers):
            observer.on_status(FacadeStatus(state))
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert asked == []
    site.eren.report_missions(ended=many(1))
    tab.until(FEED + ".length === 1")
    assert len(asked) == 1
