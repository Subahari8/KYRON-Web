"""AI-011 desktop wiring: window visibility (T-25, T-26), the status line through the bridge (T-14),
and no runtime for a second KYRON start (T-02). Fake Ollama servers on free local ports only."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator

import pytest
from PyQt6.QtCore import Qt

import main as main_module
from desktop.ui.main_window import MainWindow
from desktop.ui.window_manager import WindowManager, _KyronWindow
from eren.ai.config import AIConfig
from eren.ai.runtime import AIRuntime, RuntimeState, RuntimeStatus
from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.handler import RequestHandler
from eren.core.facade import ErenFacade
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory
from tests.qt_app import APPLICATION


def pump(condition: Callable[[], bool], seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        APPLICATION.processEvents()
        if condition():
            return True
        threading.Event().wait(0.005)
    return condition()


class Visibility:
    """Assistant stand-in recording ``set_window_visible`` calls and how long each took."""

    def __init__(self, runtime: AIRuntime | None = None) -> None:
        self.calls: list[bool] = []
        self.durations: list[float] = []
        self._runtime = runtime

    def set_window_visible(self, visible: bool) -> None:
        began = time.perf_counter()
        if self._runtime is not None:
            self._runtime.set_visible(visible)
        self.durations.append(time.perf_counter() - began)
        self.calls.append(visible)


@pytest.fixture
def manager() -> Iterator[Callable[[object], WindowManager]]:
    made: list[WindowManager] = []

    def make(assistant: object) -> WindowManager:
        windows = WindowManager(assistant)  # type: ignore[arg-type]
        windows.window = _KyronWindow()
        windows.window.show()
        made.append(windows)
        return windows

    yield make
    for windows in made:
        if windows.window is not None:
            windows.window.close_handler = None
            windows.window.close()
            windows.window.deleteLater()


# -- T-25 ------------------------------------------------------------------------------------------------------

def test_t25_minimized_is_visible_and_x_and_rest_close_the_gate(manager) -> None:
    seen = Visibility()
    windows = manager(seen)
    windows.window.setWindowState(Qt.WindowState.WindowMinimized)  # minimize: still visible
    APPLICATION.processEvents()
    assert seen.calls == []

    def tray_close() -> bool:  # the tray's close handler: rest() hides the window (SY-003)
        windows.hide_window()
        return True

    windows.set_close_handler(tray_close)
    windows.window.close()  # X
    assert seen.calls == [False]
    windows.show_window()  # tray icon, tray menu, or a second KYRON start
    assert seen.calls == [False, True]
    windows.hide_window()  # Rest (the tray's rest() calls hide_window)
    assert seen.calls == [False, True, False]


def test_t25_without_runtime_support_the_window_manager_still_works(manager) -> None:
    windows = manager(object())  # an assistant without set_window_visible
    windows.hide_window()
    windows.show_window()


# -- T-26 ------------------------------------------------------------------------------------------------------

def test_t26_hide_returns_within_5_ms_and_closes_the_blocked_raw_socket(manager) -> None:
    fake = FakeOllama(listen=False)
    fake.load_gate = threading.Event()
    rt = AIRuntime(config_loader=lambda: AIConfig(base_url=fake.base_url), server_factory=FakeServerFactory(fake))
    try:
        seen = Visibility(rt)
        windows = manager(seen)
        rt.start()
        assert pump(lambda: rt.status().state is RuntimeState.LOADING and rt._slot._socket is not None)  # noqa: SLF001
        time.sleep(0.05)
        windows.hide_window()
        assert seen.calls == [False] and seen.durations[0] < 0.005
        assert rt._slot._socket is None  # noqa: SLF001 - closed by the call itself
        assert pump(lambda: rt.status().state is RuntimeState.DEFERRED, 1)
    finally:
        fake.load_gate.set()
        rt.stop()
        fake.stop()


# -- T-14 through the bridge --------------------------------------------------------------------------------------

def test_t14_status_texts_reach_the_detail_line_only_through_the_bridge_signal() -> None:
    fake = FakeOllama()
    fake.models = ["qwen2.5:7b"]
    rt = AIRuntime(config_loader=lambda: AIConfig(base_url=fake.base_url, models={"chat": "qwen2.5:7b"}),
                   server_factory=FakeServerFactory(fake))
    facade = ErenFacade(RequestHandler(Brain(KnowledgeBase())), runtime=rt)
    window = MainWindow(assistant=facade)
    try:
        emitted: list[object] = []
        window.bridge.ai_status_changed.connect(emitted.append)
        facade.start()
        expected = RuntimeStatus(RuntimeState.AVAILABLE, "qwen2.5:7b", True).text
        assert pump(lambda: window.ai_core.detail.text() == expected)
        assert emitted and all(isinstance(s, RuntimeStatus) for s in emitted)
        assert "llama3.2:3b" not in window.ai_core.detail.text()
    finally:
        facade.stop()
        window.deleteLater()
        fake.stop()


def test_t14_without_a_runtime_the_detail_line_is_unchanged() -> None:
    from desktop.ui.main_window import CONNECTED_DETAIL
    facade = ErenFacade(RequestHandler(Brain(KnowledgeBase())))
    window = MainWindow(assistant=facade)
    try:
        assert facade.ai_status() is None and window.ai_core.detail.text() == CONNECTED_DETAIL
    finally:
        window.deleteLater()


# -- T-02 --------------------------------------------------------------------------------------------------------

def test_t02_a_second_kyron_start_never_creates_the_runtime(monkeypatch) -> None:
    created: list[object] = []

    class Second:
        def acquire(self) -> bool:
            return False

        def ask_running_to_show(self) -> bool:
            return True

        def release(self) -> None:
            return None

    def no_runtime(*args: object, **kwargs: object) -> None:
        created.append(1)
        raise AssertionError("a second start created the AI runtime")

    monkeypatch.setattr(main_module, "QApplication", lambda arguments: APPLICATION)
    monkeypatch.setattr(main_module, "SingleInstance", Second)
    monkeypatch.setattr("eren.core.facade.AIRuntime", no_runtime)
    monkeypatch.setattr("eren.ai.runtime.AIRuntime.__init__", no_runtime)
    assert main_module.main([]) == 0
    assert created == []
