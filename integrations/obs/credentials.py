"""OBS WebSocket password from Windows Credential Manager (M8; Owner decision M8-D3).

The Project Owner stores the password once, at a hidden prompt::

    cmdkey /generic:KYRON/OBS-WebSocket /user:obs /pass

KYRON only **reads** that generic credential, with the Win32 ``CredReadW``
function through the standard library (``ctypes``); it never writes, copies,
logs or displays it. Coding Standard V-7: no secret literal exists in code.
On other platforms, or when the credential is absent, nothing is returned.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from ctypes import wintypes

_LOGGER = logging.getLogger(__name__)

OBS_TARGET_NAME = "KYRON/OBS-WebSocket"
SETUP_COMMAND = f"cmdkey /generic:{OBS_TARGET_NAME} /user:obs /pass"
CRED_TYPE_GENERIC = 1
ERROR_NOT_FOUND = 1168


class _Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def decode_blob(blob: bytes) -> str:
    """Decode a credential blob: ``cmdkey`` stores UTF-16-LE text; otherwise UTF-8."""
    high_bytes = blob[1::2]
    if blob and len(blob) % 2 == 0 and high_bytes.count(0) * 2 >= len(high_bytes):
        return blob.decode("utf-16-le").rstrip("\x00")
    return blob.decode("utf-8").rstrip("\x00")


def _read_windows(target: str) -> bytes | None:
    """Return the credential blob for ``target``, or ``None`` when it does not exist."""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    cred_read = advapi32.CredReadW
    cred_read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                          ctypes.POINTER(ctypes.POINTER(_Credential))]
    cred_read.restype = wintypes.BOOL
    cred_free = advapi32.CredFree
    cred_free.argtypes = [ctypes.c_void_p]
    cred_free.restype = None
    pointer = ctypes.POINTER(_Credential)()
    if not cred_read(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
        error = ctypes.get_last_error()
        if error != ERROR_NOT_FOUND:
            _LOGGER.warning("Windows Credential Manager read failed (error %d).", error)
        return None
    try:
        size = pointer.contents.CredentialBlobSize
        return bytes(ctypes.string_at(pointer.contents.CredentialBlob, size)) if size else b""
    finally:
        cred_free(pointer)


def read_password(target: str = OBS_TARGET_NAME, *,
                  read: Callable[[str], bytes | None] | None = None) -> str | None:
    """Return the stored OBS password, or ``None`` if it is not set up (or unreadable). Never logs it."""
    reader = read if read is not None else (_read_windows if sys.platform == "win32" else (lambda _target: None))
    try:
        blob = reader(target)
    except (OSError, AttributeError, ValueError):
        _LOGGER.warning("Windows Credential Manager is not available.")
        return None
    if blob is None:
        return None
    try:
        password = decode_blob(blob)
    except UnicodeDecodeError:
        _LOGGER.warning("The stored OBS credential could not be decoded.")
        return None
    return password or None
