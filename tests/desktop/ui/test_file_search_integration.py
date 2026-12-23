"""M5 desktop integration: Find files panel -> bridge -> facade -> results on the Qt main thread."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from desktop.system.startup_manager import StartupManager
from desktop.ui.file_search import FileSearchPanel
from desktop.ui.main_window import MainWindow
from eren.core.facade import ErenFacade, create_default_facade
from eren.files.scanner import ScanReport
from eren.files.service import WORKER_NAME as INDEX_WORKER
from shared.contracts.files import FileRecord
from tests.desktop.system.startup_support import FakeApp, RecordingTheme, RecordingWindows, make_context
from tests.desktop.ui.test_eren_integration import _wait_for
from tests.eren.files.support import make_tree, snapshot
from tests.qt_app import APPLICATION


@pytest.fixture
def shell(tmp_path: Path) -> Iterator[tuple[MainWindow, ErenFacade]]:
    facade = create_default_facade(files_root=tmp_path / "files")
    window = MainWindow(assistant=facade)
    facade.start()
    yield window, facade
    facade.stop()
    window.close()
    window.deleteLater()
    APPLICATION.processEvents()


def test_home_shows_the_find_files_section_only_with_eren(shell: tuple[MainWindow, ErenFacade]) -> None:
    window, _ = shell

    assert isinstance(window.file_panel, FileSearchPanel)
    assert window.page("Home").file_panel is window.file_panel  # type: ignore[attr-defined]
    assert MainWindow().file_panel is None


def test_add_folder_reindex_and_search_end_to_end(shell: tuple[MainWindow, ErenFacade], tmp_path: Path) -> None:
    window, _ = shell
    panel = window.file_panel
    assert panel is not None and window.bridge is not None
    tree = tmp_path / "tree"
    make_tree(tree)
    before = snapshot(tree)
    threads: list[threading.Thread] = []
    window.bridge.search_result_ready.connect(lambda _r: threads.append(threading.current_thread()))
    panel._choose = lambda _parent: str(tree)  # noqa: SLF001 - replace the folder dialog

    assert _wait_for(lambda: panel.status.text().startswith("No folders"))
    panel.add_button.click()
    assert _wait_for(lambda: panel.folders.count() == 1)
    panel.reindex_button.click()
    assert _wait_for(lambda: panel.status.text() == "8 items indexed in 1 folder.")
    panel.query.setText("report")
    panel.request_search()

    assert _wait_for(lambda: panel.results.count() == 2)
    assert panel.summary.text() == "2 matches."
    assert threads and all(t is threading.main_thread() for t in threads)
    assert snapshot(tree) == before


def test_refused_folder_shows_a_message(shell: tuple[MainWindow, ErenFacade]) -> None:
    window, _ = shell
    panel = window.file_panel
    assert panel is not None
    panel._choose = lambda _parent: "C:\\"  # noqa: SLF001
    assert _wait_for(lambda: panel.add_button.isEnabled())  # enabled once the folder list is loaded

    panel.add_button.click()

    assert _wait_for(lambda: panel.message.text().startswith("Whole drives are not indexed"))
    assert panel.folders.count() == 0


def test_home_scrolls_instead_of_squeezing_at_the_minimum_window(shell: tuple[MainWindow, ErenFacade]) -> None:
    """Structural guarantees only: the test environment's offscreen Qt has no fonts, so pixel
    widths differ from Windows. The visual check uses real fonts (implementation report)."""
    from PyQt6.QtCore import Qt

    from desktop.ui.main_window import MINIMUM_HEIGHT, MINIMUM_WIDTH

    window, _ = shell
    window.resize(MINIMUM_WIDTH, MINIMUM_HEIGHT)
    window.show()
    APPLICATION.processEvents()
    home = window.page("Home")
    scroll = home.scroll  # type: ignore[attr-defined]
    content = scroll.widget()

    assert scroll.widgetResizable()
    assert scroll.horizontalScrollBarPolicy() is Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert window.ai_core.detail.wordWrap()
    assert window.file_panel is not None
    assert window.file_panel.results.textElideMode() is Qt.TextElideMode.ElideMiddle
    assert content.height() >= content.minimumSizeHint().height()  # scrolls instead of squeezing


def test_startup_composes_file_discovery_and_shutdown_stops_it(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]))

    manager.start()
    assert any(t.name == INDEX_WORKER and t.is_alive() for t in threading.enumerate())
    app.aboutToQuit.emit()

    assert not any(t.name == INDEX_WORKER and t.is_alive() for t in threading.enumerate())


def test_closing_the_desktop_during_a_reindex_keeps_the_previous_index(tmp_path: Path) -> None:
    """Index, close during a new re-index with a folder change waiting, start again: the old index is there."""
    make_tree(tmp_path / "tree")
    (tmp_path / "second").mkdir()
    entered = threading.Event()

    def endless_scan(folder: str, *, should_stop: Callable[[], bool], report: ScanReport,
                     **_kwargs: object) -> Iterator[FileRecord]:
        yield FileRecord("invented.txt", folder + "\\invented.txt", folder, ".txt", 1, 1.0, False)
        entered.set()
        while not should_stop():
            time.sleep(0.005)
        report.stopped = True

    def desktop() -> tuple[FakeApp, ErenFacade]:
        app = FakeApp()
        facade = create_default_facade(files_root=tmp_path / "files")
        StartupManager(make_context(tmp_path, app), theme_manager=RecordingTheme([], lambda: None),
                       window_manager=RecordingWindows([]), assistant=facade).start()
        return app, facade

    app, facade = desktop()
    facade.add_index_folder(str(tmp_path / "tree"))
    facade.reindex_files()
    assert _wait_for(lambda: facade.file_status().indexed == 8)
    facade._files._scan = endless_scan  # type: ignore[union-attr]  # noqa: SLF001
    facade.reindex_files()
    assert entered.wait(5)
    facade.add_index_folder(str(tmp_path / "second"))
    began = time.monotonic()
    app.aboutToQuit.emit()
    assert time.monotonic() - began < 2
    assert not any(t.name == INDEX_WORKER for t in threading.enumerate())
    assert not facade.reindex_files()

    app, facade = desktop()
    try:
        assert _wait_for(lambda: facade.file_status().indexed == 8)
        assert facade.file_status().folders == (str(tmp_path / "tree"),)
    finally:
        app.aboutToQuit.emit()
