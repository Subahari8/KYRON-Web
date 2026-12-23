"""``python -m webui``: start the KYRON Web core, stay open, and stop on Ctrl+C (M1 step 4).

There is nothing to serve yet. KYRON Desktop's ``main.py`` is separate.
"""

from __future__ import annotations

import os
import signal
import sys
from typing import TextIO

from webui.shutdown import StopRequest
from webui.startup import ExitCode, StartupError, start


def main() -> int:
    """Start, wait for the stop request and stop; return the exit code."""
    request = StopRequest()
    for key_press in (signal.SIGINT, signal.SIGBREAK):  # from here on, Ctrl+C never interrupts a step
        signal.signal(key_press, request.set)
    try:
        core = start(request)
    except StartupError as error:
        _say(str(error), sys.stderr)
        return _end(error.code, error.work_left)
    _say("KYRON Web core started. EREN is ready. Press Ctrl+C to stop.", sys.stdout)
    core.wait()
    _say("KYRON Web is stopping...", sys.stdout)
    report = core.stop()
    if not report.eren_finished:
        _say("EREN did not finish its work in time. KYRON Web was ended.", sys.stderr)
        return _end(ExitCode.WORK_UNFINISHED, work_left=True)
    if report.failures:
        _say(f"KYRON Web stopped, but a cleanup failed: {'; '.join(report.failures)}.", sys.stderr)
        return int(ExitCode.CLEANUP_FAILED)
    _say("KYRON Web stopped.", sys.stdout)
    return int(ExitCode.OK)


def _say(text: str, stream: TextIO | None) -> None:
    """Print ``text``; a closed window must not keep KYRON Web from stopping."""
    try:
        print(text, file=stream, flush=True)
    except (OSError, ValueError):
        pass


def _end(code: ExitCode, work_left: bool) -> int:
    """Return ``code``, or end at once if EREN still works.

    Python's normal ending would let that work go on while it closes the logs and folders. Here Windows
    ends the work and frees the lock together.
    """
    if work_left:
        os._exit(int(code))
    return int(code)


if __name__ == "__main__":
    sys.exit(main())
