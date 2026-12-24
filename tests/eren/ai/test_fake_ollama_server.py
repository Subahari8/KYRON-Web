"""The Ollama stand-in itself: once it is stopped, none of its threads is left to disturb a later test."""

from __future__ import annotations

import http.client
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from tests.eren.ai import fake_ollama_server
from tests.eren.ai.fake_ollama_server import MODEL, FakeOllama, stop_all, wait_for


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    made = FakeOllama()
    yield made
    made.stop()


@contextmanager
def asked(fake: FakeOllama, method: str, path: str) -> Iterator[http.client.HTTPConnection]:
    """Send a request and wait until the stand-in works on it; the connection stays open in this block."""
    connection = http.client.HTTPConnection("127.0.0.1", fake.port, timeout=10)
    try:
        connection.request(method, path, body=f'{{"model": "{MODEL}"}}' if method == "POST" else None)
        assert wait_for(lambda: path in fake.paths())
        yield connection
    finally:
        connection.close()


@pytest.fixture
def release(fake) -> Iterator[threading.Event]:
    """What a request of ``on_load`` waits for; set at the end, before the stand-in is stopped for the last time."""
    event = threading.Event()
    fake.on_load = lambda: event.wait(20)
    yield event
    event.set()


def test_after_a_normal_answer_stop_leaves_no_thread(fake) -> None:
    before = set(threading.enumerate())
    with asked(fake, "GET", "/api/version") as connection:
        assert connection.getresponse().status == 200
        fake.stop()
        assert set(threading.enumerate()) <= before


@pytest.mark.parametrize("held, method, path", [
    ("hang_all", "GET", "/api/version"), ("hang_all", "POST", "/api/generate"), ("load_gate", "POST", "/api/generate"),
    ("load_delay", "POST", "/api/generate"), ("chat_gate", "POST", "/api/chat")])
def test_stop_ends_a_request_that_hangs_on_purpose(fake, held, method, path) -> None:
    """The client is still waiting, and nobody opens the gate."""
    before = set(threading.enumerate())
    setattr(fake, held, {"hang_all": True, "load_delay": 30.0}.get(held) or threading.Event())
    with asked(fake, method, path) as connection:
        began = time.monotonic()
        fake.stop()
        assert set(threading.enumerate()) <= before and time.monotonic() - began < 1.5
        with pytest.raises((http.client.HTTPException, ConnectionError)):
            connection.getresponse()  # its work is lost, as with a process that has ended


def test_a_request_hangs_until_the_stand_in_is_stopped(fake) -> None:
    fake.hang_all = True
    with asked(fake, "GET", "/api/version") as connection:
        connection.sock.settimeout(0.3)
        with pytest.raises(TimeoutError):
            connection.getresponse()


@pytest.mark.parametrize("path", ["/api/generate", "/api/chat"])
def test_a_request_that_the_stop_overtakes_loads_nothing_for_the_next_start(fake, path) -> None:
    """It is read before the stop and worked on after it."""
    ending = fake._server.ending
    fake.visible = lambda: ending.wait(5)
    connection = http.client.HTTPConnection("127.0.0.1", fake.port, timeout=10)
    try:
        connection.request("POST", path, body=f'{{"model": "{MODEL}"}}')
        assert wait_for(lambda: bool(fake._server.request_threads))
        fake.stop()
        assert fake.loaded == {}
    finally:
        connection.close()


def test_a_thread_that_does_not_end_is_reported_at_every_stop_until_it_has(fake, release, monkeypatch) -> None:
    monkeypatch.setattr(fake_ollama_server, "STOP_SECONDS", 0.3)
    with asked(fake, "POST", "/api/generate"):
        for _ in range(2):  # the second one too, although nothing listens any more
            with pytest.raises(AssertionError, match="1 request thread"):
                fake.stop()
        fake.on_load = None
        fake.start()
        with pytest.raises(AssertionError, match="1 request thread"):
            fake.stop()
        release.set()
        monkeypatch.undo()
        fake.stop()  # now it has ended


def test_an_old_stop_takes_nothing_from_the_next_start(fake, release) -> None:
    with asked(fake, "POST", "/api/generate"):
        server, old = fake._server, threading.Thread(target=fake.stop)
        old.start()
        try:
            assert wait_for(lambda: server.socket.fileno() == -1)  # the old one listens no more, but still waits
            fake.on_load = None
            fake.start()
            with asked(fake, "POST", "/api/generate") as connection:
                assert connection.getresponse().status == 200
            assert list(fake.loaded) == [MODEL]
        finally:
            release.set()
            old.join(10)
        assert not old.is_alive() and list(fake.loaded) == [MODEL]


def test_everything_is_stopped_even_if_one_stop_fails() -> None:
    stopped: list[str] = []

    class Thing:
        def __init__(self, name: str, error: Exception | None = None) -> None:
            self.name, self.error = name, error

        def stop(self) -> None:
            stopped.append(self.name)
            if self.error:
                raise self.error
    with pytest.raises(ExceptionGroup) as caught:
        stop_all([Thing("one", AssertionError("first")), Thing("two"), Thing("three", OSError("second")),
                  Thing("four")])
    assert stopped == ["one", "two", "three", "four"]
    assert [str(error) for error in caught.value.exceptions] == ["first", "second"]
    stop_all([Thing("five")])
