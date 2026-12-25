"""Small files that only this Windows account can make or read (KYRON Web M3).

Windows encrypts and authenticates the content with a secret of the account (DPAPI). Another ordinary account can
neither read such a file nor make or change one that is believed. ``purpose`` is part of the seal, so a file made for
one purpose is not accepted for another.

This gives no protection against a program that runs as the same user: Windows opens the seal for it as well. If an
administrator resets the account's password by force, Windows can no longer open the seals.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

from shared.storage.safe_file import write_safely

FOLDER_NAME = "protection"  # beside the runtime folder, never inside it and never part of a backup
_NO_WINDOW = 0x1  # CRYPTPROTECT_UI_FORBIDDEN


class SealBroken(ValueError):
    """The file is damaged, or not made by this Windows account for this purpose."""


def write_sealed(path: Path, content: bytes, purpose: str) -> None:
    """Seal ``content`` and replace ``path`` in one step.

    Raises:
        OSError: If Windows cannot seal it or the file cannot be written; ``path`` is then unchanged.
    """
    write_safely(path, _crypt(_crypt32.CryptProtectData, content, purpose))


def read_sealed(path: Path, purpose: str) -> bytes:
    """Return the content of ``path``.

    Raises:
        SealBroken: If the seal is not right.
        OSError: If the file is missing or cannot be read.
    """
    sealed = path.read_bytes()
    try:
        return _crypt(_crypt32.CryptUnprotectData, sealed, purpose)
    except OSError:
        raise SealBroken("the seal is broken") from None


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _blob(content: bytes) -> _Blob:
    return _Blob(len(content), ctypes.cast(ctypes.create_string_buffer(content, len(content) or 1),
                                           ctypes.POINTER(ctypes.c_char)))


def _crypt(function: ctypes._FuncPointer, content: bytes, purpose: str) -> bytes:
    given, label, result = _blob(content), _blob(f"KYRON Web: {purpose}".encode()), _Blob()
    if not function(ctypes.byref(given), None, ctypes.byref(label), None, None, _NO_WINDOW, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        _kernel32.LocalFree(result.data)


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
for _function in (_crypt32.CryptProtectData, _crypt32.CryptUnprotectData):
    _function.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                          wintypes.DWORD, ctypes.c_void_p]
    _function.restype = wintypes.BOOL
