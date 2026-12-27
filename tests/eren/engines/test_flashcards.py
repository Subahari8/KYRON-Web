"""Web FC-1, FC-2, FC-6: the user's cards and the days on which they come back. All cards are invented."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from eren.engines.flashcards import CardProblem, Flashcards
from shared.storage.flashcards import MOST_CARDS, Flashcard, FlashcardStore


@pytest.fixture
def made(tmp_path):
    now = [date(2027, 1, 30)]
    one = Flashcards(FlashcardStore(tmp_path / "f.json"), lambda: now[0])
    one.day = lambda days: now.__setitem__(0, now[0] + timedelta(days=days))
    one.again = lambda: Flashcards(FlashcardStore(tmp_path / "f.json"), lambda: now[0])
    return one


def test_a_card_comes_back_later_each_time_it_was_known(made):
    card, new = made.add(" What is H264? ", "A video format", "Video")
    assert new and card.front == "What is H264?" and made.due() == (card,)  # a new one is due at once
    waited = []
    for _ in range(8):
        before = made._today()
        due = date.fromisoformat(made.judge(card.number, True).due)
        waited.append((due - before).days)
        made.day(waited[-1] - 1)
        assert made.due() == ()
        made.day(1)
        assert len(made.due()) == 1
    assert waited == [1, 3, 7, 14, 30, 60, 60, 60]
    missed = made.judge(card.number, False)
    assert (missed.box, missed.known, missed.missed) == (0, 8, 1) and date.fromisoformat(missed.due) == made._today() + timedelta(days=1)
    made.day(1)
    assert (date.fromisoformat(made.judge(card.number, True).due) - made._today()).days == 1


def test_everything_is_there_after_a_new_start(made):
    made.add("a", "b", "T")
    made.judge(1, True)
    made.add("c", "d")
    made.remove(2)
    assert made.again().all() == made.all() and [one.front for one in made.again().removed()] == ["c"]
    made.bring_back(2)
    assert [one.front for one in made.again().all()] == ["c", "a"]


def test_the_same_card_is_made_only_once_and_topics_are_written_alike(made):
    made.add("a", "b", "Video")
    assert made.add("A", "other")[1] is False and made.add("c", "d", "video")[0].topic == "Video" and made.topics() == ("Video",)
    made.remove(1)
    assert made.add("a", "again")[1] is True
    assert made.topic("vid") == "Video" and made.topic("the video cards") == "Video" and made.topic("rome") == ""


@pytest.mark.parametrize("front, back, topic", [("", "b", ""), ("a", " ", ""), ("a" * 501, "b", ""), ("a", "b" * 2001, ""), ("a", "b", "t" * 61)])
def test_what_is_no_card(made, front, back, topic):
    with pytest.raises(CardProblem):
        made.add(front, back, topic)
    assert made.all() == ()


def test_the_store_refuses_what_is_no_card(tmp_path, made):
    path = tmp_path / "f.json"
    made.add("a", "b")
    good = json.loads(path.read_text(encoding="utf-8"))
    one = good["cards"][0]
    for bad in ([], {**good, "format": 2}, {**good, "cards": [one, one]}, *({**good, "cards": [{**one, **more}]} for more in ({"front": ""}, {"due": "soon"}, {"box": 9}, {"known": -1}, {"known": True}, {"removed": 0}, {"more": 1}))):
        path.write_text(json.dumps(bad), encoding="utf-8")
        assert FlashcardStore(path).load() == (), bad
    assert len(list(tmp_path.glob("f.unusable-*.json"))) == 10


def test_too_many_and_not_saved(made, monkeypatch):
    made._store.save(tuple(Flashcard(n, f"q{n}", "a") for n in range(1, MOST_CARDS + 1)))
    with pytest.raises(CardProblem, match="at most"):
        made.add("one more", "x")
    monkeypatch.setattr(FlashcardStore, "save", lambda self, cards: (_ for _ in ()).throw(OSError("full")))
    with pytest.raises(CardProblem, match="as before"):
        made.judge(1, True)
    assert made.card(1).known == 0
