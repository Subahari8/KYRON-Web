"""EREN facade tests: lifecycle, worker thread, ordering, errors, observers and stop (ADR-011 D15)."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator

import pytest

from eren.brain.thought import Thought
from eren.conversation.handler import Outcome, OutcomeKind
from eren.core.contracts import (
    ErenRequest,
    ErenResult,
    ErenUnavailableError,
    FacadeState,
    FacadeStatus,
    InvalidRequestError,
    ResultStatus,
)
from eren.core.facade import ERROR_MESSAGE, WORKER_NAME, ErenFacade, create_default_facade

WAIT = 5.0


class Recorder:
    """Observer that records updates and the thread they arrive on."""

    def __init__(self, expected_results: int = 1) -> None:
        self.statuses: list[FacadeStatus] = []
        self.results: list[ErenResult] = []
        self.threads: set[str] = set()
        self._expected = expected_results
        self.done = threading.Event()

    def on_status(self, status: FacadeStatus) -> None:
        self.statuses.append(status)

    def on_result(self, result: ErenResult) -> None:
        self.threads.add(threading.current_thread().name)
        self.results.append(result)
        if len(self.results) >= self._expected:
            self.done.set()


class EchoHandler:
    """Understands everything; records the handling thread and order."""

    def __init__(self) -> None:
        self.seen: list[str] = []
        self.threads: set[str] = set()

    def handle(self, text: str) -> Outcome:
        self.seen.append(text)
        self.threads.add(threading.current_thread().name)
        return Outcome(OutcomeKind.UNDERSTOOD, f"ok {text}", "Thought is valid.", Thought(action="OPEN"))


class BlockingHandler(EchoHandler):
    """Blocks until released, to hold the worker busy."""

    def __init__(self) -> None:
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def handle(self, text: str) -> Outcome:
        self.entered.set()
        self.release.wait(WAIT)
        return super().handle(text)


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def _started(facades: list[ErenFacade], handler: object, **kwargs: float) -> ErenFacade:
    facade = ErenFacade(handler, **kwargs)  # type: ignore[arg-type]
    facades.append(facade)
    facade.start()
    return facade


def test_not_started_facade_refuses_requests() -> None:
    facade = ErenFacade(EchoHandler())

    assert facade.status().state is FacadeState.NOT_STARTED
    with pytest.raises(ErenUnavailableError):
        facade.submit(ErenRequest("open blender"))


def test_submit_requires_a_typed_request(facades: list[ErenFacade]) -> None:
    facade = _started(facades, EchoHandler())

    with pytest.raises(InvalidRequestError):
        facade.submit("open blender")  # type: ignore[arg-type]


def test_result_is_delivered_on_the_worker_thread(facades: list[ErenFacade]) -> None:
    handler = EchoHandler()
    facade = _started(facades, handler)
    recorder = Recorder()
    facade.add_observer(recorder)

    request_id = facade.submit(ErenRequest("open blender"))

    assert recorder.done.wait(WAIT)
    result = recorder.results[0]
    assert result.request_id == request_id
    assert result.status is ResultStatus.COMPLETED
    assert result.kind == "understood"
    assert result.message == "ok open blender"
    assert handler.threads == {WORKER_NAME} == recorder.threads
    assert threading.current_thread().name not in handler.threads


def test_submit_returns_immediately_while_the_worker_is_busy(facades: list[ErenFacade]) -> None:
    handler = BlockingHandler()
    facade = _started(facades, handler)
    recorder = Recorder(expected_results=2)
    facade.add_observer(recorder)

    first = facade.submit(ErenRequest("first"))
    assert handler.entered.wait(WAIT)
    second = facade.submit(ErenRequest("second"))  # must not block on the busy worker
    status = facade.status()
    handler.release.set()

    assert second == first + 1
    assert status.state is FacadeState.PROCESSING
    assert status.pending == 1 and status.current_request == first
    assert recorder.done.wait(WAIT)
    assert handler.seen == ["first", "second"]
    assert [r.request_id for r in recorder.results] == [first, second]


def test_status_goes_idle_processing_idle(facades: list[ErenFacade]) -> None:
    facade = ErenFacade(EchoHandler())
    facades.append(facade)
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.start()

    facade.submit(ErenRequest("open"))
    assert recorder.done.wait(WAIT)
    facade.stop()

    states = [s.state for s in recorder.statuses]
    assert states[0] is FacadeState.IDLE
    assert FacadeState.PROCESSING in states
    assert states[-1] is FacadeState.STOPPED
    assert states[-2] is FacadeState.IDLE


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        (OutcomeKind.UNDERSTOOD, ResultStatus.COMPLETED),
        (OutcomeKind.INCOMPLETE, ResultStatus.UNSUPPORTED),
        (OutcomeKind.AMBIGUOUS, ResultStatus.UNSUPPORTED),
        (OutcomeKind.NOT_UNDERSTOOD, ResultStatus.UNSUPPORTED),
    ],
)
def test_outcome_kinds_map_to_result_statuses(
    facades: list[ErenFacade],
    kind: OutcomeKind,
    status: ResultStatus,
) -> None:
    class Handler:
        def handle(self, text: str) -> Outcome:
            return Outcome(kind, "message", "reason", Thought())

    facade = _started(facades, Handler())
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest("x"))

    assert recorder.done.wait(WAIT)
    assert recorder.results[0].status is status
    assert recorder.results[0].kind == kind.value


def test_handler_failure_becomes_an_error_result_and_the_worker_keeps_going(
    facades: list[ErenFacade],
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FlakyHandler(EchoHandler):
        def handle(self, text: str) -> Outcome:
            if text == "secret boom":
                raise RuntimeError("dependency failed")
            return super().handle(text)

    facade = _started(facades, FlakyHandler())
    recorder = Recorder(expected_results=2)
    facade.add_observer(recorder)

    with caplog.at_level(logging.INFO, logger="eren.core.facade"):
        facade.submit(ErenRequest("secret boom"))
        facade.submit(ErenRequest("open"))
        assert recorder.done.wait(WAIT)

    error, ok = recorder.results
    assert error.status is ResultStatus.ERROR
    assert error.message == ERROR_MESSAGE
    assert error.error == "RuntimeError" and error.thought is None
    assert ok.status is ResultStatus.COMPLETED
    assert "secret" not in caplog.text  # D16: request text is never logged


def test_a_raising_observer_does_not_stop_the_worker(facades: list[ErenFacade]) -> None:
    class Raising:
        def on_status(self, status: FacadeStatus) -> None:
            raise ValueError("listener bug")

        def on_result(self, result: ErenResult) -> None:
            raise ValueError("listener bug")

    facade = _started(facades, EchoHandler())
    facade.add_observer(Raising())
    recorder = Recorder(expected_results=2)
    facade.add_observer(recorder)

    facade.submit(ErenRequest("one"))
    facade.submit(ErenRequest("two"))

    assert recorder.done.wait(WAIT)
    assert facade.status().state in (FacadeState.IDLE, FacadeState.PROCESSING)


def test_removed_observer_receives_nothing(facades: list[ErenFacade]) -> None:
    facade = _started(facades, EchoHandler())
    removed, kept = Recorder(), Recorder()
    facade.add_observer(removed)
    facade.add_observer(kept)
    facade.remove_observer(removed)
    facade.remove_observer(Recorder())  # unknown: ignored

    facade.submit(ErenRequest("open"))

    assert kept.done.wait(WAIT)
    assert removed.results == []


def test_stop_ends_the_worker_refuses_requests_and_is_idempotent(facades: list[ErenFacade]) -> None:
    facade = _started(facades, EchoHandler())

    facade.stop()
    facade.stop()

    assert facade.status().state is FacadeState.STOPPED
    assert not any(t.name == WORKER_NAME and t.is_alive() for t in threading.enumerate())
    with pytest.raises(ErenUnavailableError):
        facade.submit(ErenRequest("open"))
    with pytest.raises(RuntimeError):
        facade.start()


def test_stop_drops_queued_requests_and_returns_within_the_bound(facades: list[ErenFacade]) -> None:
    handler = BlockingHandler()
    facade = _started(facades, handler, stop_timeout=0.2)
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest("running"))
    assert handler.entered.wait(WAIT)
    facade.submit(ErenRequest("queued"))

    facade.stop()  # the running request is still blocked: stop gives up after the bound

    assert facade.status().state is FacadeState.STOPPED
    handler.release.set()
    assert recorder.done.wait(WAIT)
    assert handler.seen == ["running"]  # "queued" was dropped


def test_stop_before_start_is_a_no_op() -> None:
    facade = ErenFacade(EchoHandler())

    facade.stop()

    assert facade.status().state is FacadeState.STOPPED


def test_invalid_stop_timeout_is_rejected() -> None:
    with pytest.raises(ValueError):
        ErenFacade(EchoHandler(), stop_timeout=0)


def test_default_facade_understands_a_real_command(facades: list[ErenFacade]) -> None:
    facade = create_default_facade()
    facades.append(facade)
    assert facade.status().state is FacadeState.NOT_STARTED  # construction starts nothing
    facade.start()
    recorder = Recorder()
    facade.add_observer(recorder)

    # M4 (decision D-4): a host-application command now creates a mission (tests/eren/execution);
    # a file command stays a direct request with the M3 answer.
    facade.submit(ErenRequest("Update my files"))

    assert recorder.done.wait(WAIT)
    result = recorder.results[0]
    assert result.status is ResultStatus.COMPLETED
    assert result.thought is not None and result.thought.target == "FILES"
    assert "nothing was run" in result.message


def test_default_facade_reports_a_knowledge_failure_as_an_error(
    facades: list[ErenFacade],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import eren.core.facade as facade_module
    from eren.brain.knowledge import KnowledgeError

    def broken_knowledge() -> object:
        raise KnowledgeError("knowledge missing")

    monkeypatch.setattr(facade_module, "KnowledgeBase", broken_knowledge)
    facade = create_default_facade()
    facades.append(facade)
    facade.start()
    recorder = Recorder()
    facade.add_observer(recorder)

    facade.submit(ErenRequest("open blender"))

    assert recorder.done.wait(WAIT)
    assert recorder.results[0].status is ResultStatus.ERROR
    assert recorder.results[0].error == "KnowledgeError"
