"""Web SY-1 to SY-4 on the page: drives, folders, startup apps and the network; switching needs a second press."""

from __future__ import annotations

import time

import pytest

from eren.core.contracts import FacadeStatus
from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401

GB = 2 ** 30
VIEW = {"told": "", "measuring": False, "network": {"level": "internet", "kind": "cable", "speed": 10 ** 9, "down": 2048, "up": None},
        "drives": [{"letter": "C", "total": 465 * GB, "free": 300 * GB, "low": False}, {"letter": "E", "total": 466 * GB, "free": 12 * GB, "low": True}],
        "places": [{"name": "Downloads", "size": 500 * 2 ** 20, "whole": True}, {"name": "AI models", "size": 7 * GB, "whole": False}, {"name": "Temporary files", "size": None, "whole": True}],
        "apps": [{"key": 5, "name": "Zebra <b>x</b>", "on": True, "own": True}, {"key": 6, "name": "Quiet", "on": False, "own": True}, {"key": 7, "name": "Driver", "on": True, "own": False}]}


class Own:
    def __init__(self, eren) -> None:
        self.eren, self.now, self.did = eren, dict(VIEW), []

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        return {"network": self.now["network"], "told": ""} if what == "network" else self.now

    def tell(self, **more) -> None:
        self.now = {**self.now, **more}
        self.eren.computer_number = getattr(self.eren, "computer_number", 0) + 1
        for observer in list(self.eren.observers):
            observer.on_status(FacadeStatus(self.eren.state))


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    one = site.eren.computer = Own(site.eren)
    way(tab, "system")
    tab.until("document.querySelectorAll('#startup-apps li').length === 3")
    return one


def click(tab, selector: str) -> None:  # noqa: F811
    tab.run(f"document.querySelector({selector!r}).click()")


def test_everything_is_shown_as_text(tab, own):  # noqa: F811
    assert tab.run("[...document.querySelectorAll('#drives li')].map(e => [e.innerText.replace(/\\s+/g, ' '), e.hasAttribute('data-low')])") == [
        ["Drive C 300 GB of 465 GB free", False], ["Drive E 12.0 GB of 466 GB free", True]]
    places = tab.text("known-places")
    assert "500 MB" in places and "more than 7.0 GB" in places and "Not measured" in places
    assert [tab.text(name) for name in ("net-level", "net-kind", "net-down", "net-up")] == ["Connected", "Cable, 1 Gbit a second", "2.0 KB a second", "Not measured"]
    assert "Zebra <b>x</b>" in tab.text("startup-apps") and tab.run("[...document.querySelectorAll('#startup-apps li')].map(e => e.querySelectorAll('button').length)") == [1, 1, 0]


def test_switching_needs_a_second_press_on_the_same_app(tab, own):  # noqa: F811
    click(tab, "#startup-apps [data-at='5']")
    time.sleep(0.3)
    assert "off 5" not in own.did and tab.run("document.querySelector(\"#startup-apps [data-at='5']\").textContent") == "Press again"
    click(tab, "#startup-apps [data-at='6']")
    time.sleep(0.3)
    assert not any(one.startswith(("on", "off")) for one in own.did)
    click(tab, "#startup-apps [data-at='6']")
    assert until(lambda: "on 6" in own.did)
    own.now = {**own.now, "told": "Windows did not let me <b>x</b>."}
    for _ in range(2):
        click(tab, "#startup-apps [data-at='5']")
    tab.until("document.getElementById('computer-told').textContent === 'Windows did not let me <b>x</b>.'")
    assert own.did.count("off 5") == 1


def test_measuring_and_the_pages_of_windows(tab, own):  # noqa: F811
    click(tab, "#measure-places")
    assert until(lambda: "measure" in own.did)
    own.tell(measuring=True)
    tab.until("document.getElementById('measure-places').disabled && document.getElementById('known-places').innerText.includes('Measuring')")
    own.tell(measuring=False, places=[{"name": "Temporary files", "size": 3 * GB, "whole": True}])
    tab.until("document.getElementById('temporary-files').textContent === '3.0 GB'")
    for name, page in (("startup-page", "startup"), ("network-page", "network"), ("clean-page", "storage"), ("starts-page", "startup")):
        click(tab, f"#{name}")
        assert until(lambda: own.did[-1] == f"page {page}" or f"page {page}" in own.did), page


def test_only_system_asks_and_the_network_is_asked_again(tab, own):  # noqa: F811
    own.now = {**own.now, "network": {"level": "none", "kind": "", "speed": 0, "down": None, "up": None}}
    tab.until("document.getElementById('net-level').textContent === 'Not connected' && document.getElementById('net-kind').textContent === 'None'")
    way(tab, "home")
    time.sleep(0.3)
    before = len(own.did)
    own.tell()
    time.sleep(0.5)
    assert len(own.did) == before


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    own.tell(apps=[{"key": n, "name": f"A rather long name of a startup app {n}", "on": n % 2 == 0, "own": n < 20} for n in range(1, 40)],
             places=[{"name": f"Folder with a long name {n}", "size": n * GB, "whole": True} for n in range(1, 9)], drives=[{**VIEW["drives"][0], "letter": letter} for letter in "CDEF"])
    tab.until("document.querySelectorAll('#startup-apps li').length === 39")
    size(tab, width, height)
    time.sleep(0.2)
    assert tab.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-system'))")
    assert tab.run("[...document.querySelectorAll('#place-system .row > section')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.innerText.slice(0, 30))") == []
