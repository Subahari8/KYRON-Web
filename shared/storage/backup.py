"""Whole-folder backups that are checked before they count (KYRON Web M3).

One backup is one new folder in a destination: ``KYRON_WEB_BACKUP_<date>-<time>`` with ``files`` (the copy) and
``manifest.json`` (every file with its size, SHA-256, time and marks, every folder, and a checksum of the list
itself, authenticated with KYRON Web's own key). It is built under a name ending in ``.incomplete``, read back completely and compared, and only then
renamed. So a failed or interrupted backup never looks like a good one, and no earlier backup is ever changed.

A restore also goes to a new folder only, never over existing files, and is compared with the list again.

Whether a backup is KYRON Web's own is decided by the list's HMAC-SHA256 alone, never by a name. The key is not in the
backup (``eren.core.web_backups`` keeps it sealed elsewhere), so nobody without it can make or change a list that is
believed, and the list fixes every file. Nothing else in a backup is used before that check. An **older** real
backup put in the place of a newer one is still real: the list of backups shows when each one was made. A program
that runs as the same user can use the key; against that this is no protection.

Backups and restored folders are open to the user, SYSTEM and Administrators only, whatever the folder above
allows. The rules of single files are not recorded: KYRON Web has one rule for everything. Times of last
change and the marks read-only, hidden and system are kept; other times are not. Backups are not encrypted.
"""

from __future__ import annotations

import ctypes
import hashlib
import hmac
import json
import os
import re
import shutil
import stat
from collections.abc import Callable, Iterator
from ctypes import wintypes
from datetime import datetime
from pathlib import Path, PurePosixPath

from shared.configuration.folder_permissions import check_private, make_private_folder
from shared.configuration.original_guard import PathIsolationError
from shared.storage.safe_file import write_safely

FORMAT, FORMAT_VERSION = "kyron-web-backup", 1
PREFIX, INCOMPLETE = "KYRON_WEB_BACKUP_", ".incomplete"
_NAME = re.compile(r"KYRON_WEB_BACKUP_\d{8}-\d{6}(?:-\d+)?", re.ASCII)
_KEPT_MARKS = stat.FILE_ATTRIBUTE_READONLY | stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
_CONTEXT = b"KYRON Web backup list 1\n"  # so that the key's signature for a list is good for nothing else
_PIECE = 1024 * 1024
_SPARE = 100 * 1024 * 1024  # what must stay free on the drive


class BackupError(RuntimeError):
    """The backup or restore was not made; the message is safe to show and names no folder outside the backup."""


def create(source: Path, destination: Path, leave_out: Callable[[str], bool], key: bytes) -> Path:
    """Copy ``source`` to a new backup in ``destination``, compare it and return its folder.

    Args:
        source: The folder to copy; nothing may be changing it.
        destination: An existing folder outside ``source``. Both must be closed to other accounts.
        leave_out: Gets a path below ``source`` (with ``/``) and says whether it, and all below it, is left out.
        key: Authenticates the list.

    Raises:
        BackupError: If the copy could not be made or is not exact. Nothing is left of it.
    """
    source, destination = source.resolve(), destination.resolve()
    if not destination.is_dir():
        raise BackupError("The backup folder does not exist or cannot be reached.")
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise BackupError("The backup folder and the folder to back up must be apart from each other.")
    check_folder(destination)
    try:
        check_private(source)
    except PathIsolationError as error:
        raise BackupError(str(error)) from None
    remove_incomplete(destination)
    final = _free(destination)
    building = final.with_name(final.name + INCOMPLETE)
    try:
        folders, files = _listed(source, leave_out)
        if shutil.disk_usage(destination).free < sum(info.st_size for info in files.values()) + _SPARE:
            raise BackupError("There is not enough free space for the backup.")
        make_private_folder(building)
        entries = _copy(_long(source), _long(building / "files"), folders, files)
        body = {"format": FORMAT, "format_version": FORMAT_VERSION, "made": datetime.now().astimezone().isoformat(),
                "folders": {name: _marks(info) for name, info in folders.items()}, "files": entries}
        _write_manifest(building, body, key)
        problems = verify(building, key)
        if problems:
            raise BackupError(f"The copy is not exact ({problems[0]}).")
        os.rename(building, final)
    except (OSError, RuntimeError) as error:  # PathIsolationError is a RuntimeError or an OSError
        _remove(building)
        if isinstance(error, BackupError):
            raise
        raise BackupError(f"The backup could not be made ({type(error).__name__}).") from error
    except BaseException:
        _remove(building)
        raise
    return final


def check_folder(destination: Path) -> None:
    """Refuse a backup folder that other accounts can use: they could exchange or remove whole backups there.

    Raises:
        BackupError: If so, or if it cannot be judged.
    """
    try:
        check_private(destination, everything=False)
    except PathIsolationError as error:
        raise BackupError(f"The backup folder cannot be used. {error}") from None


def authenticate(backup: Path, key: bytes) -> str:
    """Return when ``backup`` was made, if it is KYRON Web's own and closed to other accounts. Its files are not read.

    Raises:
        BackupError: If it is not; nothing in it may be used or changed then.
    """
    try:
        check_private(backup)
    except PathIsolationError as error:
        raise BackupError(str(error).rstrip(".")) from None
    return str(_read_manifest(backup, key)["made"])


def verify(backup: Path, key: bytes) -> list[str]:
    """Authenticate ``backup`` and compare every file with its list; return what is wrong, nothing if all is well."""
    try:
        authenticate(backup, key)
        body = _read_manifest(backup, key)
    except BackupError as error:
        return [str(error)]
    return _compare(_long(backup / "files"), body)


def restore(backup: Path, target: Path, key: bytes, finish: Callable[[Path], None] = lambda _folder: None) -> None:
    """Check ``backup`` and copy it to the new folder ``target``.

    ``finish`` may still change the copy, for example take forgotten data out, before it gets its name.

    Raises:
        BackupError: If the backup is damaged, ``target`` exists, or the copy is not exact. Nothing is left then.
    """
    target = Path(os.path.abspath(target))
    if target.exists():
        raise BackupError("The folder to restore to exists already. A restore never writes over existing files.")
    if not target.parent.is_dir() or target.is_relative_to(backup.resolve()):
        raise BackupError("The place to restore to cannot be used.")
    problems = verify(backup, key)
    if problems:
        raise BackupError(f"This backup is damaged or not authentic ({'; '.join(problems[:5])}). Nothing was restored.")
    body = _read_manifest(backup, key)
    building = target.with_name(target.name + INCOMPLETE)
    if building.exists():
        raise BackupError("An earlier restore to this place was interrupted. Delete its incomplete folder first.")
    try:
        make_private_folder(building)
        source, place = _long(backup / "files"), _long(building)
        folders, files = _listed(source, lambda _name: False)
        _copy(source, place, folders, files)
        problems = _compare(place, body)
        if problems:
            raise BackupError(f"The restored copy is not exact ({problems[0]}).")
        finish(building)
        check_private(building)
        os.rename(building, target)
    except (OSError, RuntimeError) as error:
        _remove(building)
        if isinstance(error, BackupError):
            raise
        raise BackupError(f"The backup could not be restored ({type(error).__name__}).") from error
    except BaseException:
        _remove(building)
        raise


def find(destination: Path) -> list[Path]:
    """Return KYRON Web's finished backups in ``destination``, the newest first.

    Raises:
        OSError: If the destination cannot be read now.
    """
    with os.scandir(destination) as entries:
        names = [entry.name for entry in entries if _NAME.fullmatch(entry.name) and _is_real_folder(entry)]
    return [destination / name for name in sorted(names, key=_order, reverse=True)]


def remove_incomplete(destination: Path) -> None:
    """Remove what an interrupted backup left; it was never a backup, but it may hold personal data.

    Raises:
        OSError: If the destination cannot be read or something cannot be removed.
    """
    with os.scandir(destination) as entries:
        names = [entry.name for entry in entries if entry.name.endswith(INCOMPLETE)
                 and _NAME.fullmatch(entry.name.removesuffix(INCOMPLETE)) and _is_real_folder(entry)]
    for name in names:
        _remove(destination / name)
        if (destination / name).exists():
            raise OSError("an incomplete backup is in use")


def replace_files(backup: Path, contents: dict[str, bytes], key: bytes) -> None:
    """Give files of ``backup`` a new content, and its list the new checksums.

    The list is written first and names both checksums, so an interruption at any moment is recognised and the
    same call finishes the work. A file that was damaged before keeps its old checksum: the damage stays visible.

    Raises:
        BackupError: If the list is damaged or not authentic.
        OSError: If a file cannot be written.
    """
    body = _read_manifest(backup, key)
    changing = {}
    for name, content in contents.items():
        entry, file = body["files"].get(name), _long(backup / "files" / name)
        now = _sha(file) if file.exists() else None
        if entry is None and now is None:
            entry = body["files"][name] = {"mtime": 0, "marks": 0}
        if entry is not None and (now is None or now in (entry.get("sha256"), entry.get("before"))):
            entry.update(size=len(content), sha256=hashlib.sha256(content).hexdigest(), before=now)
            changing[name] = entry
    _write_manifest(backup, body, key)
    for name, content in contents.items():
        write_safely(_long(backup / "files" / name), content)
    for name, entry in changing.items():
        entry["mtime"] = (_long(backup / "files" / name)).stat().st_mtime_ns
        del entry["before"]
    _write_manifest(backup, body, key)


# -- the list ------------------------------------------------------------------------------------------


def _signature(text: str, key: bytes) -> str:
    return hmac.new(key, _CONTEXT + text.encode(), hashlib.sha256).hexdigest()


def _write_manifest(backup: Path, body: dict[str, object], key: bytes) -> None:
    text = json.dumps(body, ensure_ascii=True, sort_keys=True)
    data = {"hmac_sha256": _signature(text, key), "list": text}
    write_safely(_long(backup / "manifest.json"), json.dumps(data).encode())


def _read_manifest(backup: Path, key: bytes) -> dict[str, dict]:
    try:
        data = json.loads(_long(backup / "manifest.json").read_bytes())
        if not hmac.compare_digest(_signature(data["list"], key).encode(), str(data["hmac_sha256"]).encode()):
            raise ValueError("not signed with this key")
        body = json.loads(data["list"])
        if body["format"] != FORMAT or body["format_version"] != FORMAT_VERSION:
            raise ValueError("another format")
        if not all(_plain(name) for name in (*body["folders"], *body["files"])):
            raise ValueError("a path that leads elsewhere")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise BackupError("its list is missing, changed or not made by this KYRON Web") from None
    return body


def _plain(name: str) -> bool:
    """Whether ``name`` stays inside the backup."""
    return name == "." or not (set(name) & set(':\\')) and all(part not in ("", ".", "..") for part in name.split("/"))


def _compare(place: Path, body: dict[str, dict]) -> list[str]:
    problems = []
    folders, files = _listed(place, lambda _name: False)
    for name in sorted(set(files) - set(body["files"])) + sorted(set(folders) - set(body["folders"])):
        problems.append(f"not in the list: {name}")
    problems += [f"missing folder: {name}" for name in sorted(set(body["folders"]) - set(folders))]
    for name, entry in sorted(body["files"].items()):
        if name not in files:
            problems.append(f"missing: {name}")
            continue
        try:
            sha = _sha(place / name)
        except OSError:
            problems.append(f"cannot be read: {name}")
            continue
        if sha == entry.get("before"):
            problems.append(f"cleaning was interrupted: {name}")
        elif files[name].st_size != entry["size"] or sha != entry["sha256"]:
            problems.append(f"changed: {name}")
    return problems


# -- copying -------------------------------------------------------------------------------------------


def _listed(root: Path, leave_out: Callable[[str], bool]) -> tuple[dict[str, os.stat_result], dict[str, os.stat_result]]:
    """Return the folders and files below ``root`` by path; a link is refused, not followed."""
    folders, files = {".": os.lstat(root)}, {}

    def walk(folder: Path, before: str) -> Iterator[None]:
        with os.scandir(folder) as entries:
            for entry in sorted(entries, key=lambda e: e.name):
                name = before + entry.name
                if leave_out(name):
                    continue
                info = os.lstat(entry.path)
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise BackupError("The folder contains a link.")
                if stat.S_ISDIR(info.st_mode):
                    folders[name] = info
                    yield from walk(Path(entry.path), name + "/")
                else:
                    files[name] = info

    for _ in walk(root, ""):
        pass
    return folders, files


def _copy(source: Path, target: Path, folders: dict[str, os.stat_result],
          files: dict[str, os.stat_result]) -> dict[str, dict[str, object]]:
    entries: dict[str, dict[str, object]] = {}
    for name in folders:
        (target / name).mkdir(exist_ok=True)
    for name, info in files.items():
        digest = hashlib.sha256()
        with open(source / name, "rb") as reading, open(target / name, "xb") as writing:
            while piece := reading.read(_PIECE):
                digest.update(piece)
                writing.write(piece)
            writing.flush()
            os.fsync(writing.fileno())
            after = os.fstat(reading.fileno())
        if (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            raise BackupError("A file was changed while it was copied. Close other programs and try again.")
        entries[name] = {"size": info.st_size, "sha256": digest.hexdigest(), "mtime": info.st_mtime_ns,
                         "marks": _marks(info)}
        os.utime(target / name, ns=(info.st_mtime_ns, info.st_mtime_ns))
        _set_marks(target / name, _marks(info))
    for name, info in sorted(folders.items(), reverse=True):  # last, because every new file changes its folder's time
        os.utime(target / name, ns=(info.st_mtime_ns, info.st_mtime_ns))
        _set_marks(target / name, _marks(info))
    return entries


def _sha(file: Path) -> str:
    with open(file, "rb") as reading:
        return hashlib.file_digest(reading, "sha256").hexdigest()


def _marks(info: os.stat_result) -> int:
    return info.st_file_attributes & _KEPT_MARKS


def _set_marks(path: Path, marks: int) -> None:
    if marks and not _kernel32.SetFileAttributesW(str(path), marks):
        raise ctypes.WinError(ctypes.get_last_error())


def _free(destination: Path) -> Path:
    stem, number = f"{PREFIX}{datetime.now():%Y%m%d-%H%M%S}", 1
    place = destination / stem
    while place.exists():
        number += 1
        place = destination / f"{stem}-{number}"
    return place


def _order(name: str) -> tuple[str, int]:
    day, moment, *number = name.removeprefix(PREFIX).split("-")
    return day + moment, int(number[0]) if number else 1


def _is_real_folder(entry: os.DirEntry[str]) -> bool:
    info = os.lstat(entry.path)
    return stat.S_ISDIR(info.st_mode) and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT


def _remove(folder: Path) -> None:
    """Remove an incomplete copy of our own, also its read-only files."""
    def again(action: Callable[[str], object], path: str, _error: BaseException) -> None:
        try:
            os.chmod(path, stat.S_IWRITE)
            action(path)
        except OSError:
            pass
    if folder.name.endswith(INCOMPLETE) and folder.exists():
        shutil.rmtree(_long(folder), onexc=again)


def _long(path: Path) -> Path:
    """Return ``path`` in the form for which Windows has no length limit."""
    text = os.path.abspath(path)
    return Path(text if text.startswith("\\\\") else "\\\\?\\" + text)


def name_in(folder: Path, path: Path) -> str:
    """Return the name that ``path`` has in a backup of ``folder``."""
    return str(PurePosixPath(*path.relative_to(folder).parts))


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.SetFileAttributesW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
