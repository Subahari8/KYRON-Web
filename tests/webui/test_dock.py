"""The conversation beside every workspace, the panel of EREN, and code on its way into Develop (Owner, 2026-12-27)."""

from __future__ import annotations

import json
import time

import pytest

from eren.core.contracts import FacadeState, FacadeStatus
from tests.webui.test_develop import work  # noqa: F401
from tests.webui.test_messages import result
from tests.webui.test_page import MODE, PLACES, SIZES, boxes, brave, places, seen, site, size, tab, until, way  # noqa: F401

PANEL = "document.getElementById('eren-panel').click()"
CODE = "Here it is.\n\n```python\ndef add(a, b):\n    return a + b\n\nprint(add(2, 3))\n```\nIt adds <b>two</b> numbers."


def test_the_panel_shows_how_eren_is_and_opens_the_dock(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "record")
    assert "EREN" in tab.text("eren-panel") and "AI assistant" in tab.text("eren-panel") and tab.text("eren-state") == "Online"
    assert tab.run("document.querySelector('#eren-panel use').getAttribute('href') === '#k-mark' && !!document.getElementById('k-mark')")  # the K, not a face
    site.messages.on_status(FacadeStatus(FacadeState.PROCESSING, 0, 1))
    tab.until("document.getElementById('eren-state').textContent === 'Working'")
    site.messages.on_status(FacadeStatus(FacadeState.IDLE))
    tab.until("document.getElementById('eren-state').textContent === 'Online'")
    tab.run(PANEL)
    assert tab.run(MODE) and tab.run("document.activeElement.id") == "text" and tab.run("document.getElementById('eren-panel').getAttribute('aria-expanded')") == "true"
    tab.run(PANEL)
    assert not tab.run(MODE) and seen(tab, "#missions h2")
    site.messages.on_status(FacadeStatus(FacadeState.STOPPED))
    tab.until("document.getElementById('eren-state').textContent === 'Offline'")


@pytest.mark.parametrize("width, height", SIZES)
def test_the_dock_leaves_every_workspace_as_it_is(tab, width, height):  # noqa: F811
    size(tab, width, height)
    for name in PLACES[1:]:
        way(tab, name)
        before = tab.run("JSON.stringify(document.getElementById('stage').getBoundingClientRect())")
        assert seen(tab, "#eren-panel"), name
        tab.run(PANEL)
        assert tab.run(MODE) and seen(tab, "#text") and seen(tab, "#back"), name
        dock = boxes(tab, "#conversation")[0]
        assert dock["left"] >= 0 and dock["right"] <= width + 1 and dock["bottom"] <= height
        assert tab.run("(e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('conversation'))"), name
        if width > 720 and not (name == "learn" and width > 1240):  # the galaxy has the whole width without the dock
            assert tab.run("JSON.stringify(document.getElementById('stage').getBoundingClientRect())") == before, name
        assert (tab.run("getComputedStyle(document.getElementById('stage')).visibility") == "visible") == (width > 720)
        tab.run("document.getElementById('back').click()")
        assert not tab.run(MODE)


def test_every_sentence_that_the_dock_offers_is_understood(tab, site):  # noqa: F811
    from eren.conversation import experience, flashcards, home, notes, programs, projects
    from eren.core.web_steps import judge
    from shared.storage.quick import FIRST
    size(tab, 1920, 1080)
    seen_ones = [words for name in PLACES[1:] for words in FIRST[name]]  # EREN offers them as options (IX-1)
    assert len(seen_ones) >= 12
    assert all(judge(words) in ("yes", "last") or experience.understand(words) is not None or programs.understand(words) is not None or home.plan_wish(words) is not None or projects.understand(words) is not None or notes.understand(words) is not None or flashcards.understand(words) is not None for words in seen_ones), seen_ones
    way(tab, "develop")
    tab.run(PANEL)
    site.eren.offer("Run it")
    tab.until("document.querySelectorAll('#choices button').length === 1")
    tab.run("document.querySelector('#choices button').click()")
    assert until(lambda: site.eren.requests == ["Run it"])


def test_code_that_was_asked_for_in_develop_goes_into_the_editor(tab, work, site, tmp_path):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "develop")
    tab.run(PANEL)
    tab.write("write code for a calculator")
    tab.until("document.getElementById('text').value === ''")
    site.messages.on_result(result(1, CODE))
    tab.until("document.querySelector('#open-files [data-now]')?.innerText.trim() === 'calculator'")
    made = tmp_path / "work" / "Development" / "EREN programs" / "calculator" / "main.py"
    assert made.read_text() == "def add(a, b):\n    return a + b\n\nprint(add(2, 3))\n" and tab.text("project-now") == "EREN programs"
    said = tab.text("talk")
    assert "4 lines of Python" in said and "calculator\\main.py" in said and "def add" not in said and "<b>two</b>" in said  # words stay words
    assert site.runs.state().what == "" and not site.runs.running  # nothing is started by itself
    assert tab.run(MODE)


def test_elsewhere_the_code_waits_for_a_click(tab, work, site, tmp_path):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "learn")
    tab.run(PANEL)
    tab.write("write a python calculator")
    tab.until("document.getElementById('text').value === ''")
    site.messages.on_result(result(1, CODE))
    tab.until("document.querySelectorAll('#talk .code button').length === 1")
    time.sleep(0.4)
    assert not (tmp_path / "work" / "Development").exists() and places(tab)[0] == ["learn"]
    tab.run("document.querySelector('#talk .code button').click()")
    tab.until("document.body.dataset.place === 'develop' && document.querySelector('#open-files [data-now]')?.innerText.trim() === 'calculator'")


def test_old_answers_and_single_commands_put_nothing_anywhere(tab, work, site, tmp_path):  # noqa: F811
    way(tab, "develop")
    tab.run(PANEL)
    site.messages.on_result(result(1, CODE))  # it was not asked for on this page
    site.messages.on_result(result(2, "Type this:\n```\npip list\n```\nThat is all."))
    tab.until("document.querySelectorAll('#talk li').length === 2")
    time.sleep(0.4)
    assert not (tmp_path / "work" / "Development").exists() and "pip list" in tab.text("talk")
    assert json.loads(tab.run("JSON.stringify(document.querySelectorAll('#talk .code').length)")) == 1
