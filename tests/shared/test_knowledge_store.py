"""Web K2: the saved descriptions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.storage.knowledge import MOST_WORDS, Card, KnowledgeStore, parse

CARDS = (Card("E:References\\a.mp4", 5, "seen ü", "own", "vertical", "IMG.mp4", (1, 2, 5, 4), "ab"), Card("C:b.txt", 0, removed_from="C:x\\b.txt"))


def test_cards_come_back_as_they_were(tmp_path: Path):
    store = KnowledgeStore(tmp_path / "knowledge.json")
    assert store.load() == ((), False)
    store.save(CARDS)
    assert store.load() == (CARDS, False)


def changed(**more) -> bytes:
    data = json.loads(json.dumps({"format": 1, "cards": [{**vars(CARDS[0])}]}))
    data["cards"][0].update(more)
    return json.dumps(data).encode()


@pytest.mark.parametrize("content", [
    b"", b"[]", b"{broken", b'{"format": 2, "cards": []}', b'{"format": 1, "cards": {}}', changed(size="5"), changed(size=True), changed(words=5),
    changed(own="x" * (MOST_WORDS + 1)), changed(source=["1"]), changed(more=1),
    json.dumps({"format": 1, "cards": [vars(CARDS[1]), {**vars(CARDS[1]), "place": "c:B.TXT"}]}).encode()])
def test_what_is_wrong_is_kept_beside_and_never_used(tmp_path: Path, content: bytes):
    path = tmp_path / "knowledge.json"
    path.write_bytes(content)
    with pytest.raises((ValueError, KeyError, TypeError, AttributeError)):
        parse(content)
    assert KnowledgeStore(path).load() == ((), True) and not path.exists()
    assert (tmp_path / "knowledge.unusable-1.json").read_bytes() == content
