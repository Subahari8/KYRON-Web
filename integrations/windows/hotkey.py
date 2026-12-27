"""One fixed key, F7, that works in every program (Web CR-26). KYRON sees no other key.

Windows itself reports this single key (``RegisterHotKey``); nothing listens to the keyboard. It is taken only while ``turn(True)`` holds, and other programs do
not get it then. If another program has taken it already, KYRON says so.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes

TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"  # tests never take a real key
NAME = "F7"
_F7, _ONCE = 0x76, 0x4000  # VK_F7; MOD_NOREPEAT: holding it down counts once
_PRESSED, _ON, _OFF, _QUIT = 0x0312, 0x8001, 0x8002, 0x0012  # WM_HOTKEY, two messages of our own, WM_QUIT
_NUMBER = 1
WAIT_SECONDS = 2.0


class HotKey:
    """Safe to use from any thread, but not from ``pressed``, which is called on the thread of the key and must return at once."""

    def __init__(self) -> None:
        """Nothing is taken yet."""
        self._locked = bool(os.environ.get(TEST_LOCK)) or sys.platform != "win32"
        self.pressed: Callable[[], None] = lambda: None
        self._thread: threading.Thread | None = None
        self._number = 0
        self._ready, self._answered, self._one = threading.Event(), threading.Event(), threading.Lock()
        self._on = False

    def begin(self) -> None:
        """KYRON starts: make the thread to which Windows reports the key."""
        if not self._locked and self._thread is None:
            self._thread = threading.Thread(target=self._wait, name="eren-mark-key", daemon=True)
            self._thread.start()
            self._ready.wait(WAIT_SECONDS)

    def turn(self, on: bool) -> bool:
        """Take the key or give it back; return whether it is taken now."""
        with self._one:
            if self._thread is None or not self._number:
                return False
            if on is not self._on:
                self._answered.clear()
                if ctypes.WinDLL("user32").PostThreadMessageW(self._number, _ON if on else _OFF, 0, 0):
                    self._answered.wait(WAIT_SECONDS)
            return self._on

    def close(self) -> None:
        """KYRON stops: give the key back."""
        if self._thread is not None and self._number:
            ctypes.WinDLL("user32").PostThreadMessageW(self._number, _QUIT, 0, 0)
            self._thread.join(timeout=WAIT_SECONDS)

    def _wait(self) -> None:
        user, message = ctypes.WinDLL("user32"), wintypes.MSG()
        user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # now this thread can receive messages
        self._number = ctypes.WinDLL("kernel32").GetCurrentThreadId()
        self._ready.set()
        while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _ON:
                self._on = bool(user.RegisterHotKey(None, _NUMBER, _ONCE, _F7))
                self._answered.set()
            elif message.message == _OFF:
                user.UnregisterHotKey(None, _NUMBER)
                self._on = False
                self._answered.set()
            elif message.message == _PRESSED and self._on:
                self.pressed()
        user.UnregisterHotKey(None, _NUMBER)
        self._on = False
