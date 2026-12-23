"""One running KYRON per user (M14 / SY-003 FR-ST-10, FR-ST-10a, FR-ST-10b; MP-1 clarification).

**The lock decides.** ``acquire`` takes an exclusive lock file in the per-user
folder; Windows frees it when KYRON ends, also after a crash. The local channel
alone could not decide, because Windows lets two programs open the same name.

**The channel only asks the running KYRON to show its window.** It is a named
pipe, never a network port; its access list holds the current Windows user
only, and without that restriction it is not opened. One exact message is
accepted. Everything else is dropped without an answer. A message carries no
data and can do nothing but show the window (Architecture Authority AA-T3).

This module is used between ``QApplication`` and ``ApplicationContext``, before
logging is configured. It creates no service and reads no setting. Logs never
contain the message, the channel name or a path.
"""

from __future__ import annotations

import ctypes
import getpass
import hashlib
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QLockFile, QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

_LOGGER = logging.getLogger(__name__)

LOCK_NAME = "kyron.lock"
MESSAGE = b"KYRON/1 SHOW\n"
ANSWER = b"KYRON/1 OK\n"
MAX_MESSAGE = 64
MESSAGE_LIMIT_MS = 1000
MAX_WAITING = 4
ANSWER_LIMIT_SECONDS = 2.0
_RETRY_SECONDS = 0.05


def default_folder() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / "AppData" / "Local") / "KYRON"


class SingleInstance:
    """The one-instance lock and the channel to the running KYRON."""

    def __init__(self, folder: Path | None = None, lock_name: str = LOCK_NAME) -> None:
        """Prepare lock and channel names in ``folder`` (default: the per-user folder); performs no I/O."""
        self._folder = folder if folder is not None else default_folder()
        identity = f"{os.environ.get('USERDOMAIN', '')}\\{getpass.getuser()}|{self._folder}".lower()
        self.channel_name = "KYRON-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
        self._lock = QLockFile(str(self._folder / lock_name))
        self._lock.setStaleLockTime(0)  # stale only when its process is gone, never by age
        self._server: QLocalServer | None = None
        self._on_show: Callable[[], None] = lambda: None
        self._reading: set[_Message] = set()  # PyQt keeps only weak references to their methods

    def acquire(self) -> bool:
        """Return whether this is the one running KYRON.

        Raises:
            OSError: If the lock cannot be created, so that nobody can tell.
        """
        self._folder.mkdir(parents=True, exist_ok=True)
        if self._lock.tryLock(0):
            return True
        if self._lock.error() is QLockFile.LockError.LockFailedError:
            return False
        raise OSError("The one-instance lock cannot be created.")

    def serve(self, on_show: Callable[[], None]) -> bool:
        """Open the channel; ``on_show`` runs for each valid message. Return whether it is open."""
        self._on_show = on_show
        server = QLocalServer()
        only_this_user = QLocalServer.SocketOption.UserAccessOption
        server.setSocketOptions(only_this_user)
        if server.socketOptions() != only_this_user:
            _LOGGER.warning("One-instance channel not opened: access could not be restricted.")
            return False
        server.setMaxPendingConnections(MAX_WAITING)
        server.newConnection.connect(self._receive)
        if not server.listen(self.channel_name):
            _LOGGER.warning("One-instance channel not opened.")
            return False
        self._server = server
        return True

    def ask_running_to_show(self) -> bool:
        """Ask the running KYRON to show its window; return whether it answered within the limit."""
        self._let_it_come_to_the_front()
        end = time.monotonic() + ANSWER_LIMIT_SECONDS
        while (left := int((end - time.monotonic()) * 1000)) > 0:
            client = QLocalSocket()
            client.connectToServer(self.channel_name)
            if client.waitForConnected(left):
                client.write(MESSAGE)
                client.flush()
                left = max(1, int((end - time.monotonic()) * 1000))
                return client.waitForReadyRead(left) and bytes(client.readAll()) == ANSWER
            time.sleep(_RETRY_SECONDS)  # it may still be starting
        return False

    def release(self) -> None:
        """Close the channel and free the lock; safe to call more than once."""
        if self._server is not None:
            self._server.close()
            self._server = None
        self._lock.unlock()

    def _receive(self) -> None:
        while self._server is not None and (client := self._server.nextPendingConnection()) is not None:
            self._reading.add(_Message(client, self._on_show, self._reading.discard))
            self._reading = {message for message in self._reading if not message.done}

    def _let_it_come_to_the_front(self) -> None:
        """Windows lets only the program the user just started pass on the foreground."""
        try:
            known, process_id, _host, _name = self._lock.getLockInfo()
            if known:
                ctypes.windll.user32.AllowSetForegroundWindow(process_id)
        except (OSError, AttributeError, ctypes.ArgumentError, ValueError, TypeError):
            pass  # the window is still shown; Windows may only flash it


class _Message:
    """Read one message from ``client``, act on it or drop it, and close the connection."""

    def __init__(self, client: QLocalSocket, on_show: Callable[[], None], forget: Callable[[_Message], None]) -> None:
        self._client, self._on_show, self._forget, self.done = client, on_show, forget, False
        client.setReadBufferSize(MAX_MESSAGE)
        client.readyRead.connect(self._read)
        client.disconnected.connect(self._refuse)
        self._limit = QTimer(client)
        self._limit.setSingleShot(True)
        self._limit.timeout.connect(self._refuse)
        self._limit.start(MESSAGE_LIMIT_MS)
        self._read()

    def _read(self) -> None:
        if self.done:
            return
        data = bytes(self._client.peek(MAX_MESSAGE))
        if data == MESSAGE:
            self._finish()
            self._client.write(ANSWER)
            self._client.flush()
            self._client.disconnectFromServer()
            _LOGGER.info("Second start received.")
            self._on_show()
        elif not MESSAGE.startswith(data):
            self._refuse()

    def _refuse(self) -> None:
        if self.done:
            return
        self._finish()
        self._client.abort()
        _LOGGER.warning("One-instance message refused.")

    def _finish(self) -> None:
        self.done = True
        self._limit.stop()
        self._forget(self)
        self._client.disconnected.connect(self._client.deleteLater)
