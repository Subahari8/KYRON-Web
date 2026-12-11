"""Compact "Find files" section for Home (M5, Owner decisions F-2, F-6, F-8; ADR-011 D12).

Rewritten from KYRON ``ui/widgets/search_bar.py``, ``search_results.py`` and
``status_panel.py`` (``7485b60``). Presentation and user requests only: it
shows the index status, the chosen folders and search results (metadata
only), and turns the controls into signals. It opens no file, launches
nothing and calls nothing in EREN; the shell connects the signals to the
facade through the bridge.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from eren.core.contracts import FileRecord, IndexState, IndexStatus, SearchResult

LIST_HEIGHT = 120
NO_FOLDERS = "No folders added yet. Add a folder, then Re-index."
EMPTY_QUERY = "Type part of a file name."
NO_MATCHES = "No matching files."
PLACEHOLDER = "Search indexed file names"


def format_size(size: int) -> str:
    """Return ``size`` bytes as a short text such as ``1.4 MB``."""
    value = float(size)
    for unit in ("bytes", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{int(value)} bytes" if unit == "bytes" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def describe(record: FileRecord) -> str:
    """Return one result line: name, folder, size (or "folder") and modified time."""
    modified = datetime.fromtimestamp(record.modified_time).strftime("%Y-%m-%d %H:%M")
    size = "folder" if record.is_directory else format_size(record.size)
    return f"{record.name}  —  {record.parent}  ·  {size}  ·  {modified}"


def status_text(status: IndexStatus) -> str:
    """Return the index status line."""
    if status.state is IndexState.NOT_STARTED:
        return "File search is not running."
    if status.state is IndexState.STOPPED:
        return "File search has stopped."
    if status.state is IndexState.INDEXING:
        return f"Indexing… {status.scanned:,} items so far."
    if not status.folders:
        return NO_FOLDERS
    folders = "folder" if len(status.folders) == 1 else "folders"
    return f"{status.indexed:,} items indexed in {len(status.folders)} {folders}."


class FileSearchPanel(QFrame):
    """Search box, results, index status and folder controls."""

    search_requested = pyqtSignal(str)
    add_folder_requested = pyqtSignal(str)
    remove_folder_requested = pyqtSignal(str)
    reindex_requested = pyqtSignal()

    def __init__(self, folder_chooser: Callable[[QWidget], str] | None = None) -> None:
        """Build the empty panel.

        Args:
            folder_chooser: Returns the folder the user picked, or ``""``;
                defaults to the standard folder dialog (replaceable in tests).
        """
        super().__init__()
        self.setProperty("kyronSurface", "panel")
        self._choose = folder_chooser or (
            lambda parent: QFileDialog.getExistingDirectory(parent, "Choose a folder to index")
        )
        self._pending_search: int | None = None

        heading = QLabel("Find files")
        heading.setProperty("kyronRole", "heading")
        self.status = QLabel(NO_FOLDERS)
        self.status.setProperty("kyronRole", "secondary")
        self.message = QLabel("")
        self.message.setProperty("kyronRole", "muted")
        self.message.setWordWrap(True)

        self.query = QLineEdit()
        self.query.setPlaceholderText(PLACEHOLDER)
        self.query.setMaxLength(2000)
        self.query.setAccessibleName("Search indexed file names")
        self.query.returnPressed.connect(self.request_search)
        self.search_button = self._button("Search", self.request_search)

        self.folders = QComboBox()
        self.folders.setAccessibleName("Indexed folders")
        self.folders.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.folders.setMinimumContentsLength(20)
        self.add_button = self._button("Add folder…", self.request_add)
        self.remove_button = self._button("Remove", self.request_remove)
        self.reindex_button = self._button("Re-index", self.reindex_requested.emit)

        self.results = QListWidget()
        self.results.setFixedHeight(LIST_HEIGHT)
        self.results.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setWordWrap(False)
        self.results.setAccessibleName("Search results")
        self.summary = QLabel("")
        self.summary.setProperty("kyronRole", "muted")

        top = QHBoxLayout()
        top.addWidget(heading)
        top.addStretch()
        top.addWidget(self.status)
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        search_row.addWidget(self.query, 1)
        search_row.addWidget(self.search_button)
        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        folder_row.addWidget(self.folders, 1)
        for button in (self.add_button, self.remove_button, self.reindex_button):
            folder_row.addWidget(button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        layout.addLayout(top)
        layout.addLayout(search_row)
        layout.addWidget(self.results)
        layout.addWidget(self.summary)
        layout.addLayout(folder_row)
        layout.addWidget(self.message)
        self.show_status(IndexStatus(IndexState.IDLE))

    # -- user requests -------------------------------------------------------------

    def request_search(self) -> None:
        """Emit the search text, or show a hint if it is blank."""
        text = self.query.text().strip()
        if not text:
            self.summary.setText(EMPTY_QUERY)
            return
        self.summary.setText("Searching…")
        self.search_requested.emit(text)

    def request_add(self) -> None:
        """Ask the user for a folder and emit it."""
        folder = self._choose(self)
        if folder:
            self.add_folder_requested.emit(folder)

    def request_remove(self) -> None:
        """Emit the folder selected in the list."""
        folder = self.folders.currentText()
        if folder:
            self.remove_folder_requested.emit(folder)

    def expect_search(self, search_id: int | None) -> None:
        """Remember the newest search so older results are ignored."""
        self._pending_search = search_id

    # -- display (Qt main thread only) ------------------------------------------------

    def show_status(self, status: IndexStatus) -> None:
        """Display the index status and the folder list."""
        self.status.setText(status_text(status))
        self.message.setText(status.message or ("Indexing stopped at the 200,000-entry limit."
                                                if status.capped and not status.message else ""))
        current = tuple(self.folders.itemText(i) for i in range(self.folders.count()))
        if current != status.folders:
            selected = self.folders.currentText()
            self.folders.clear()
            self.folders.addItems(list(status.folders))
            if selected in status.folders:
                self.folders.setCurrentText(selected)
        running = status.state in (IndexState.IDLE, IndexState.INDEXING)
        idle = status.state is IndexState.IDLE
        self.add_button.setEnabled(idle)
        self.remove_button.setEnabled(idle and bool(status.folders))
        self.reindex_button.setEnabled(idle and bool(status.folders))
        self.search_button.setEnabled(running)

    def show_result(self, result: SearchResult) -> None:
        """Display ``result`` unless a newer search is pending."""
        if result.search_id and self._pending_search is not None and result.search_id != self._pending_search:
            return
        self.results.clear()
        if result.error:
            self.summary.setText(result.error)
            return
        self.results.addItems([describe(record) for record in result.records])
        if result.total == 0:
            self.summary.setText(NO_MATCHES)
        elif result.truncated:
            self.summary.setText(f"Showing {len(result.records)} of {result.total:,} matches.")
        else:
            self.summary.setText(f"{result.total:,} match{'es' if result.total != 1 else ''}.")

    def _button(self, text: str, slot: Callable[[], None]) -> QPushButton:
        button = QPushButton(text)
        button.setProperty("kyronRole", "action")
        button.clicked.connect(lambda _checked=False: slot())
        return button
