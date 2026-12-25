"""Who can use KYRON Web's folders, and whether they are still the same ones (M3).

``check_private()`` reads the rules of a folder and of everything in it. Allowed are only the current user,
SYSTEM and Administrators, and the user must have Full Control. Everything else is refused, also what cannot be
read. Nothing is ever repaired here: ``tools/permissions`` changes rules, and only when the Owner runs it.

``check_folders()`` compares the most important folders with the ones used last time, by the numbers that Windows
gives a folder for its whole life. So an empty or old folder in the place of the real one is noticed. The record lies
in ``protection``, beside the runtime folder; its access rules are checked, and it is sealed for this Windows account
(``sealed.py``), so another account can neither read nor forge it. A missing record is refused like a wrong one: only
``remember_folders()`` makes one, and only the user's own command (``webui.maintenance folders accept``) calls it.

What this cannot do: stop a program that runs as the same user or as an administrator, or tell who read a
folder before it was protected. Messages name the kind of problem only, never a path (ADR-011 D16).
"""

from __future__ import annotations

import ctypes
import json
import os
import stat
from collections.abc import Collection
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from shared.configuration.original_guard import PathIsolationError
from shared.configuration.sealed import FOLDER_NAME, SealBroken, read_sealed, write_sealed

RECORD_NAME = "folders.sealed"
_PURPOSE = "data folders"
_LOOK = "Look at them with: python -m webui.maintenance folders show."
_FOLDERS = ("", "config", "data", "backups")  # the runtime folder and those that hold what cannot be made again

_SYSTEM, _ADMINISTRATORS, _OWNER_RIGHTS = "S-1-5-18", "S-1-5-32-544", "S-1-3-4"
_FULL_CONTROL, _GENERIC_ALL = 0x1F01FF, 0x10000000
_ALLOW = 0  # the only kind of rule that is expected
_INHERIT_ONLY = 0x08
_OWNER_AND_RULES = 0x1 | 0x4
_DACL_PRESENT = 0x4
_ERROR_INSUFFICIENT_BUFFER = 122


def check_private(folder: Path, *, everything: bool = True, skip: Collection[str] = ()) -> None:
    """Refuse ``folder`` unless only the user, SYSTEM and Administrators have any right in it.

    Args:
        folder: The folder to check.
        everything: Also check everything below it.
        skip: Names of folders that are not entered.

    Raises:
        PathIsolationError: If others have access, the user has not enough, or something cannot be judged.
    """
    me = current_account()
    known: dict[bytes, str | None] = {}  # most items have the same rules

    def check(path: str) -> None:
        rules = _descriptor(path)
        if rules not in known:
            known[rules] = judge(rules, me)
        if known[rules] is not None:
            raise PathIsolationError(known[rules])

    try:
        if os.lstat(folder).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise PathIsolationError("A folder of KYRON Web is a link.")
        check(str(folder))
        waiting = [str(folder)] if everything else []
        while waiting:
            with os.scandir(waiting.pop()) as entries:
                for entry in entries:
                    if entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        raise PathIsolationError("A folder of KYRON Web contains a link.")
                    check(entry.path)
                    if entry.is_dir(follow_symlinks=False) and entry.name not in skip:
                        waiting.append(entry.path)
    except OSError:
        raise PathIsolationError("The access rules of a folder of KYRON Web cannot be read.") from None


def judge(descriptor: bytes, me: str) -> str | None:
    """Return what is wrong with the owner and rules in ``descriptor`` (as Windows gives them), or ``None``."""
    owner, rules = _parsed(descriptor)
    if owner not in (me, _SYSTEM, _ADMINISTRATORS):
        return "A file or folder of KYRON Web belongs to another account."
    if rules is None:
        return "A file or folder of KYRON Web has no access rules, so everybody can use it."
    trusted = {me, _SYSTEM, _ADMINISTRATORS, _OWNER_RIGHTS}
    mine = 0
    for kind, flags, mask, account in rules:
        if kind != _ALLOW:
            return "A file or folder of KYRON Web has an unexpected kind of access rule."
        if account not in trusted:
            return "Other accounts on this computer have access to KYRON Web's files."
        if not flags & _INHERIT_ONLY and account in (me, _OWNER_RIGHTS if owner == me else me):
            mine |= _FULL_CONTROL if mask & _GENERIC_ALL else mask
    if mine & _FULL_CONTROL != _FULL_CONTROL:
        return "You do not have Full Control of all of KYRON Web's files."
    return None


def rules(path: Path) -> set[str]:
    """Return the accounts that the rules of ``path`` name."""
    return {account for _, _, _, account in _parsed(_descriptor(str(path)))[1] or ()}


def make_private_folder(path: Path) -> None:
    """Make a new folder for the user, SYSTEM and Administrators only, whatever the folder above allows.

    Raises:
        OSError: If it exists or cannot be made.
    """
    text = f"D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;{current_account()})"
    descriptor = ctypes.c_void_p()
    if not _advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(text, 1, ctypes.byref(descriptor), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        attributes = _SecurityAttributes(ctypes.sizeof(_SecurityAttributes), descriptor, False)
        if not _kernel32.CreateDirectoryW(str(path), ctypes.byref(attributes)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        _kernel32.LocalFree(descriptor)


def current_account() -> str:
    """Return the current user's account number (SID)."""
    token = wintypes.HANDLE()
    if not _advapi32.OpenProcessToken(_kernel32.GetCurrentProcess(), 0x8, ctypes.byref(token)):  # TOKEN_QUERY
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        buffer, size = ctypes.create_string_buffer(256), wintypes.DWORD()
        if not _advapi32.GetTokenInformation(token, 1, buffer, len(buffer), ctypes.byref(size)):  # TokenUser
            raise ctypes.WinError(ctypes.get_last_error())
        start = int.from_bytes(buffer.raw[:ctypes.sizeof(ctypes.c_void_p)], "little") - ctypes.addressof(buffer)
        return _account(buffer.raw, start)
    finally:
        _kernel32.CloseHandle(token)


# -- the same folders as last time ---------------------------------------------------------------------


def check_folders(runtime: Path) -> None:
    """Refuse a runtime folder unless it is the one the user has accepted.

    Raises:
        PathIsolationError: If the record is missing, damaged, forged or open to others, or a folder is missing or
            another one. Nothing is made or repaired.
    """
    for state in compare_folders(runtime).values():
        if state == "missing":
            raise PathIsolationError(f"A data folder of KYRON Web is missing. Nothing was made in its place. {_LOOK}")
        if state != "accepted":
            raise PathIsolationError(f"A data folder of KYRON Web is not the one it used last. {_LOOK}")


def compare_folders(runtime: Path) -> dict[str, str]:
    """Return for each important folder whether it is ``accepted``, ``missing`` or ``another one``.

    Raises:
        PathIsolationError: If there is no record that can be believed.
    """
    place = runtime.parent / FOLDER_NAME
    try:
        if place.exists():
            check_private(place)
        record = json.loads(read_sealed(place / RECORD_NAME, _PURPOSE))
        wanted = {name: tuple(record[name]) for name in _FOLDERS}
    except FileNotFoundError:
        raise PathIsolationError("KYRON Web's data folders have not been accepted, or the record of it is gone. "
                                 f"{_LOOK} If they are right, or this is the first start: python -m webui.maintenance "
                                 "folders accept.") from None
    except (OSError, SealBroken, ValueError, KeyError, TypeError, RecursionError):
        raise PathIsolationError(f"The record of KYRON Web's data folders is damaged or forged. {_LOOK}") from None
    found = {}
    for name in _FOLDERS:
        try:
            found[name] = "accepted" if _identity(runtime / name) == wanted[name] else "another one"
        except OSError:
            found[name] = "missing"
    return found


def remember_folders(runtime: Path) -> None:
    """Accept the present folders. Only the user's own command may call this; an earlier record is kept.

    Raises:
        OSError: If a folder is missing or the record cannot be written; then there is no record.
        PathIsolationError: If others can use the place of the record.
    """
    place = runtime.parent / FOLDER_NAME
    content = json.dumps({name: _identity(runtime / name) for name in _FOLDERS}).encode("utf-8")
    place.mkdir(exist_ok=True)
    check_private(place)
    record = place / RECORD_NAME
    if record.exists():
        os.rename(record, place / f"folders-{datetime.now():%Y%m%d-%H%M%S-%f}.old")
    write_sealed(record, content, _PURPOSE)


def _identity(folder: Path) -> tuple[int, int]:
    info = os.lstat(folder)
    return info.st_dev, info.st_ino


# -- Windows -------------------------------------------------------------------------------------------


def _descriptor(path: str) -> bytes:
    """Return the owner and the access rules of ``path`` in Windows' own format."""
    size = wintypes.DWORD(1024)
    while True:
        buffer = ctypes.create_string_buffer(size.value)
        if _advapi32.GetFileSecurityW(path, _OWNER_AND_RULES, buffer, len(buffer), ctypes.byref(size)):
            return buffer.raw[:_length(buffer.raw)]
        if ctypes.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
            raise ctypes.WinError(ctypes.get_last_error())


def _length(raw: bytes) -> int:
    """Return where the used part of a descriptor ends, so that equal rules are equal bytes."""
    owner, rules = int.from_bytes(raw[4:8], "little"), int.from_bytes(raw[16:20], "little")
    ends = [20]
    if owner:
        ends.append(owner + 8 + 4 * raw[owner + 1])
    if rules:
        ends.append(rules + int.from_bytes(raw[rules + 2:rules + 4], "little"))
    return max(ends)


def _parsed(raw: bytes) -> tuple[str | None, list[tuple[int, int, int, str]] | None]:
    """Return the owner and the rules (kind, flags, rights, account); no list at all is ``None``."""
    control = int.from_bytes(raw[2:4], "little")
    owner_at, rules_at = int.from_bytes(raw[4:8], "little"), int.from_bytes(raw[16:20], "little")
    owner = _account(raw, owner_at) if owner_at else None
    if not control & _DACL_PRESENT or not rules_at:
        return owner, None
    found, at = [], rules_at + 8
    for _ in range(int.from_bytes(raw[rules_at + 4:rules_at + 6], "little")):
        kind, flags, size = raw[at], raw[at + 1], int.from_bytes(raw[at + 2:at + 4], "little")
        mask = int.from_bytes(raw[at + 4:at + 8], "little")
        found.append((kind, flags, mask, _account(raw, at + 8) if kind == _ALLOW else ""))
        at += size
    return owner, found


def _account(raw: bytes, at: int) -> str:
    """Return the account number (SID) at ``at`` in its usual text form."""
    parts = [int.from_bytes(raw[at + 8 + 4 * n:at + 12 + 4 * n], "little") for n in range(raw[at + 1])]
    return "-".join(map(str, ("S", raw[at], int.from_bytes(raw[at + 2:at + 8], "big"), *parts)))


class _SecurityAttributes(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("descriptor", ctypes.c_void_p), ("inherit", wintypes.BOOL)]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.CreateDirectoryW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
_advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
_advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                          ctypes.POINTER(wintypes.DWORD)]
_advapi32.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.POINTER(wintypes.DWORD)]
_advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
