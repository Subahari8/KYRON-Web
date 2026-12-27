"""Keep KYRON Web away from the original KYRON's repository and data (M1 step 1).

Explicit paths (``experimental_paths``) come first. This guard is the second line of defence: once
installed, Python file operations on the original's two locations are refused **before** they happen,
so a part left on its default path stops instead of changing the original.

A path is refused when it is, or resolves to, an original location, when it is another name (hard
link) of an original file, and when that **cannot be verified**. Network paths, unusual device paths,
stream names and links without a target count as not verifiable. Folders **above** the original may be
looked at, but not renamed, moved, deleted or copied: that would take the original along.

What it cannot see: checks whether a file exists, work done outside Python's own file functions (Qt,
``ctypes``, SQL ``ATTACH``) and other programs. It is protection against mistakes, not against code
that wants to get around it.

Installing it, and checking a path, resolves the location of the original's folders. It never lists
or opens them. Messages never contain a path (ADR-011 D16).
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import threading
from ctypes import wintypes
from pathlib import Path

ORIGINAL_REPOSITORY = Path(r"C:\Dev\KYRON_UNIFIED")

_DEVICES = frozenset({r"\\.\nul", r"\\.\con", r"\\.\conin$", r"\\.\conout$", r"\\.\pipe"})
_PIPES = "\\\\.\\pipe\\"
_MAX_NAME = 32768
_NO_HANDLE = wintypes.HANDLE(-1).value

# Python's audit events for file operations, and which of their arguments are paths.
_EVENTS: dict[str, tuple[int, ...]] = {
    "open": (0,), "sqlite3.connect": (0,),
    "os.add_dll_directory": (0,), "os.chdir": (0,), "os.chmod": (0,), "os.link": (0, 1), "os.listdir": (0,),
    "os.mkdir": (0,), "os.remove": (0,), "os.rename": (0, 1), "os.rmdir": (0,), "os.scandir": (0,),
    "os.startfile": (0,), "os.startfile/2": (0, 3), "os.symlink": (0, 1), "os.truncate": (0,), "os.utime": (0,),
    "os.walk": (0,),
    "shutil.copyfile": (0, 1), "shutil.copymode": (0, 1), "shutil.copystat": (0, 1), "shutil.copytree": (0, 1),
    "shutil.move": (0, 1), "shutil.rmtree": (0,),
    "_winapi.CopyFile2": (0, 1), "_winapi.CreateFile": (0,), "_winapi.CreateJunction": (0, 1),
    "_winapi.CreateProcess": (0, 2),
}
_WITH_CONTENTS = frozenset({"os.remove", "os.rename", "os.rmdir", "shutil.copytree", "shutil.move", "shutil.rmtree"})
_LIST_CURRENT_FOLDER = frozenset({"os.listdir", "os.scandir"})  # these take None for the current folder

_install_lock = threading.Lock()
_installed_roots: tuple[str, ...] | None = None
_blocked: list[str] = []


class PathIsolationError(RuntimeError):
    """A path is not allowed for the experiment; the application must not start or use it.

    Not an ``OSError``: parts that treat a file error as "no file yet" must not hide it.
    """


def original_locations() -> tuple[Path, ...]:
    """The original KYRON's repository and per-user data folder."""
    home_data = Path.home() / "AppData" / "Local"
    data = {home_data, Path(os.environ.get("LOCALAPPDATA") or home_data)}
    return (ORIGINAL_REPOSITORY, *(folder / "KYRON" for folder in data))


def real_path(path: str | bytes | os.PathLike[str] | os.PathLike[bytes]) -> Path:
    """Return the full path with every link, short name and ``..`` resolved; its end may not exist yet.

    Raises:
        PathIsolationError: If Windows cannot say where the path really leads.
    """
    text = _plain(path)
    if text.startswith("\\\\") or ":" in os.path.splitdrive(text)[1]:
        raise _not_verifiable()
    missing: list[str] = []
    while True:
        try:
            real = os.path.realpath(text, strict=True)
            break
        except FileNotFoundError:
            parent, name = os.path.split(text)
            if not name or os.path.lexists(text):  # no such drive, or a link without a target
                raise _not_verifiable() from None
            missing.insert(0, name)
            text = parent
        except (OSError, ValueError):
            raise _not_verifiable() from None
    if real.startswith("\\\\"):
        raise _not_verifiable()
    return Path(real, *missing)


def refuse_original(path: object) -> None:
    """Return if ``path`` surely has nothing to do with the original KYRON.

    An open file number and Windows' null device, console and named pipes are allowed.

    Raises:
        PathIsolationError: If it is the original's, or that cannot be verified.
    """
    if isinstance(path, int):
        return
    text = _plain(path)
    if text.lower() in _DEVICES or text.lower().startswith(_PIPES):
        return
    roots = _roots()
    if _is_under(text, roots):  # decided by its text: the original is not touched at all
        raise _original()
    real = real_path(text)
    if _is_under(str(real), roots):
        raise _original()
    try:
        links = os.stat(real).st_nlink
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        raise _not_verifiable() from None
    if links > 1:
        names = _file_names(real)
        if names is None:
            raise _not_verifiable()
        if any(_is_under(name, roots) for name in names):
            raise _original()


def refuse_original_folder(folder: str | os.PathLike[str]) -> None:
    """Like ``refuse_original``, and also refuse a folder that contains an original location.

    For searching a folder, and for operations that take a folder's contents along.

    Raises:
        PathIsolationError: If the folder could lead to the original KYRON.
    """
    refuse_original(folder)
    roots = _roots()
    for form in (_plain(folder), str(real_path(folder))):  # as written, and where it leads
        above = os.path.normcase(form).rstrip("\\") + "\\"
        if any(root.startswith(above) for root in roots):
            raise _original()


def install_original_guard() -> None:
    """Refuse file operations on the original from now on; it cannot be turned off again.

    Raises:
        PathIsolationError: If the original's locations cannot be determined; the application must not start.
    """
    global _installed_roots
    with _install_lock:
        if _installed_roots is None:
            roots = _find_roots()
            sys.addaudithook(_watch)
            _installed_roots = roots


def guard_is_active() -> bool:
    """Whether the guard is installed in this process."""
    return _installed_roots is not None


def blocked_operations() -> tuple[str, ...]:
    """The kinds of operation refused so far. Also counts refusals that the calling part hid."""
    return tuple(_blocked)


WINDOWS_PAGES = frozenset(("ms-settings:storagesense", "ms-settings:startupapps", "ms-settings:network-status", "ms-settings:", "ms-settings:powersleep", "ms-settings:windowsupdate"))
"""Pages of Windows' settings (Web SY-2, SY-3, SY-12): no files, and only exactly these."""


def _watch(event: str, arguments: tuple[object, ...]) -> None:
    """Python calls this before each audited operation; raising stops the operation."""
    positions = _EVENTS.get(event)
    if positions is None or _installed_roots is None:
        return
    for position in positions:
        value = arguments[position] if position < len(arguments) else None
        if value is None:
            if event not in _LIST_CURRENT_FOLDER:
                continue
            value = os.getcwd()
        if event.startswith("os.startfile") and isinstance(value, str) and value in WINDOWS_PAGES:
            continue
        try:
            if event == "sqlite3.connect":
                if value in (":memory:", ""):
                    continue
                if isinstance(value, (str, bytes)) and os.fsdecode(value).lower().startswith("file:"):
                    raise _not_verifiable()
            if event in _WITH_CONTENTS:
                refuse_original_folder(value)  # type: ignore[arg-type]
            else:
                refuse_original(value)
        except PathIsolationError:
            _blocked.append(event)
            raise


def _plain(path: object) -> str:
    """Return ``path`` as an absolute text without the ``\\\\?\\`` or ``\\\\.\\`` prefix of a drive path."""
    try:
        text = os.fsdecode(path)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise _not_verifiable() from None
    if not text or "\0" in text:
        raise _not_verifiable()
    text = text.replace("/", "\\")
    if re.match(r"\\\\[?.]\\[A-Za-z]:\\", text):
        text = text[4:]
    return text if text.startswith("\\\\") else os.path.abspath(text)


def _roots() -> tuple[str, ...]:
    return _installed_roots if _installed_roots is not None else _find_roots()


def _find_roots() -> tuple[str, ...]:
    """The original's locations as written and as resolved, ready to compare."""
    found: set[str] = set()
    for location in original_locations():
        found.update(os.path.normcase(form) for form in (_plain(location), real_path(location)))
    return tuple(sorted(found))


def _is_under(text: str, roots: tuple[str, ...]) -> bool:
    text = os.path.normcase(text)
    return any(text == root or text.startswith((root + "\\", root + ":")) for root in roots)


def _file_names(path: Path) -> list[str] | None:
    """Return every name (hard link) of the file, or ``None`` if Windows does not tell."""
    buffer, size = ctypes.create_unicode_buffer(_MAX_NAME), wintypes.DWORD(_MAX_NAME)
    search = _kernel32.FindFirstFileNameW(str(path), 0, ctypes.byref(size), buffer)
    if search == _NO_HANDLE:
        return None
    names = []
    try:
        while True:
            names.append(path.drive + buffer.value)
            size.value = _MAX_NAME
            if not _kernel32.FindNextFileNameW(search, ctypes.byref(size), buffer):
                return names if ctypes.get_last_error() == _ERROR_HANDLE_EOF else None
    finally:
        _kernel32.FindClose(search)


def _original() -> PathIsolationError:
    return PathIsolationError("The path belongs to the original KYRON.")


def _not_verifiable() -> PathIsolationError:
    return PathIsolationError("The path cannot be verified.")


_ERROR_HANDLE_EOF = 38
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.FindFirstFileNameW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                         wintypes.LPWSTR]
_kernel32.FindFirstFileNameW.restype = wintypes.HANDLE
_kernel32.FindNextFileNameW.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR]
_kernel32.FindNextFileNameW.restype = wintypes.BOOL
_kernel32.FindClose.argtypes = [wintypes.HANDLE]
_kernel32.FindClose.restype = wintypes.BOOL
