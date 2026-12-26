"""Web E1: the cards of what EREN has learned, over the local server and on the page. All data is invented."""

from __future__ import annotations

import json

import pytest

from tests.webui.test_galaxy import choose
from tests.webui.test_page import SIZES, brave, learn, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import place  # noqa: F401 - the fixture

FOREIGN = '<img src=x onerror="document.title=1">'
LIST = "[...document.querySelectorAll('#learned-list b')].map(e => e.textContent)"
CLICK = "document.getElementById('{}').click()"


def card(number: int, said: str, does: str = "open brave", state: str = "verified", **more) -> dict:
    return {"number": number, "kind": "words", "state": state, "title": f'"{said}"', "front": f'What do I do when you say "{said}"?',
            "rows": [["Problem", "I did not understand these words."], ["Solution", does], ["Application", "Brave"], ["Helped", "Once"]],
            "edit": does, "changed": 1_790_000_000.0, "history": [[1_790_000_000.0, "Worked"], [1_789_000_000.0, "Learned"]], **more}


CARDS = (card(3, "work time", "open brave and open notepad"), card(2, "quiet please", "mute", "unverified"), card(1, "browser", "open brave"))


@pytest.fixture
def cards(learn, site):  # noqa: F811
    site.eren.learn(*CARDS)
    learn.run(CLICK.format("tab-flashcards"))
    learn.until(LIST + ".length === 3")
    return learn


def test_it_needs_the_key_and_the_right_content(place):  # noqa: F811
    for what in ("show", "delete 1", "correct 1 mute"):
        assert place.post("/api/experience", {"do": what})[0] == 401
    place.signed_in()
    place.eren.learn(*CARDS)
    for content in ({"do": ""}, {"do": "delete"}, {"do": "delete 0"}, {"do": "delete x"}, {"do": "delete 1 2"}, {"do": "correct 1"}, {"do": "correct x mute"}, {"do": "learn a b"},
                    {"do": "correct 1 " + "x" * 301}, {"do": 1}, {}, {"do": "show", "more": 1}):
        assert place.post("/api/experience", content)[0] == 400, content
    assert not hasattr(place.eren, "deleted") and not hasattr(place.eren, "corrected")
    assert len(json.loads(place.post("/api/experience", {"do": "show"})[2])["cards"]) == 3
    assert json.loads(place.post("/api/experience", {"do": "correct 2 open brave and mute"})[2])["told"].startswith("Saved.")
    after = json.loads(place.post("/api/experience", {"do": "delete 2"})[2])
    assert len(after["cards"]) == 2 and after["told"] and place.eren.deleted == [2] and place.eren.corrected == [(2, "open brave and mute")]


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
    assert not seen(learn, "#example") and learn.text("learned-count") == "1 card"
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
    assert cards.run("[...document.querySelectorAll('#lesson-history span')].map(e => e.textContent)") == ["Worked", "Learned"]
    cards.run("document.querySelectorAll('#learned-list button')[1].click()")
    assert cards.text("lesson-title") == '"quiet please"' and cards.text("lesson-state") == "Not verified" and seen(cards, "#lesson-front")


def test_search_and_filter(cards):
    find = "(e => {{ e.value = '{}'; e.dispatchEvent(new Event('{}')); }})(document.getElementById('{}'))"
    for words, found in (("NOTEPAD", ['"work time"']), ("please", ['"quiet please"']), ("zebra", []), ("", ['"work time"', '"quiet please"', '"browser"'])):
        cards.run(find.format(words, "input", "learned-find"))
        assert cards.run(LIST) == found and seen(cards, "#learned-none") is (not found)
    cards.run(find.format("unverified", "change", "learned-state"))
    assert cards.run(LIST) == ['"quiet please"']


def test_deleting_asks_once(cards, site):  # noqa: F811
    cards.run(CLICK.format("lesson-delete"))
    assert seen(cards, "#lesson-yes") and not seen(cards, "#lesson-correct") and cards.run("document.activeElement.id") == "lesson-no"
    cards.run(CLICK.format("lesson-no"))
    assert not hasattr(site.eren, "deleted") and seen(cards, "#lesson-delete")
    cards.run(CLICK.format("lesson-delete"))
    cards.run("document.querySelectorAll('#learned-list button')[2].click()")  # another card: the question is over
    assert not seen(cards, "#lesson-yes")
    cards.run(CLICK.format("lesson-delete"))
    cards.run(CLICK.format("lesson-yes"))
    cards.until(LIST + ".length === 2")
    assert site.eren.deleted == [1]
    cards.until("document.getElementById('lesson-told').textContent === 'The card was deleted.'")


def test_correcting(cards, site):  # noqa: F811
    cards.run(CLICK.format("lesson-correct"))
    assert cards.run("document.getElementById('lesson-does').value") == "open brave and open notepad" and cards.run("document.activeElement.id") == "lesson-does"
    cards.run(CLICK.format("lesson-cancel"))
    assert not seen(cards, "#lesson-form")
    site.eren.refuses_card = "I can learn only commands that I have."
    cards.run(CLICK.format("lesson-correct"))
    send = "document.getElementById('lesson-does').value = ' mute '; document.querySelector('#lesson-form [type=submit]').click()"
    cards.run(send)
    cards.until("document.getElementById('lesson-told').textContent.startsWith('I can learn only')")
    assert seen(cards, "#lesson-form") and cards.run("document.getElementById('lesson-does').value") == " mute "
    site.eren.learn(*CARDS)  # news from elsewhere does not touch what is being written
    cards.run("new Promise(done => setTimeout(done, 300))")
    assert cards.run("document.getElementById('lesson-does').value") == " mute " and seen(cards, "#lesson-form")
    site.eren.refuses_card = ""
    cards.run(send)
    cards.until("document.getElementById('lesson-told').textContent.startsWith('Saved.')")
    assert site.eren.corrected == [(3, "mute")] * 2 and not seen(cards, "#lesson-form")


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
    site.eren.learn(card(1, FOREIGN, FOREIGN, FOREIGN, rows=[[FOREIGN, FOREIGN]], history=[[1.0, FOREIGN]]))
    learn.until(LIST + ".length === 1")
    learn.run(CLICK.format("lesson-flip"))
    assert learn.run("document.querySelectorAll('#experience img').length") == 0 and learn.run("document.title") != "1"
    assert learn.text("lesson-state") == "Not verified"


@pytest.mark.parametrize("width, height", SIZES)
def test_everything_can_be_reached_in_every_window(learn, site, width, height):  # noqa: F811
    size(learn, width, height)
    long = "a long line of words " * 14
    site.eren.learn(*(card(at, f"{long[:78]}{at}", long[:290], rows=[["Problem", long], ["Cause", long], ["Solution", long], ["Helped", "Once"]],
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
    learn.run(CLICK.format("lesson-correct"))
    inside = "(id => (r => r.top >= 0 && r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && r.height > 0)(document.getElementById(id).getBoundingClientRect()))('{}')"
    cut = "(e => { const box = document.getElementById('lesson').getBoundingClientRect(), r = e.getBoundingClientRect(); return r.bottom > box.bottom + 1 || r.right > box.right + 1; })"
    for name in ("lesson-card", "lesson-does", "lesson-cancel", "lesson-flip", "lesson-correct", "lesson-delete"):
        assert learn.run(inside.format(name)), name
        assert not learn.run(f"{cut}(document.getElementById('{name}'))"), name
    assert learn.run("['experience', 'learned-list', 'lesson', 'lesson-card'].every(id => (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById(id)))")
    assert learn.run("document.getElementById('lesson-card').clientHeight") > 40
    assert learn.run("document.getElementById('stage').scrollHeight <= document.getElementById('stage').clientHeight + 1")
    if small:
        learn.run(CLICK.format("lesson-back"))
        assert seen(learn, "#learned") and not seen(learn, "#lesson")
