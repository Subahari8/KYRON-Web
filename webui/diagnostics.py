"""Describe errors for the log without their own words, which may hold a path or the user's text (M1 step 5)."""

from __future__ import annotations

import logging
import sys
import threading
import traceback
from collections.abc import Callable
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

PLACES = 4


def describe(error: BaseException) -> str:
    """Return the kind of ``error`` and the places it came through, the innermost first."""
    frames = traceback.extract_tb(error.__traceback__)[-PLACES:]
    places = " < ".join(f"{Path(f.filename).name}:{f.lineno} in {f.name}" for f in reversed(frames))
    return f"{type(error).__name__} at {places}" if places else type(error).__name__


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
