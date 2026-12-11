"""M3 desktop integration: unified input -> ErenBridge -> facade -> answer on the Qt main thread."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator

import pytest

from desktop.ui.eren_bridge import INVALID_MESSAGE, UNAVAILABLE_MESSAGE, ErenBridge
from desktop.ui.main_window import CONNECTED_DETAIL, CONNECTED_ORIENTATION, PROCESSING_MESSAGE, MainWindow
from desktop.ui.unified_input import InputState
from eren.brain.thought import Thought
from eren.conversation.handler import Outcome, OutcomeKind
from eren.core.contracts import ErenRequest, ErenResult, FacadeStatus, InvalidRequestError, ResultStatus
from eren.core.facade import ERROR_MESSAGE, ErenFacade, create_default_facade
from tests.qt_app import APPLICATION

WAIT = 5.0


def _wait_for(condition: Callable[[], bool]) -> bool:
    """Process Qt events until ``condition`` holds or ``WAIT`` seconds pass."""
    deadline = time.monotonic() + WAIT
    while time.monotonic() < deadline:
        APPLICATION.processEvents()
        if condition():
            return True
        threading.Event().wait(0.005)
    return condition()


class GateHandler:
    """Answers each request after ``release`` is set; records the handling thread."""

    def __init__(self, *, fail: bool = False) -> None:
        self.release = threading.Event()
        self.release.set()
        self.entered = threading.Event()
        self.threads: list[threading.Thread] = []
        self.fail = fail

    def handle(self, text: str) -> Outcome:
        self.threads.append(threading.current_thread())
        self.entered.set()
        self.release.wait(WAIT)
        if self.fail:
            raise RuntimeError("dependency failed")
        return Outcome(OutcomeKind.UNDERSTOOD, f"Understood: {text}.", "Thought is valid.", Thought(action="OPEN"))


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def _facade(facades: list[ErenFacade], handler: object, *, start: bool = True) -> ErenFacade:
    facade = ErenFacade(handler)  # type: ignore[arg-type]
    facades.append(facade)
    if start:
        facade.start()
    return facade


def test_bridge_delivers_worker_callbacks_on_the_main_thread(facades: list[ErenFacade]) -> None:
    facade = _facade(facades, GateHandler())
    bridge = ErenBridge(facade)
    received: list[tuple[object, threading.Thread]] = []
    bridge.result_ready.connect(lambda r: received.append((r, threading.current_thread())))
    bridge.status_changed.connect(lambda s: received.append((s, threading.current_thread())))

    request_id = bridge.submit("open blender")

    assert _wait_for(lambda: any(isinstance(item, ErenResult) for item, _ in received))
    assert all(thread is threading.main_thread() for _, thread in received)
    result = next(item for item, _ in received if isinstance(item, ErenResult))
    assert result.request_id == request_id
    assert any(isinstance(item, FacadeStatus) for item, _ in received)


def test_bridge_turns_a_refused_submission_into_an_error_result(facades: list[ErenFacade]) -> None:
    bridge = ErenBridge(_facade(facades, GateHandler(), start=False))
    results: list[ErenResult] = []
    bridge.result_ready.connect(results.append)

    assert bridge.submit("open blender") is None

    assert results[0].status is ResultStatus.ERROR
    assert results[0].message == UNAVAILABLE_MESSAGE


def test_bridge_reports_an_invalid_request(facades: list[ErenFacade]) -> None:
    bridge = ErenBridge(_facade(facades, GateHandler()))
    results: list[ErenResult] = []
    bridge.result_ready.connect(results.append)

    assert bridge.submit("   ") is None

    assert results[0].message == INVALID_MESSAGE
    assert results[0].error == InvalidRequestError.__name__


@pytest.fixture
def shell_with(facades: list[ErenFacade]) -> Iterator[Callable[[object], tuple[MainWindow, ErenFacade]]]:
    windows: list[MainWindow] = []

    def build(handler: object, start: bool = True) -> tuple[MainWindow, ErenFacade]:
        facade = _facade(facades, handler, start=False)
        window = MainWindow(assistant=facade)
        if start:
            facade.start()
        window.show()
        windows.append(window)
        return window, facade

    yield build  # type: ignore[misc]
    for window in windows:
        window.close()
        window.deleteLater()
    APPLICATION.processEvents()


def test_shell_shows_connected_texts(shell_with: Callable[..., tuple[MainWindow, ErenFacade]]) -> None:
    window, _ = shell_with(GateHandler())

    assert window.ai_core.detail.text() == CONNECTED_DETAIL
    assert window.page("Home").orientation.text() == CONNECTED_ORIENTATION  # type: ignore[attr-defined]
    assert window.ai_core.state_text() == "Idle"
    assert window.bridge is not None


def test_typed_request_shows_processing_then_the_answer(
    shell_with: Callable[..., tuple[MainWindow, ErenFacade]],
) -> None:
    handler = GateHandler()
    handler.release.clear()
    window, _ = shell_with(handler)
    surface = window.unified_input

    surface.field.setText("open blender")
    surface.submit()

    assert surface.state() is InputState.PROCESSING
    assert surface.feedback.text() == PROCESSING_MESSAGE
    assert handler.entered.wait(WAIT)
    assert _wait_for(lambda: window.ai_core.state_text() == "Processing")
    handler.release.set()
    assert _wait_for(lambda: surface.state() is InputState.COMPLETED)
    assert surface.feedback.text() == "Understood: open blender."
    assert _wait_for(lambda: window.ai_core.state_text() == "Idle")
    assert all(thread is not threading.main_thread() for thread in handler.threads)


def test_ui_stays_responsive_while_eren_works(shell_with: Callable[..., tuple[MainWindow, ErenFacade]]) -> None:
    handler = GateHandler()
    handler.release.clear()
    window, _ = shell_with(handler)
    window.unified_input.field.setText("open blender")

    started = time.monotonic()
    window.unified_input.submit()
    elapsed = time.monotonic() - started
    assert handler.entered.wait(WAIT)
    for name in window.destinations():  # the main thread keeps working while EREN is busy
        window.show_destination(name)
        APPLICATION.processEvents()
    window.show_destination("Home")
    handler.release.set()

    assert elapsed < 1.0
    assert _wait_for(lambda: window.unified_input.state() is InputState.COMPLETED)


def test_eren_error_is_shown_without_crashing(shell_with: Callable[..., tuple[MainWindow, ErenFacade]]) -> None:
    window, _ = shell_with(GateHandler(fail=True))

    window.unified_input.field.setText("open blender")
    window.unified_input.submit()

    assert _wait_for(lambda: window.unified_input.state() is InputState.ERROR)
    assert window.unified_input.feedback.text() == ERROR_MESSAGE
    assert window.unified_input.feedback.property("kyronState") == "error"
    window.unified_input.field.setText("again")
    window.unified_input.submit()
    assert _wait_for(lambda: window.unified_input.state() is InputState.ERROR)


def test_eren_not_running_is_shown_as_an_error(shell_with: Callable[..., tuple[MainWindow, ErenFacade]]) -> None:
    window, _ = shell_with(GateHandler(), start=False)

    assert window.ai_core.state_text() == "Not running"
    window.unified_input.field.setText("open blender")
    window.unified_input.submit()

    assert window.unified_input.state() is InputState.ERROR
    assert window.unified_input.feedback.text() == UNAVAILABLE_MESSAGE


def test_empty_input_never_reaches_eren(shell_with: Callable[..., tuple[MainWindow, ErenFacade]]) -> None:
    handler = GateHandler()
    window, _ = shell_with(handler)

    window.unified_input.field.setText("   ")
    window.unified_input.submit()
    APPLICATION.processEvents()

    assert window.unified_input.state() is InputState.EMPTY
    assert handler.threads == []


@pytest.mark.parametrize(
    ("text", "state"),
    [
        ("Open Blender", InputState.COMPLETED),
        ("Open", InputState.UNSUPPORTED),
        ("close blender and open godot", InputState.UNSUPPORTED),
        ("hello there", InputState.UNSUPPORTED),
    ],
)
def test_real_facade_answers_in_the_shell(facades: list[ErenFacade], text: str, state: InputState) -> None:
    facade = create_default_facade()
    facades.append(facade)
    window = MainWindow(assistant=facade)
    facade.start()

    window.unified_input.field.setText(text)
    window.unified_input.submit()

    assert _wait_for(lambda: window.unified_input.state() is state)
    assert window.unified_input.feedback.property("kyronState") == state.value
    window.deleteLater()


def test_unknown_signal_payloads_are_ignored(facades: list[ErenFacade]) -> None:
    window = MainWindow(assistant=_facade(facades, GateHandler()))

    window._show_result("not a result")  # noqa: SLF001
    window._show_status(None)  # noqa: SLF001

    assert window.ai_core.state_text() == "Idle"
    window.deleteLater()


def test_requests_are_typed_contract_values(facades: list[ErenFacade]) -> None:
    captured: list[ErenRequest] = []

    class Recording(ErenFacade):
        def submit(self, request: ErenRequest) -> int:
            captured.append(request)
            return super().submit(request)

    facade = Recording(GateHandler())
    facades.append(facade)
    facade.start()

    ErenBridge(facade).submit("  open blender  ")

    assert captured == [ErenRequest("open blender")]
