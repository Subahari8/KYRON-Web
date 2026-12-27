"""Web SY-6 to SY-11 on the page: real values in System, the power plan with a second press, and Windows' own windows."""

from __future__ import annotations

import time

import pytest

from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401

VIEW = {"told": "", "windows": "Windows 11 <b>Pro</b>", "processor": "Zebra 5500", "graphics": "Quokka 3050", "board": "B450", "memory": 17 * 10 ** 9, "display": "1920 x 1080, 60 Hz", "running": 209022,
        "drivers": [{"kind": "Graphics", "name": "Quokka 3050", "version": "32.0", "made": "2026-11-28"}], "problems": 0, "updated": "2026-12-21", "restart": False, "firewall": "good", "antivirus": "good",
        "power": {"plans": [{"name": "Balanced", "active": True}, {"name": "Power saver", "active": False}], "screen": 10, "sleep": 0, "hibernate": None}, "recycle_bin": 0, "logs": 2048, "backup": "2026-12-27"}


class Own:
    def __init__(self) -> None:
        self.now, self.did = dict(VIEW), []

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        return self.now


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    one = site.eren.own_details = Own()
    way(tab, "system")
    tab.until("document.getElementById('pc-processor').textContent === 'Zebra 5500'")
    return one


def texts(tab, *names: str) -> list[str]:  # noqa: F811
    return [tab.run(f"document.getElementById('{name}').textContent") for name in names]


def again(tab, own, **more) -> None:  # noqa: F811
    own.now = {**own.now, **more}
    way(tab, "home")
    way(tab, "system")
    time.sleep(0.3)


def click(tab, selector: str) -> None:  # noqa: F811
    tab.run(f"document.querySelector({selector!r}).click()")


def test_the_real_values_are_shown(tab, own):  # noqa: F811
    assert texts(tab, "pc-windows", "pc-memory", "pc-running", "pc-restart", "pc-updated", "pc-safe") == ["Windows 11 <b>Pro</b>", "16 GB", "2 days", "No restart", "Last 21 Dec 2026", "Both on"]
    assert texts(tab, "driver-graphics", "driver-audio", "pc-problems") == ["32.0, 28 Nov 2026", "Not known", "None"]
    assert texts(tab, "power-plan", "power-screen", "power-sleep", "power-hibernate", "pc-bin", "pc-logs", "pc-backup") == ["Balanced", "After 10 minutes", "Never", "Not known", "Empty", "2.0 KB", "27 Dec 2026"]
    assert "Coming soon" not in tab.text("place-system") + tab.text("missions-system") and tab.run("document.querySelector('#missions header .soon').hidden")


def test_what_needs_attention_stands_out_and_what_is_unknown_is_not_all_right(tab, own):  # noqa: F811
    again(tab, own, restart=True, antivirus="off", problems=2)
    assert texts(tab, "pc-restart", "pc-safe", "pc-antivirus", "pc-problems") == ["Restart needed", "Please look", "Off", "2"]
    assert tab.run("['pc-restart', 'pc-safe', 'pc-antivirus', 'pc-problems'].every(id => document.getElementById(id).hasAttribute('data-low'))")
    again(tab, own, restart=None, antivirus="", firewall="", problems=None, running=None, updated="", backup="", logs=None, drivers=[], power={"plans": [], "screen": None, "sleep": None, "hibernate": None})
    assert set(texts(tab, "pc-restart", "pc-safe", "pc-antivirus", "pc-problems", "pc-running", "power-plan", "pc-logs", "driver-graphics")) == {"Not known"} and texts(tab, "pc-backup") == ["None found"]


def test_the_power_plan_needs_a_second_press(tab, own):  # noqa: F811
    click(tab, "#power-plans button")
    time.sleep(0.3)
    assert not any(one.startswith("use") for one in own.did) and tab.run("document.querySelector('#power-plans button').textContent") == "Press again"
    click(tab, "#power-plans button")
    assert until(lambda: "use 1" in own.did)


def test_the_tools_open_what_they_say(tab, own):  # noqa: F811
    own.now = {**own.now, "told": "The <b>x</b> is open now."}
    for name, tool in (("tool-settings", "settings"), ("tool-control-panel", "control panel"), ("tool-terminal", "terminal"), ("tool-task-manager", "task manager"), ("tool-device-manager", "device manager"),
                       ("tool-system-restore", "system restore"), ("updates-page", "updates"), ("power-page", "power")):
        click(tab, f"#{name}")
        assert until(lambda: f"open {tool}" in own.did), tool
    tab.until("document.getElementById('computer-told').textContent === 'The <b>x</b> is open now.'")


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    long = "A rather long name of something in this computer that does not fit"
    again(tab, own, windows=long, processor=long, graphics=long, board=long, display=long, drivers=[{"kind": kind, "name": long, "version": "32.0.16.2147", "made": "2026-11-28"} for kind in ("Graphics", "Audio", "Network", "Chipset")],
          power={"plans": [{"name": f"{long} {n}", "active": n == 0} for n in range(6)], "screen": 10, "sleep": 30, "hibernate": 60})
    size(tab, width, height)
    time.sleep(0.2)
    assert tab.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-system'))")
    assert tab.run("[...document.querySelectorAll('#place-system .row > section, #place-system .fact')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.innerText.slice(0, 30))") == []
