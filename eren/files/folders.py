"""The folders the user chose to index (Owner decision F-6; M5).

Saved in ``%LOCALAPPDATA%\\KYRON\\files\\folders.json``. Empty by default:
nothing is indexed until the user adds a folder. Drive roots are refused (no
whole-drive scanning), as are missing folders, links and junctions. In KYRON Web,
the original KYRON's folders and any folder around them are refused too.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from shared.configuration.original_guard import PathIsolationError, guard_is_active, refuse_original_folder
from shared.storage.safe_file import Items, ProtectedFile

_LOGGER = logging.getLogger(__name__)

FORMAT = "kyron-file-folders"
ORIGINAL_FOLDER = (
    "That folder belongs to the original KYRON, contains it, or cannot be checked, so it is not searched."
)


def default_files_root() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\files`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "files"


class FolderError(ValueError):
    """A folder cannot be added or removed; the message is safe to show (no path)."""


def store_content(folders: tuple[str, ...]) -> bytes:
    """Return the content of a folder list with ``folders``."""
    return json.dumps({"format": FORMAT, "folders": list(folders)}, indent=1).encode("utf-8")


def parse_folders(content: bytes) -> tuple[str, ...]:
    """Return the folders in a folder list's ``content``.

    Raises:
        ValueError: If it is malformed.
    """
    data = json.loads(content.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unexpected format")
    folders = data.get("folders")
    if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
        raise ValueError("folders must be a list of strings")
    return tuple(folders)


class FolderStore:
    """Load, validate and save the list of folders to index."""

    def __init__(self, path: Path, *, protected: ProtectedFile | None = None) -> None:
        """Use the JSON file at ``path``; nothing is read until ``load``.

        ``protected`` (KYRON Web) saves the file with its recovery files, and takes removed folders out of them.
        """
        self.path = path
        self._protected = protected

    def read(self) -> tuple[str, ...]:
        """Return the folders of an existing file, and change nothing.

        Raises:
            OSError, ValueError: If it is unreadable or malformed.
        """
        return parse_folders(self.path.read_text(encoding="utf-8").encode("utf-8"))

    def load(self) -> tuple[str, ...]:
        """Return the saved folders; a missing file is empty, an unreadable one is moved aside."""
        if not self.path.exists():
            return ()
        try:
            return self.read()
        except (OSError, ValueError) as error:
            _LOGGER.warning("Folder list unreadable (%s); moved aside.", type(error).__name__)
            try:
                os.replace(self.path, self.path.with_suffix(".corrupt"))
            except OSError:
                _LOGGER.exception("Folder list could not be moved aside.")
            return ()

    def save(self, folders: tuple[str, ...]) -> None:
        """Write the folder list atomically.

        Raises:
            OSError: If the file cannot be written.
        """
        content = store_content(folders)
        if self._protected is not None:
            before = self.read() if self.path.exists() else ()
            forget: Items = [{"folder": folder} for folder in before if folder not in folders]
            self._protected.save(content, forget)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(content.decode("utf-8"), encoding="utf-8")
        os.replace(temporary, self.path)


def validate_folder(folder: str) -> str:
    """Return the normalized absolute folder, or raise ``FolderError``.

    Raises:
        FolderError: If the folder is empty, relative, missing, a link or
            junction, a drive root, or (KYRON Web) not certainly separate from
            the original KYRON.
    """
    if not folder or not folder.strip():
        raise FolderError("No folder was given.")
    path = Path(folder.strip())
    if not path.is_absolute():
        raise FolderError("The folder must be a full path.")
    refuse_original_kyron(str(path))
    if path.is_symlink() or path.is_junction():
        raise FolderError("Linked folders are not indexed.")
    if not path.is_dir():
        raise FolderError("That folder does not exist.")
    normalized = os.path.normpath(str(path))
    if Path(normalized) == Path(Path(normalized).anchor):
        raise FolderError("Whole drives are not indexed. Choose a folder inside the drive.")
    return normalized


def refuse_original_kyron(folder: str) -> None:
    """In KYRON Web, refuse a folder from which a search could reach the original KYRON.

    Does nothing while the guard is off, as in KYRON Desktop.

    Raises:
        FolderError: If the folder is the original's, contains it, or cannot be checked.
    """
    if not guard_is_active():
        return
    try:
        refuse_original_folder(folder)
    except PathIsolationError:
        raise FolderError(ORIGINAL_FOLDER) from None
