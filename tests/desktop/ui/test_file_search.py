"""Find files panel tests (M5): display and user requests only; metadata only; no file opening.

Carries the intent of KYRON ``tests/test_search_bar.py`` and ``test_search_results.py`` (7485b60).
"""

from __future__ import annotations

import ast
from pathlib import Path

from desktop.ui.file_search import (
    EMPTY_QUERY,
    NO_FOLDERS,
    NO_MATCHES,
    FileSearchPanel,
    describe,
    format_size,
    status_text,
)
from eren.core.contracts import FileRecord, IndexState, IndexStatus, SearchResult
from tests.qt_app import APPLICATION

REPO_ROOT = Path(__file__).resolve().parents[3]
RECORD = FileRecord("Report.pdf", r"C:\Docs\Report.pdf", r"C:\Docs", ".pdf", 2048, 1_700_000_000.0, False)


def test_empty_panel_says_no_folders() -> None:
    panel = FileSearchPanel()

    assert panel.status.text() == NO_FOLDERS
    assert not panel.remove_button.isEnabled() and not panel.reindex_button.isEnabled()
    assert APPLICATION is not None


def test_status_texts() -> None:
    assert status_text(IndexStatus(IndexState.INDEXING, scanned=12_345)) == "Indexing… 12,345 items so far."
    assert status_text(IndexStatus(IndexState.IDLE, folders=("C:\\a",), indexed=1_000)) == (
        "1,000 items indexed in 1 folder."
    )
    assert status_text(IndexStatus(IndexState.STOPPED)) == "File search has stopped."


def test_status_lists_folders_and_enables_buttons() -> None:
    panel = FileSearchPanel()

    panel.show_status(IndexStatus(IndexState.IDLE, folders=("C:\\a", "C:\\b"), indexed=5, message="Folder added."))

    assert [panel.folders.itemText(i) for i in range(panel.folders.count())] == ["C:\\a", "C:\\b"]
    assert panel.remove_button.isEnabled() and panel.reindex_button.isEnabled()
    assert panel.message.text() == "Folder added."
    panel.show_status(IndexStatus(IndexState.INDEXING, folders=("C:\\a",)))
    assert not panel.add_button.isEnabled() and not panel.reindex_button.isEnabled()
    assert panel.search_button.isEnabled()


def test_blank_search_shows_a_hint_and_emits_nothing() -> None:
    panel = FileSearchPanel()
    seen: list[str] = []
    panel.search_requested.connect(seen.append)

    panel.query.setText("   ")
    panel.request_search()

    assert seen == [] and panel.summary.text() == EMPTY_QUERY


def test_search_emits_the_trimmed_text() -> None:
    panel = FileSearchPanel()
    seen: list[str] = []
    panel.search_requested.connect(seen.append)

    panel.query.setText("  report ")
    panel.search_button.click()

    assert seen == ["report"]


def test_add_and_remove_emit_folders() -> None:
    panel = FileSearchPanel(folder_chooser=lambda _parent: "C:\\Chosen")
    added: list[str] = []
    removed: list[str] = []
    reindex: list[bool] = []
    panel.add_folder_requested.connect(added.append)
    panel.remove_folder_requested.connect(removed.append)
    panel.reindex_requested.connect(lambda: reindex.append(True))
    panel.show_status(IndexStatus(IndexState.IDLE, folders=("C:\\Chosen",), indexed=1))

    panel.add_button.click()
    panel.remove_button.click()
    panel.reindex_button.click()

    assert added == ["C:\\Chosen"] and removed == ["C:\\Chosen"] and reindex == [True]


def test_cancelled_folder_dialog_emits_nothing() -> None:
    panel = FileSearchPanel(folder_chooser=lambda _parent: "")
    added: list[str] = []
    panel.add_folder_requested.connect(added.append)

    panel.request_add()

    assert added == []


def test_results_show_metadata_and_truncation() -> None:
    panel = FileSearchPanel()
    panel.expect_search(3)

    panel.show_result(SearchResult(3, (RECORD,), total=250))

    assert panel.results.count() == 1
    assert panel.results.item(0).text() == describe(RECORD)
    assert "Report.pdf" in describe(RECORD) and "2.0 KB" in describe(RECORD)
    assert panel.summary.text() == "Showing 1 of 250 matches."


def test_no_matches_error_and_stale_results() -> None:
    panel = FileSearchPanel()
    panel.expect_search(5)

    panel.show_result(SearchResult(4, (RECORD,), total=1))  # an older search: ignored
    assert panel.results.count() == 0
    panel.show_result(SearchResult(5, (), total=0))
    assert panel.summary.text() == NO_MATCHES
    panel.show_result(SearchResult(0, (), total=0, error="File search is not available right now."))
    assert panel.summary.text() == "File search is not available right now."


def test_sizes() -> None:
    assert format_size(512) == "512 bytes"
    assert format_size(1536) == "1.5 KB"
    assert format_size(5 * 1024**3) == "5.0 GB"


def test_panel_opens_nothing_and_calls_nothing_in_eren() -> None:
    tree = ast.parse((REPO_ROOT / "desktop" / "ui" / "file_search.py").read_text(encoding="utf-8"))
    names = {getattr(n, "attr", None) or getattr(n, "id", None) for n in ast.walk(tree)}
    imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}

    assert names.isdisjoint({"startfile", "openUrl", "QDesktopServices", "QProcess", "system", "search_files",
                             "add_index_folder", "reindex_files", "itemDoubleClicked", "itemActivated"})
    assert {m for m in imports if m.startswith("eren")} == {"eren.core.contracts"}
