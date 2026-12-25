"""Ask Windows which rights an account really has in a folder, with all its groups (KYRON Web M3). Changes nothing.

    python tools\\permissions\\effective_access.py FOLDER [ACCOUNT ...]

Without accounts: the current user, SYSTEM, Administrators, and every other local account that is switched on or
off. Windows calculates the rights from the account's groups and the rules of each item. Nobody is signed in, so
this is strong evidence, but not the same as an attempt by that account itself. Special rights that ignore access
rules, such as those of a backup program, are not included.

Exit codes: 0 the user, SYSTEM and Administrators have Full Control and nobody else has any right, 1 otherwise,
2 not possible.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from shared.configuration.folder_permissions import current_account  # noqa: E402

FULL_CONTROL = 0x1F01FF
_MAXIMUM = 0x02000000
TRUSTED = {"SYSTEM": "S-1-5-18", "Administrators": "S-1-5-32-544"}


class _Luid(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.LONG)]


class _Request(ctypes.Structure):
    _fields_ = [("wanted", wintypes.DWORD), ("self_sid", ctypes.c_void_p), ("types", ctypes.c_void_p),
                ("types_count", wintypes.DWORD), ("optional", ctypes.c_void_p)]


class _Reply(ctypes.Structure):
    _fields_ = [("count", wintypes.DWORD), ("granted", ctypes.POINTER(wintypes.DWORD)),
                ("audit", ctypes.POINTER(wintypes.DWORD)), ("error", ctypes.POINTER(wintypes.DWORD))]


_authz = ctypes.WinDLL("authz", use_last_error=True)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_advapi32.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
_advapi32.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.POINTER(wintypes.DWORD)]
_authz.AuthzInitializeResourceManager.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                  wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
_authz.AuthzInitializeContextFromSid.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                 _Luid, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
_authz.AuthzAccessCheck.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(_Request), ctypes.c_void_p,
                                    ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Reply),
                                    ctypes.c_void_p]


class Account:
    """One account with the groups that Windows knows for it."""

    def __init__(self, sid: str) -> None:
        """Look ``sid`` up.

        Raises:
            OSError: If Windows cannot tell its groups.
        """
        self._known: dict[bytes, int] = {}
        manager, number, self._context = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        _need(_authz.AuthzInitializeResourceManager(1, None, None, None, None, ctypes.byref(manager)))  # no audit
        _need(_advapi32.ConvertStringSidToSidW(sid, ctypes.byref(number)))
        try:
            _need(_authz.AuthzInitializeContextFromSid(0, number, manager, None, _Luid(0, 0), None,
                                                       ctypes.byref(self._context)))
        finally:
            _kernel32.LocalFree(number)

    def rights(self, path: str) -> int:
        """Return every right that the account has for ``path``."""
        size = wintypes.DWORD()
        _advapi32.GetFileSecurityW(path, 0x7, None, 0, ctypes.byref(size))
        rules = ctypes.create_string_buffer(size.value)
        _need(_advapi32.GetFileSecurityW(path, 0x7, rules, size, ctypes.byref(size)))
        if rules.raw not in self._known:
            granted, error = wintypes.DWORD(), wintypes.DWORD()
            reply = _Reply(1, ctypes.pointer(granted), None, ctypes.pointer(error))
            _need(_authz.AuthzAccessCheck(0, self._context, ctypes.byref(_Request(_MAXIMUM)), None, rules, None, 0,
                                          ctypes.byref(reply), None))
            self._known[rules.raw] = granted.value if error.value == 0 else 0
        return self._known[rules.raw]


def _need(ok: int) -> None:
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def everything(folder: Path) -> Iterator[str]:
    """Yield ``folder`` and every path below it, without following links."""
    yield str(folder)
    for place, folders, files in os.walk(folder, onerror=_stop):
        for name in (*folders, *files):
            yield os.path.join(place, name)


def _stop(error: OSError) -> None:
    raise error


def local_accounts(command: str = "Get-LocalUser") -> dict[str, str]:
    """Return every local account of this computer, or those that ``command`` gives, with its number."""
    text = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                           command + " | ForEach-Object { \"$($_.SID) $($_.Name)\" }"],
                          capture_output=True, text=True, check=True).stdout
    return {name: sid for sid, _, name in (line.partition(" ") for line in text.splitlines() if line.strip())}


def main(arguments: list[str]) -> int:
    """Print one line for each account; return the exit code."""
    if not arguments or not Path(arguments[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    known = {**local_accounts(), **TRUSTED}
    trusted = {current_account(), *TRUSTED.values(),
               *local_accounts("Get-LocalGroupMember -SID S-1-5-32-544").values()}
    wanted = {name: known.get(name, name) for name in arguments[1:]} or known
    paths, others = list(everything(Path(arguments[0]))), 0
    for name, sid in sorted(wanted.items()):
        account = Account(sid)
        found = Counter(account.rights(path) for path in paths)
        words = ", ".join(f"{'Full Control' if r == FULL_CONTROL else 'no right' if r == 0 else hex(r)}: {n}"
                          for r, n in found.most_common())
        print(f"{name:<22} {len(paths)} items   {words}")
        others += set(found) != ({FULL_CONTROL} if sid in trusted else {0})
    print("AS INTENDED" if not others else "NOT AS INTENDED")
    return 1 if others else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, subprocess.SubprocessError) as problem:
        print(f"Not possible: {type(problem).__name__}", file=sys.stderr)
        sys.exit(2)
