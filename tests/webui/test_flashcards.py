"""Web FC-1 to FC-6 on the page: making, repeating and changing the user's own cards. Only the user says whether they knew one."""

from __future__ import annotations

import json
import time

import pytest

from eren.core.contracts import FacadeStatus
from tests.webui.test_page import SIZES, brave, seen, site, size, tab, until, way  # noqa: F401


def card(number: int, front: str, back: str = "answer", topic: str = "", due: bool = True) -> dict:
    return {"number": number, "front": front, "back": back, "topic": topic, "due": due, "day": "" if due else "2027-02-03", "known": 0, "missed": 0}


class Own:
    """What ``eren.core.web_flashcards`` would say."""

    def __init__(self, eren) -> None:
        self.eren, self.did, self.refuses, self.removed = eren, [], "", [{"number": 9, "front": "Old <i>one</i>"}]
        self.cards = [card(1, "What is <b>H264</b>?", "A <i>format</i>", "Video"), card(2, "Two?", "2", "Numbers"), card(3, "Later?", topic="Video", due=False)]

    def __call__(self, what: str) -> dict:
        self.did.append(what)
        word, _, rest = what.partition(" ")
        if self.refuses and word != "show":
            return {"told": self.refuses, "problem": True, **self.view()}
        if word in ("knew", "missed"):
            self.cards = [{**one, "due": False, "day": "2027-02-03"} if one["number"] == int(rest) else one for one in self.cards]
        elif word == "add":
            self.cards = [*self.cards, card(20, **json.loads(rest))]
        elif word == "remove":
            self.cards = [one for one in self.cards if one["number"] != int(rest)]
        return {"told": "" if word == "show" else "Done.", **self.view()}

    def view(self) -> dict:
        return {"cards": self.cards, "queue": [one["number"] for one in self.cards if one["due"]], "removed": self.removed}

    def tell(self) -> None:
        self.eren.flash_number = getattr(self.eren, "flash_number", 0) + 1
        for observer in list(self.eren.observers):
            observer.on_status(FacadeStatus(self.eren.state))


@pytest.fixture
def own(tab, site) -> Own:  # noqa: F811
    size(tab, 1920, 1080)
    one = site.eren.own_cards = Own(site.eren)
    way(tab, "learn")
    tab.run("document.getElementById('tab-cards').click()")
    one.tell()
    tab.until("document.querySelectorAll('#fc-list button').length === 3")
    return one


def click(tab, selector: str) -> None:  # noqa: F811
    tab.run(f"document.querySelector({json.dumps(selector)}).click()")


def fill(tab, **values: str) -> None:  # noqa: F811
    for name, value in values.items():
        tab.run(f"document.getElementById('fc-{name}').value = {json.dumps(value)}")


def test_an_empty_page_says_so(tab):  # noqa: F811
    size(tab, 1920, 1080)
    way(tab, "learn")
    tab.run("document.getElementById('tab-cards').click()")
    text = tab.text("cards")
    assert "None yet" in text and "Nothing is due today." in text and "Coming soon" not in text and not seen(tab, "#fc-show")


def test_a_card_is_turned_and_only_the_user_judges(tab, own):  # noqa: F811
    assert tab.text("fc-front") == "What is <b>H264</b>?" and not seen(tab, "#fc-back") and not seen(tab, "#fc-knew") and tab.text("fc-at") == "2 due"
    assert "A <i>format</i>" not in tab.text("cards")
    click(tab, "#fc-show")
    assert tab.text("fc-back") == "A <i>format</i>" and seen(tab, "#fc-knew") and seen(tab, "#fc-missed") and not seen(tab, "#fc-show")
    click(tab, "#fc-knew")
    tab.until("document.getElementById('fc-front').textContent === 'Two?'")
    assert "knew 1" in own.did and not seen(tab, "#fc-back") and seen(tab, "#fc-show")
    click(tab, "#fc-show")
    click(tab, "#fc-missed")
    tab.until("!document.getElementById('fc-done').hidden")
    assert own.did[-1] == "missed 2" and tab.text("fc-at") == "" and not seen(tab, "#fc-card")


def test_what_comes_from_elsewhere_does_not_turn_the_card_back(tab, own):  # noqa: F811
    click(tab, "#fc-show")
    own.cards = [*own.cards, card(5, "New?")]
    own.tell()
    tab.until("document.getElementById('fc-at').textContent === '3 due'")
    assert seen(tab, "#fc-back") and tab.text("fc-front") == "What is <b>H264</b>?"
    own.cards = own.cards[1:]  # EREN has asked the first one meanwhile
    own.tell()
    tab.until("document.getElementById('fc-front').textContent === 'Two?'")
    assert not seen(tab, "#fc-back")


def test_skipping_goes_round(tab, own):  # noqa: F811
    for front in ("Two?", "What is <b>H264</b>?"):
        click(tab, "#fc-skip")
        assert tab.text("fc-front") == front
    assert not any(one.startswith(("knew", "missed")) for one in own.did)


def test_the_form_makes_changes_and_takes_away(tab, own):  # noqa: F811
    fill(tab, question="Q?", answer="A", subject="T")
    click(tab, "#fc-form [type=submit]")
    assert until(lambda: "add " + json.dumps({"front": "Q?", "back": "A", "topic": "T"}, separators=(",", ":")) in own.did)
    tab.until("document.getElementById('fc-question').value === ''")
    assert tab.run("document.getElementById('fc-subject').value") == "T"
    click(tab, "#fc-list [data-at='2']")
    assert tab.run("['question', 'answer', 'subject'].map(e => document.getElementById('fc-' + e).value)") == ["Two?", "2", "Numbers"] and tab.text("fc-title") == "CHANGE THIS CARD"
    fill(tab, answer="zwei")
    click(tab, "#fc-form [type=submit]")
    assert until(lambda: own.did[-1] == "change " + json.dumps({"front": "Two?", "back": "zwei", "topic": "Numbers", "number": 2}, separators=(",", ":")))
    click(tab, "#fc-remove")
    tab.until("document.querySelectorAll('#fc-list button').length === 3 && document.getElementById('fc-title').textContent === 'New card'")
    click(tab, "#fc-removed button")
    assert until(lambda: "back 9" in own.did)


def test_what_is_typed_stays_if_it_cannot_be_saved(tab, own):  # noqa: F811
    own.refuses = "This is too long <b>x</b>."
    fill(tab, question="precious", answer="A")
    click(tab, "#fc-form [type=submit]")
    tab.until("document.getElementById('fc-told').textContent === 'This is too long <b>x</b>.'")
    assert tab.run("document.getElementById('fc-question').value") == "precious"


def test_topics_and_searching(tab, own):  # noqa: F811
    shown = "[...document.querySelectorAll('#fc-list button')].map(e => e.title)"
    assert tab.run("[...document.querySelectorAll('#fc-topic option')].map(e => e.textContent)") == ["All topics", "Numbers", "Video"]
    tab.run("(() => { const e = document.getElementById('fc-topic'); e.value = 'Numbers'; e.dispatchEvent(new Event('change')); })()")
    assert tab.run(shown) == ["Two?"] and tab.text("fc-front") == "Two?" and tab.text("fc-at") == "1 due"
    tab.run("(() => { const e = document.getElementById('fc-topic'); e.value = ''; e.dispatchEvent(new Event('change')); })()")
    tab.run("(() => { const e = document.getElementById('fc-find'); e.value = 'FORMAT'; e.dispatchEvent(new Event('input')); })()")
    assert tab.run(shown) == ["What is <b>H264</b>?"]


def test_the_stars_lead_to_their_pages(tab, own):  # noqa: F811
    for star, seen_then in (("Learning cards", "cards"), ("Flashcards", "cards"), ("Notes", "notes"), ("EREN experience", "flashcards")):
        tab.run("document.getElementById('tab-galaxy').click()")
        tab.run(f"[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === {json.dumps(star)}).click()")
        assert not tab.run(f"document.getElementById('{seen_then}').hidden") and tab.run("document.getElementById('folder').hidden"), star
    tab.run("document.getElementById('tab-galaxy').click()")
    tab.until("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'Learning cards').dataset.count === '3'")
    tab.run("[...document.querySelectorAll('.star')].find(e => e.textContent.trim() === 'Projects').click()")
    tab.until("document.body.dataset.place === 'projects'")


def test_eren_can_show_the_cards(tab, own, site):  # noqa: F811
    way(tab, "home")
    site.eren.go_to("learn/cards")
    tab.until("document.body.dataset.place === 'learn' && !document.getElementById('cards').hidden")


@pytest.mark.parametrize("width, height", [*SIZES, (1536, 730), (1280, 600)])
def test_a_full_page_fits_at_every_size(tab, own, width, height):  # noqa: F811
    own.cards = [card(n, f"A rather long question number {n} that needs more than one line in a narrow list? " * 3, "A long answer. " * 60, f"Topic {n % 5}") for n in range(1, 60)]
    own.removed = [{"number": n, "front": f"A removed card with a long name {n}"} for n in range(70, 90)]
    own.tell()
    tab.until("document.querySelectorAll('#fc-list button').length === 59")
    click(tab, "#fc-show")
    size(tab, width, height)
    time.sleep(0.2)
    assert tab.run("document.documentElement.scrollWidth <= innerWidth && (e => e.scrollWidth <= e.clientWidth + 1)(document.getElementById('place-learn'))")
    assert tab.run("[...document.querySelectorAll('#cards .row > section')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.innerText.slice(0, 30))") == []
    if width <= 1240:
        tab.until("getComputedStyle(document.getElementById('missions')).visibility === 'hidden'")
    tab.run("document.getElementById('fc-knew').scrollIntoView({block: 'center'})")
    assert seen(tab, "#fc-knew") and seen(tab, "#fc-missed")
