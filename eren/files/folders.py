"""The folders the user chose to index (Owner decision F-6; M5).

Saved in ``%LOCALAPPDATA%\\KYRON\\files\\folders.json``. Empty by default:
nothing is indexed until the user adds a folder. Drive roots are refused (no
whole-drive scanning), as are missing folders, links and junctions.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

FORMAT = "kyron-file-folders"


def default_files_root() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\files`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "files"


class FolderError(ValueError):
    """A folder cannot be added or removed; the message is safe to show (no path)."""


class FolderStore:
    """Load, validate and save the list of folders to index."""

    def __init__(self, path: Path) -> None:
        """Use the JSON file at ``path``; nothing is read until ``load``."""
        self.path = path

    def load(self) -> tuple[str, ...]:
        """Return the saved folders; a missing file is empty, an unreadable one is moved aside."""
        if not self.path.exists():
            return ()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("format") != FORMAT:
                raise ValueError("unexpected format")
            folders = data.get("folders")
            if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
                raise ValueError("folders must be a list of strings")
            return tuple(folders)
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
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": FORMAT, "folders": list(folders)}, indent=1), encoding="utf-8")
        os.replace(temporary, self.path)


def validate_folder(folder: str) -> str:
    """Return the normalized absolute folder, or raise ``FolderError``.

    Raises:
        FolderError: If the folder is empty, relative, missing, a link or
            junction, or a drive root.
    """
    if not folder or not folder.strip():
        raise FolderError("No folder was given.")
    path = Path(folder.strip())
    if not path.is_absolute():
        raise FolderError("The folder must be a full path.")
    if path.is_symlink() or path.is_junction():
        raise FolderError("Linked folders are not indexed.")
    if not path.is_dir():
        raise FolderError("That folder does not exist.")
    normalized = os.path.normpath(str(path))
    if Path(normalized) == Path(Path(normalized).anchor):
        raise FolderError("Whole drives are not indexed. Choose a folder inside the drive.")
    return normalized
