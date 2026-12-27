"""Web PR-1 to PR-6 on the page: the Projects workspace shows real projects, and every button does what it says."""

from __future__ import annotations

import re
import time

import pytest

from eren.core.contracts import FacadeStatus
from tests.webui.test_galaxy import line, shelf
from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401

SIZE = {"code": 2048, "videos": 0, "images": 512, "other": 0, "total": 2560, "complete": True}


def card(number: int, name: str, **more) -> dict:
    return {"number": number, "name": name, "state": "in progress", "kind": "Code", "star": False, "used": 1.0, "done": 1, "steps": 3, "size": SIZE, **more}


VIEW = {"projects": [card(2, "Zebra <b>film</b>", kind="Video", star=True), card(1, "Garden", state="completed", steps=0, done=0), card(3, "Later", state="on hold", steps=0, done=0)], "present": 2, "month": 2,
        "events": [{"at": 1790000000.0, "text": "Step done: Make <i>it</i>", "project": "Zebra <b>film</b>", "number": 2}], "told": "",
        "chosen": {"number": 2, "goal": "g", "made": 1790000000.0, "places": 1, "programs": [{"name": "zebra game", "there": True}],
                   "steps": [{"what": "Make <i>it</i>", "where": "develop", "state": "done"}, {"what": "Record it", "where": "record", "state": "open"}, {"what": "Buy a mic", "where": "outside", "state": "skipped"}],
                   "files": [{"key": 21, "name": "red.png", "kind": "Images", "place": "E workspace"}, {"key": 0, "name": "gone.mp4", "kind": "Videos", "place": "E workspace"}]}}


class Own:
    def __init__(self, eren) -> None:
        self.eren, self.now, self.did = eren, dict(VIEW), []

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        return self.now

    def tell(self, **more) -> None:
        self.now = {**self.now, **more}
        self.eren.projects_number = getattr(self.eren, "projects_number", 0) + 1
        for observer in list(self.eren.observers):
            observer.on_status(FacadeStatus(self.eren.state))


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "projects")
    one = site.eren.own_projects = Own(site.eren)
    one.tell()
    tab.until("document.querySelectorAll('#project-cards button').length === 3")
    return one


def click(tab, selector: str) -> None:  # noqa: F811
    tab.run(f"document.querySelector({selector!r}).click()")


def last(own: Own, what: str) -> bool:
    return until(lambda: own.did[-1] == what)


def test_without_a_project_nothing_is_invented(tab):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "projects")
    text = tab.text("place-projects") + tab.text("missions-projects")
    assert not re.search(r"[0-9]", text) and "Coming soon" not in text and "None yet" in text and "Not measured" in text and "No plan yet." in text
    assert tab.run("[...document.querySelectorAll('#project-ways button')].every(e => e.disabled)") and not seen(tab, "#show-assets")
    assert tab.run("document.querySelector('#missions header .soon').hidden")


def test_everything_that_is_known_is_shown_as_text(tab, own):  # noqa: F811
    assert [tab.text(name) for name in ("projects-total", "projects-active", "projects-done", "projects-size", "projects-month")] == ["3", "1", "1", "7.5 KB", "2"]
    assert "Zebra <b>film</b>" in tab.text("project-cards") and "1 of 3 steps" in tab.text("project-cards") and "Make <i>it</i>" in tab.text("project-events")
    assert tab.run("[...document.querySelectorAll('#project-plan li')].map(e => [e.dataset.state, e.querySelector('input').checked, e.querySelector('button')?.textContent || ''])") == [
        ["done", True, "Develop"], ["open", False, "Record"], ["skipped", False, ""]]
    assert [tab.text(name) for name in ("project-kind", "project-size", "project-state", "project-steps", "assets-programs", "assets-videos", "assets-images", "assets-other")] == [
        "Video", "2.5 KB", "In progress", "1 of 3 done", "1", "1", "1", "None yet"]
    assert tab.text("project-stars") == "Zebra <b>film</b>"


def test_the_buttons_say_what_they_do(tab, own):  # noqa: F811
    click(tab, "#project-cards li:nth-child(2) button")
    assert last(own, "use 1")
    tab.run("document.querySelectorAll('#project-plan input')[1].click()")
    assert last(own, "step 2 2 done")
    tab.run("document.querySelectorAll('#project-plan input')[0].click()")
    assert last(own, "step 2 1 open")
    for word, said in (("develop", "develop 2"), ("folder", "folder 2"), ("done", "done 2"), ("hold", "hold 2"), ("star", "unstar 2")):
        click(tab, f"#project-ways [data-do={word}]")
        assert last(own, said)
    click(tab, "#project-plan li:nth-child(2) button")
    tab.until("document.body.dataset.place === 'record'")


def test_removing_needs_a_second_press_and_says_what_stays(tab, own):  # noqa: F811
    click(tab, "#project-ways [data-do=remove]")
    time.sleep(0.3)
    assert "remove 2" not in own.did and "Your files and programs stay." in tab.text("project-told")
    click(tab, "#project-ways [data-do=star]")  # something else: it is no longer sure
    assert last(own, "unstar 2")
    tab.until("document.querySelector('#project-ways [data-do=remove]').textContent === 'Remove from list'")
    click(tab, "#project-ways [data-do=remove]")
    click(tab, "#project-ways [data-do=remove]")
    assert last(own, "remove 2")


def test_a_name_for_a_new_project_and_another_one(tab, own):  # noqa: F811
    for button, value, said in (("#begin-project", "", "new  Bird   film ".replace("  ", " ").strip()), ("#project-ways [data-do=rename]", "Zebra <b>film</b>", "rename 2 Bird film")):
        click(tab, button)
        assert tab.run("document.getElementById('name-project').open") and tab.run("document.getElementById('project-words').value") == value
        tab.run("document.getElementById('project-words').value = ' Bird   film '")
        click(tab, "#project-form button")
        assert until(lambda: re.sub(r"\s+", " ", own.did[-1]) == re.sub(r"\s+", " ", said)), own.did
        assert not tab.run("document.getElementById('name-project').open")


def test_a_lost_answer_does_not_leave_the_page_empty(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    own = Own(site.eren)
    site.eren.own_projects = lambda what: (_ for _ in ()).throw(RuntimeError("lost"))
    own.tell()
    time.sleep(0.3)
    site.eren.own_projects = own
    way(tab, "projects")
    tab.until("document.querySelectorAll('#project-cards button').length === 3")


def test_the_filters(tab, own):  # noqa: F811
    shown = "[...document.querySelectorAll('#project-cards b')].map(e => e.textContent)"
    click(tab, "#project-filters [data-filter='on hold']")
    assert tab.run(shown) == ["Later"] and tab.text("projects-shown") == "Only: on hold"
    click(tab, "#project-filters [data-filter=planning]")
    assert tab.run(shown) == [] and tab.text("projects-shown") == "None is planning"
    click(tab, "#project-filters [data-filter=all]")
    assert len(tab.run(shown)) == 3


def test_what_belongs_to_it_is_opened_and_taken_out(tab, own, site):  # noqa: F811
    click(tab, "#show-assets")
    assert tab.run("[...document.querySelectorAll('#asset-list li')].map(e => e.innerText.split('\\n').map(s => s.trim()).filter(Boolean).join(', '))") == [
        "zebra game, Program", "red.png, E workspace, Open, Take out", "gone.mp4, Not there now, Take out"]
    site.eren.asks = "Invented"
    click(tab, "#asset-list [data-at=open0]")
    tab.until("document.getElementById('asset-told').textContent === 'Open it with Invented?'")
    own.tell(month=9)  # the list is renewed meanwhile, and the question stays
    tab.until("document.getElementById('projects-month').textContent === '9'")
    assert seen(tab, "#asset-yes") and tab.run("document.activeElement.id") == "asset-yes" and site.eren.items == [(21, False)]
    click(tab, "#asset-no")
    assert tab.text("asset-told") == "Not opened." and not seen(tab, "#asset-yes") and site.eren.items == [(21, False)]
    click(tab, "#asset-list [data-at=open0]")
    tab.until("!document.getElementById('asset-yes').hidden")
    click(tab, "#asset-yes")
    assert until(lambda: site.eren.items[-1] == (21, True))
    tab.until("document.getElementById('asset-told').textContent === 'The file is open in Invented now.'")
    assert not seen(tab, "#asset-back")
    own.now = {**VIEW, "out": True, "told": "\"gone.mp4\" is taken out."}
    click(tab, "#asset-list [data-at=out1]")
    assert last(own, "unlink 2 1")
    tab.until("!document.getElementById('asset-back').hidden")
    assert "taken out" in tab.text("asset-told")
    own.now = {**VIEW, "out": False, "told": "It is there again."}
    click(tab, "#asset-back")
    assert last(own, "back 2")
    tab.until("document.getElementById('asset-back').hidden")


def test_a_file_of_the_galaxy_is_added_with_a_button(tab, own, site):  # noqa: F811
    site.eren.incomplete = False
    site.eren.shelves = {"Images": shelf(["Images"], line(21, "red.png"), line(22, "blue.png"))}
    way(tab, "learn")
    tab.run("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'Images').click()")
    tab.until("document.querySelectorAll('#folder-items .about').length === 2")
    tab.run("document.querySelectorAll('#folder-items .about')[1].click()")
    assert seen(tab, "#about-project") and "Zebra <b>film</b>" in tab.run("document.getElementById('about-project').title")
    own.now = {**VIEW, "told": "I have added it."}
    click(tab, "#about-project")
    assert last(own, "link 2 22")
    tab.until("document.getElementById('folder-hint').textContent === 'I have added it.'")
    own.tell(present=0, chosen=None)
    tab.until("document.getElementById('project-name').textContent === 'None yet'")
    tab.run("document.querySelectorAll('#folder-items .about')[0].click()")
    assert not seen(tab, "#about-project")


def test_eren_can_open_the_list_of_what_belongs_to_it(tab, own, site):  # noqa: F811
    way(tab, "home")
    for _ in range(2):  # also if it is open already
        site.eren.go_to("projects/files")
        tab.until("document.body.dataset.place === 'projects' && document.getElementById('project-assets').open")
    assert "red.png" in tab.text("asset-list")


def test_the_keyboard_stays_where_it_is_when_the_list_is_renewed(tab, own):  # noqa: F811
    tab.run("document.querySelectorAll('#project-plan input')[1].focus()")
    own.tell(month=5)
    tab.until("document.getElementById('projects-month').textContent === '5'")
    assert tab.run("document.activeElement.dataset.at") == "box1"


def test_a_plan_begins_in_the_conversation(tab, own):  # noqa: F811
    click(tab, "#plan-project")
    assert tab.run("[document.activeElement.id, document.activeElement.value]") == ["text", "Make a plan: "]
    click(tab, "#file-project")
    tab.until("document.body.dataset.place === 'learn'")


def test_what_eren_says_is_shown_and_no_answer_too(tab, own, site):  # noqa: F811
    own.now = {**VIEW, "told": "It has <b>no</b> folder."}
    click(tab, "#project-ways [data-do=folder]")
    tab.until("document.getElementById('project-told').textContent === 'It has <b>no</b> folder.'")
    site.eren.own_projects = lambda what: (_ for _ in ()).throw(ValueError)
    click(tab, "#project-ways [data-do=hold]")
    tab.until("document.getElementById('project-told').textContent.startsWith('KYRON did not answer.')")


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    many = [card(n, f"A rather long name of a project with the number {n}") for n in range(1, 31)]
    steps = [{"what": "A long step that needs more than one line in a narrow panel of the page " * 2, "where": "develop", "state": "open"}] * 6
    events = [{"at": 1790000000.0, "text": "Step done: something long " * 4, "project": "A rather long name", "number": 1}] * 40
    own.tell(projects=many, events=events, chosen={**VIEW["chosen"], "steps": steps}, present=2)
    tab.until("document.querySelectorAll('#project-cards button').length === 30")
    size(tab, width, height)
    time.sleep(0.2)
    assert tab.run("document.documentElement.scrollWidth <= innerWidth")
    wide = tab.run("[...document.querySelectorAll('#place-projects .row > section, #place-projects .fact')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.innerText.slice(0, 30))")
    assert wide == []
    assert tab.run("['project-cards', 'project-plan'].every(id => document.getElementById(id).getClientRects().length > 0)")
    assert tab.run("(e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-projects'))")
