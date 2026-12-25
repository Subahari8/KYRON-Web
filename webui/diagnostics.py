"""Describe errors for the log without their own words, which may hold a path or the user's text (M1 step 5; M3)."""

from __future__ import annotations

import logging
import re
import sys
import threading
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from shared.storage.safe_file import write_safely

_LOGGER = logging.getLogger(__name__)

PLACES = 4
REFUSED_NAME = "start-refused.log"
REFUSED_LINES = 20
_PATH = re.compile(r"""(?:(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\)[^"'<>|*\r\n]*""")  # up to a quote or the end of the line


def describe(error: BaseException) -> str:
    """Return the kind of ``error`` and the places it came through, the innermost first."""
    frames = traceback.extract_tb(error.__traceback__)[-PLACES:]
    places = " < ".join(f"{Path(f.filename).name}:{f.lineno} in {f.name}" for f in reversed(frames))
    return f"{type(error).__name__} at {places}" if places else type(error).__name__


class PrivateFormatter(logging.Formatter):
    """Writes the kind and place of an error instead of its words, and leaves whole paths out."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a copy: another handler may have left the full text of the error in ``record``."""
        record = logging.makeLogRecord(record.__dict__)
        record.exc_text = record.stack_info = None
        return _PATH.sub("<path>", super().format(record))

    def formatException(self, ei: object) -> str:  # noqa: N802 - the name in the standard library
        """Return the kind and place of the error."""
        error = ei[1] if isinstance(ei, tuple) else None
        return f"  {describe(error)}" if isinstance(error, BaseException) else "  unknown error"


def keep_logs_private() -> None:
    """Give every open log and the screen the private format."""
    for handler in logging.getLogger().handlers:
        layout = handler.formatter._fmt if handler.formatter is not None else None
        handler.setFormatter(PrivateFormatter(layout))


def note_refusal(logs: Path, message: str) -> None:
    """Keep ``message`` in a small file of its own, because no log is open yet when a start is refused.

    The file is replaced as a whole, so a link that somebody put in its place is never followed. Without a log
    folder, or if writing fails, there is only the message on the screen.
    """
    file = logs / REFUSED_NAME
    try:
        if logs.resolve(strict=True) != logs:
            return
        before = file.read_text("utf-8").splitlines() if file.exists() and file.stat().st_nlink == 1 else []
        lines = [*before, f"{datetime.now():%Y-%m-%d %H:%M} {_PATH.sub('<path>', message)}"][-REFUSED_LINES:]
        file.with_name(file.name + ".tmp").unlink(missing_ok=True)
        write_safely(file, ("\n".join(lines) + "\n").encode("utf-8"))
    except (OSError, ValueError):
        pass


def log_thread_error(arguments: threading.ExceptHookArgs) -> None:
    """``threading.excepthook``: record an error that ended a thread."""
    name = arguments.thread.name if arguments.thread is not None else "unknown"
    what = describe(arguments.exc_value) if arguments.exc_value is not None else arguments.exc_type.__name__
    _LOGGER.error("The thread %s ended with an unexpected error: %s.", name, what)


def watch_the_log(failed: Callable[[str], None]) -> None:
    """Call ``failed`` with the kind of error whenever the log file cannot be written.

    Python would print the whole error, with its words, on the screen instead. A closed screen is ignored.
    """
    for handler in logging.getLogger().handlers:
        def problem(_record: logging.LogRecord, to_file: bool = isinstance(handler, logging.FileHandler)) -> None:
            if to_file:
                failed(getattr(sys.exc_info()[0], "__name__", "error"))
        handler.handleError = problem  # type: ignore[method-assign]
