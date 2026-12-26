"""Web E1: the cards of what EREN has learned, over the local server and on the page. All data is invented."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from tests.webui.test_galaxy import choose
from tests.webui.test_page import SIZES, brave, learn, result, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import place  # noqa: F401 - the fixture

FOREIGN = '<img src=x onerror="document.title=1">'
LIST = "[...document.querySelectorAll('#learned-list b')].map(e => e.textContent)"
TOTALS = "[...document.querySelectorAll('#learned-totals dd')].map(e => e.textContent)"
CLICK = "document.getElementById('{}').click()"


def card(number: int, said: str, does: str = "open brave", state: str = "verified", **more) -> dict:
    label = {"verified": "Verified", "unverified": "Not verified", "outdated": "Outdated", "rejected": "Rejected"}.get(state, state)
    return {"number": number, "kind": "words", "workflow": " and " in does, "category": "Your words", "state": state, "label": label, "title": f'"{said}"',
            "front": f'What do I do when you say "{said}"?', "rows": [["Problem", "I did not understand these words."], ["Solution", does], ["Program", "Brave"], ["Result", "Worked 1 of 1 time."]],
            "fields": {"problem": said, "cause": "", "solution": does, "category": "Your words"}, "changed": 1_790_000_000.0,
            "history": [[1_790_000_000.0, "Worked: I saw that it worked"], [1_789_000_000.0, "Learned"]], **more}


def problem(number: int, said: str, solution: str, category: str, state: str = "unverified", **more) -> dict:
    return card(number, said, solution, state, kind="problem", workflow=False, category=category, title=said, front=said,
                fields={"problem": said, "cause": "", "solution": solution, "category": category}, **more)


CARDS = (card(3, "work time", "open brave and open notepad"), problem(2, "Lumen makes no captions", "transcribe first\nadd captions", "Video editing"), card(1, "browser", "open brave"))


@pytest.fixture
def cards(learn, site):  # noqa: F811
    site.eren.learn(*CARDS)
    learn.run(CLICK.format("tab-flashcards"))
    learn.until(LIST + ".length === 3")
    return learn


def test_it_needs_the_key_and_the_right_content(place):  # noqa: F811
    for what in ("show", "delete 1", "worked 1", 'add {"problem": "a", "solution": "b"}'):
        assert place.post("/api/experience", {"do": what})[0] == 401
    place.signed_in()
    place.eren.learn(*CARDS)
    for content in ({"do": ""}, {"do": "learn 1"}, {"do": 1}, {}, {"do": "show", "more": 1}):  # everything else is judged in the core
        assert place.post("/api/experience", content)[0] == 400, content
    assert not hasattr(place.eren, "changes")
    assert len(json.loads(place.post("/api/experience", {"do": "show"})[2])["cards"]) == 3
    after = json.loads(place.post("/api/experience", {"do": "delete 2"})[2])
    assert len(after["cards"]) == 2 and after["told"] and place.eren.changes == ["delete 2"]


def test_a_waiting_page_hears_of_a_new_card(place):  # noqa: F811
    place.signed_in()
    before = place.updates()
    place.eren.learn(*CARDS)
    after = place.updates(before["latest"])
    assert after["experience"] == before["experience"] + 1 and after["events"] == []


def test_the_example_goes_with_the_first_card_and_comes_back_after_the_last(learn, site):  # noqa: F811
    learn.run(CLICK.format("tab-flashcards"))
    assert seen(learn, "#example") and not seen(learn, "#learned")
    site.eren.learn(CARDS[0])
    learn.until("document.getElementById('experience').getClientRects().length > 0")
    assert not seen(learn, "#example") and learn.run(TOTALS) == ["1", "1", "1", "0"]
    numbers = "[...document.querySelectorAll('#learned-numbers dd')].map(e => e.textContent)"
    assert learn.run(numbers) == ["1", "None yet"]
    site.eren.learn()
    learn.until("document.getElementById('experience').hidden")
    assert seen(learn, "#example") and learn.run(numbers) == ["None yet", "None yet"]


def test_the_card_turns_and_shows_its_history(cards):
    assert cards.text("lesson-title") == '"work time"' and cards.text("lesson-state") == "Verified"
    assert seen(cards, "#lesson-front") and not seen(cards, "#lesson-rows")
    cards.run(CLICK.format("lesson-flip"))
    assert "open brave and open notepad" in cards.text("lesson-rows") and not seen(cards, "#lesson-front")
    assert cards.run("[...document.querySelectorAll('#lesson-history span')].map(e => e.textContent)") == ["Worked: I saw that it worked", "Learned"]
    cards.run("document.querySelectorAll('#learned-list button')[1].click()")
    assert cards.text("lesson-title") == "Lumen makes no captions" and cards.text("lesson-state") == "Not verified" and seen(cards, "#lesson-front")


def test_search_and_filter(cards):
    find = "(e => {{ e.value = '{}'; e.dispatchEvent(new Event('{}')); }})(document.getElementById('{}'))"
    everything = ['"work time"', "Lumen makes no captions", '"browser"']
    for words, found in (("NOTEPAD", ['"work time"']), ("transcribe", ["Lumen makes no captions"]), ("zebra", []), ("", everything)):
        cards.run(find.format(words, "input", "learned-find"))
        assert cards.run(LIST) == found and seen(cards, "#learned-none") is (not found)
    names = "[...document.querySelectorAll('#learned-category option')].map(e => e.textContent)"
    assert cards.run(names) == ["All categories", "Windows, empty", "Files, empty", "Sound, empty", "Video editing (1)", "Blender, empty", "Development, empty", "Your words (2)", "Other, empty"]
    for value, where, found in (("unverified", "learned-state", everything[1:2]), ("", "learned-state", everything), ("Your words", "learned-category", everything[::2]), ("Sound", "learned-category", [])):
        cards.run(find.format(value, "change", where))
        assert cards.run(LIST) == found
    assert cards.run(TOTALS) == ["3", "2", "1", "1"]  # of all cards, whatever is chosen


def test_deleting_asks_once(cards, site):  # noqa: F811
    cards.run(CLICK.format("lesson-delete"))
    assert seen(cards, "#lesson-yes") and not seen(cards, "#lesson-correct") and cards.run("document.activeElement.id") == "lesson-no"
    cards.run(CLICK.format("lesson-no"))
    assert not hasattr(site.eren, "changes") and seen(cards, "#lesson-delete") and not seen(cards, "#lesson-worked")
    cards.run(CLICK.format("lesson-delete"))
    site.eren.learn(*CARDS)  # news from elsewhere does not end the question
    cards.run("new Promise(done => setTimeout(done, 300))")
    assert seen(cards, "#lesson-yes") and not seen(cards, "#lesson-delete")
    cards.run("document.querySelectorAll('#learned-list button')[2].click()")  # another card: the question is over
    assert not seen(cards, "#lesson-yes")
    cards.run(CLICK.format("lesson-delete"))
    cards.run(CLICK.format("lesson-yes"))
    cards.until(LIST + ".length === 2")
    assert site.eren.changes == ["delete 1"]
    cards.until("document.getElementById('lesson-told').textContent === 'The card was deleted.'")


SEND = "document.querySelector('#lesson-form [type=submit]').click()"
FILL = "document.getElementById('lesson-{}').value = {}"


def test_correcting_the_users_words(cards, site):  # noqa: F811
    cards.run(CLICK.format("lesson-correct"))
    assert cards.run("document.getElementById('lesson-solution').value") == "open brave and open notepad" and cards.run("document.activeElement.id") == "lesson-solution"
    assert not seen(cards, "#lesson-problem") and not seen(cards, "#lesson-category") and not seen(cards, "[for=lesson-cause]")
    cards.run(CLICK.format("lesson-cancel"))
    assert not seen(cards, "#lesson-form")
    site.eren.refuses_card = "I can learn only commands that I have."
    cards.run(CLICK.format("lesson-correct"))
    cards.run(FILL.format("solution", "' mute '") + ";" + SEND)
    cards.until("document.getElementById('lesson-told').textContent.startsWith('I can learn only')")
    site.eren.learn(*CARDS)  # news from elsewhere does not touch what is being written
    cards.run("new Promise(done => setTimeout(done, 300))")
    assert cards.run("document.getElementById('lesson-solution').value") == " mute " and seen(cards, "#lesson-form")
    site.eren.refuses_card = ""
    cards.run(SEND)
    cards.until("document.getElementById('lesson-told').textContent.startsWith('Saved.')")
    assert site.eren.changes == ['correct 3 {"solution":"mute"}'] * 2 and not seen(cards, "#lesson-form")


def test_correcting_and_judging_a_problem(cards, site):  # noqa: F811
    cards.run("document.querySelectorAll('#learned-list button')[1].click()")
    for name in ("worked", "failed", "outdated", "rejected"):
        assert seen(cards, f"#lesson-{name}")
        cards.run(CLICK.format(f"lesson-{name}"))
        assert until(lambda: getattr(site.eren, "changes", [""])[-1] == f"{name} 2")  # noqa: B023
    cards.run(CLICK.format("lesson-correct"))
    assert cards.run("['problem', 'cause', 'solution', 'category'].map(name => document.getElementById('lesson-' + name).value)") == [
        "Lumen makes no captions", "", "transcribe first\nadd captions", "Video editing"]
    cards.run(FILL.format("cause", "'no transcript'") + ";" + SEND)
    cards.until("document.getElementById('lesson-told').textContent.startsWith('Saved.')")
    assert site.eren.changes[-1] == ('correct 2 {"problem":"Lumen makes no captions","cause":"no transcript","solution":"transcribe first\\nadd captions","category":"Video editing"}')


def test_looking_further_goes_on_in_the_conversation(cards, site):  # noqa: F811
    assert not seen(cards, "#lesson-further")  # the user's own words
    cards.run("document.getElementById('text').value = 'a begun text'")
    cards.run("document.querySelectorAll('#learned-list button')[1].click()")
    cards.run(CLICK.format("lesson-further"))
    assert until(lambda: site.eren.requests == ["look further with card 2"])
    assert cards.run("document.getElementById('lines').getClientRects().length") > 0 and cards.run("document.getElementById('text').value") == "a begun text"


@pytest.mark.parametrize("some", [True, False])
def test_a_card_can_be_added(learn, site, some):  # noqa: F811
    site.eren.learn(*(CARDS if some else ()))
    learn.run(CLICK.format("tab-flashcards"))
    learn.until(f"{LIST}.length === {3 if some else 0} && document.getElementById('experience').hidden === {json.dumps(not some)}")
    add = "[...document.querySelectorAll('.add-card')].find(e => e.getClientRects().length).click()"
    learn.run(add)
    assert learn.text("lesson-title") == "New card" and learn.run("document.activeElement.id") == "lesson-problem" and not seen(learn, "#lesson-ways")
    learn.run(CLICK.format("lesson-cancel"))
    assert seen(learn, "#example") is not some and not seen(learn, "#lesson-form")
    learn.run(add)
    site.eren.learn(*CARDS)  # news does not disturb the writing
    learn.run("new Promise(done => setTimeout(done, 300))")
    assert learn.text("lesson-title") == "New card"
    learn.run(FILL.format("problem", "'No sound'") + ";" + FILL.format("solution", "'choose the device'") + ";" + SEND)
    learn.until("document.getElementById('lesson-told').textContent.startsWith('I have kept')")
    assert site.eren.changes == ['add {"problem":"No sound","cause":"","solution":"choose the device","category":""}'] and seen(learn, "#lesson-card")


def test_a_card_comes_before_the_answer_in_the_conversation(tab, site):  # noqa: F811
    tab.write("lumen makes no captions")
    assert until(lambda: site.eren.requests == ["lumen makes no captions"])
    site.messages.on_result(replace(result(1, "I know a similar problem"), kind="card"))
    tab.until("document.querySelectorAll('#talk li.card').length === 1")
    assert tab.run("document.querySelector('#talk li.card b').textContent") == "EREN's experience"
    site.messages.on_result(result(1, "the answer"))
    tab.until("document.querySelectorAll('#talk li').length === 3")
    assert tab.run("[...document.querySelectorAll('#talk li')].map(e => e.className)") == ["message", "answer card", "answer"]


def test_the_star_and_eren_lead_to_the_cards(learn, site):  # noqa: F811
    site.eren.learn(*CARDS)
    learn.until(LIST + ".length === 3")
    choose(learn, "EREN experience")
    assert seen(learn, "#learned") and not seen(learn, "#folder")
    learn.run(CLICK.format("tab-galaxy"))
    learn.until("document.getElementById('galaxy-about').textContent.includes('3 cards.')")
    assert learn.run("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'EREN experience').dataset.count") == "3"
    way(learn, "home")
    site.eren.show_place("EREN experience")
    learn.until("document.getElementById('learned').getClientRects().length > 0")


def test_foreign_words_stay_words(learn, site):  # noqa: F811
    learn.run(CLICK.format("tab-flashcards"))
    site.eren.learn(card(1, FOREIGN, FOREIGN, FOREIGN, rows=[[FOREIGN, FOREIGN]], label=FOREIGN, category=FOREIGN, history=[[1.0, FOREIGN]]))
    learn.until(LIST + ".length === 1")
    learn.run(CLICK.format("lesson-flip"))
    assert learn.run("document.querySelectorAll('#experience img').length") == 0 and learn.run("document.title") != "1"
    assert learn.text("lesson-state") == FOREIGN


@pytest.mark.parametrize("width, height", SIZES)
def test_everything_can_be_reached_in_every_window(learn, site, width, height):  # noqa: F811
    size(learn, width, height)
    long = "a long line of words " * 14
    site.eren.learn(*(problem(at, f"{long[:290]}{at}", long[:290], "Video editing", rows=[["Problem", long], ["Cause", long], ["Solution", long], ["Result", "Not tried yet."]],
                              history=[[1_790_000_000.0, "Worked"]] * 20) for at in range(1, 41)))
    learn.run(CLICK.format("tab-flashcards"))
    learn.until(LIST + ".length === 40")
    if width <= 1240:
        learn.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    assert seen(learn, "#learned-find") and seen(learn, "#learned-state")
    learn.run("document.querySelectorAll('#learned-list button')[1].click()")
    small = width <= 900
    assert seen(learn, "#lesson-back") is small and seen(learn, "#learned") is not small
    learn.run(CLICK.format("lesson-flip"))
    inside = "(id => (r => r.top >= 0 && r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && r.height > 0)(document.getElementById(id).getBoundingClientRect()))('{}')"
    cut = "(e => { const box = document.getElementById('lesson').getBoundingClientRect(), r = e.getBoundingClientRect(); return r.bottom > box.bottom + 1 || r.right > box.right + 1; })"
    for name in ("lesson-card", "lesson-flip", "lesson-further", "lesson-worked", "lesson-correct", "lesson-delete", "lesson-rejected"):
        assert learn.run(inside.format(name)), name
        assert not learn.run(f"{cut}(document.getElementById('{name}'))"), name
    assert learn.run("document.getElementById('lesson-card').clientHeight") > 40
    if height > 620:
        assert seen(learn, "#lesson-history li") and learn.run("document.getElementById('lesson-history').clientHeight") > 40
    learn.run(CLICK.format("lesson-correct"))
    for name in ("lesson-problem", "lesson-cause", "lesson-solution", "lesson-category", "lesson-cancel"):
        learn.run(f"document.getElementById('{name}').scrollIntoView({{block: 'nearest'}})")
        assert learn.run(inside.format(name)) and not learn.run(f"{cut}(document.getElementById('{name}'))"), name
    assert learn.run("['experience', 'learned', 'learned-list', 'learned-totals', 'lesson', 'lesson-card', 'lesson-form'].every(id => (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById(id)))")
    assert learn.run("document.getElementById('stage').scrollHeight <= document.getElementById('stage').clientHeight + 1")
    if small:
        learn.run(CLICK.format("lesson-back"))
        assert seen(learn, "#learned") and not seen(learn, "#lesson")
