"""AI-010 Session Cache (FR-AI-07; AA-1): bounds, order, clearing, thread safety."""

from __future__ import annotations

import threading

import pytest

from eren.memory.session import MAX_CHARACTERS, MAX_EXCHANGES, SessionCache


def test_messages_alternate_oldest_first() -> None:
    cache = SessionCache()
    cache.add("q1", "a1")
    cache.add("q2", "a2")
    assert [(m.role, m.content) for m in cache.messages()] == [("user", "q1"), ("assistant", "a1"), ("user", "q2"), ("assistant", "a2")]


def test_at_most_ten_exchanges_oldest_dropped() -> None:
    assert MAX_EXCHANGES == 10
    cache = SessionCache()
    for i in range(12):
        cache.add(f"q{i}", f"a{i}")
    assert len(cache) == 10 and cache.messages()[0].content == "q2"


def test_character_bound_drops_oldest() -> None:
    assert MAX_CHARACTERS == 12_000
    cache = SessionCache()
    cache.add("x" * 5_000, "y" * 1_000)
    cache.add("z" * 5_000, "w" * 1_000)
    assert len(cache) == 2
    cache.add("n", "m")  # 12,002 characters → the oldest goes
    assert len(cache) == 2 and cache.messages()[0].content.startswith("z")


def test_single_oversized_exchange_is_not_kept() -> None:
    cache = SessionCache()
    cache.add("x" * 12_001, "y")
    assert len(cache) == 0


def test_clear_and_invalid_bounds() -> None:
    cache = SessionCache()
    cache.add("q", "a")
    cache.clear()
    assert len(cache) == 0 and cache.messages() == []
    with pytest.raises(ValueError):
        SessionCache(0, 10)


def test_concurrent_adds_and_clears_keep_the_bounds() -> None:
    cache = SessionCache()

    def add() -> None:
        for i in range(200):
            cache.add(f"q{i}", "a")

    threads = [threading.Thread(target=add) for _ in range(4)] + [threading.Thread(target=cache.clear)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(cache) <= 10
