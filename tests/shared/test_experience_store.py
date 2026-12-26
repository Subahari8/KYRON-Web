"""Web E1: the saved cards of what EREN has learned."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.storage.experience import MOST_CARDS, MOST_HISTORY, MOST_WORDS, Card, ExperienceStore, parse

CARDS = (Card(1, "words", "work time \u00fc", "open brave", "verified", 5.0, 6.5, 2, ((5.0, "made"), (6.5, "worked"))), Card(4, "words", "no", "", "declined", 1.0, 1.0))


def test_cards_come_back_as_they_were(tmp_path: Path):
    store = ExperienceStore(tmp_path / "experience.json")
    assert store.load() == ((), False)
    store.save(CARDS)
    assert store.load() == (CARDS, False)


def changed(**more) -> bytes:
    return json.dumps({"format": 1, "cards": [{**vars(CARDS[0]), **more}]}).encode()


@pytest.mark.parametrize("content", [
    b"", b"[]", b"{broken", b'{"format": 2, "cards": []}', b'{"format": 1, "cards": {}}', changed(number="1"), changed(number=True), changed(number=-1), changed(helped=1.5),
    changed(kind="x"), changed(state="x"), changed(said=5), changed(said=""), changed(does="x" * (MOST_WORDS + 1)), changed(made="now"), changed(made=True), changed(changed=-1), changed(changed=1e300),
    changed(history=[[1, "x"]]), changed(history=[["1", "made"]]), changed(history=[[1]]), changed(history=[[1, "made"]] * (MOST_HISTORY + 1)), changed(more=1),
    json.dumps({"format": 1, "cards": [vars(CARDS[0]), {**vars(CARDS[1]), "number": 1}]}).encode(),
    json.dumps({"format": 1, "cards": [vars(CARDS[0]), {**vars(CARDS[0]), "number": 2}]}).encode(),
    json.dumps({"format": 1, "cards": [{**vars(CARDS[0]), "number": at, "said": f"a{at}"} for at in range(MOST_CARDS + 1)]}).encode()], ids=lambda content: str(len(content)))
def test_what_is_wrong_is_kept_beside_and_never_used(tmp_path: Path, content: bytes):
    path = tmp_path / "experience.json"
    path.write_bytes(content)
    with pytest.raises((ValueError, KeyError, TypeError, AttributeError)):
        parse(content)
    assert ExperienceStore(path).load() == ((), True) and not path.exists()
    assert (tmp_path / "experience.unusable-1.json").read_bytes() == content
