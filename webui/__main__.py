"""``python -m webui``: start the KYRON Web core, stay open, and stop on Ctrl+C (M1 steps 4 and 5).

Since M2 step 3 it also runs the one local server; the page comes later. KYRON Desktop's ``main.py`` is separate.
"""

from __future__ import annotations

import os
import signal
import sys
from typing import TextIO

from webui.gate import SignIn
from webui.messages import Messages
from webui.server import LocalServer, PortUnavailable
from webui.shutdown import StopRequest
from webui.startup import ExitCode, StartupError, WebCore, start

READY = "KYRON core ready \u2014 AI model not connected."  # EREN's own model is not part of M2


def main() -> int:
    """Start, wait for the stop request and stop; return the exit code."""
    request = StopRequest()
    for key_press in (signal.SIGINT, signal.SIGBREAK):  # from here on, Ctrl+C never interrupts a step
        signal.signal(key_press, request.set)
    try:
        core = start(request, _say_recovery)
    except StartupError as error:
        _say_recovery(error.recovery)
        _say(str(error), sys.stderr)
        return _end(error.code, error.work_left)
    server: LocalServer | None = None
    port_refused = False
    try:
        server = _server(core)
        server.start()
        _say(READY, sys.stdout)
        _say("Press Ctrl+C to stop.", sys.stdout)
        core.wait()
    except PortUnavailable as error:
        port_refused = True
        _say(str(error), sys.stderr)
    except Exception as error:  # noqa: BLE001 - whatever it is, KYRON Web still stops in the controlled way
        core.fail(error)
    _say("KYRON Web is stopping...", sys.stdout)
    server_ended = server is None or server.stop()  # first, so that nobody asks a stopping EREN
    report = core.stop()
    if not report.eren_finished:
        _say("EREN did not finish its work in time. KYRON Web was ended.", sys.stderr)
        return _end(ExitCode.WORK_UNFINISHED, work_left=True)
    if report.failures:
        _say(f"KYRON Web stopped, but a cleanup failed: {'; '.join(report.failures)}.", sys.stderr)
    if core.failure is not None:
        _say("KYRON Web stopped because of an error. The log has the details.", sys.stderr)
        return int(ExitCode.RUNTIME_ERROR)
    if port_refused:
        return int(ExitCode.PORT_UNAVAILABLE)
    if not server_ended:
        _say("KYRON Web stopped, but its local server did not end completely.", sys.stderr)
    if report.failures or not server_ended:
        return int(ExitCode.CLEANUP_FAILED)
    _say("KYRON Web stopped.", sys.stdout)
    return int(ExitCode.OK)


def _server(core: WebCore) -> LocalServer:
    """Return the local server for ``core``. Its code is given to nobody yet, so it refuses every message."""
    def lost(error: Exception) -> None:
        core.fail(error)
        core.request_stop()

    return LocalServer(Messages(core.eren), SignIn(), lost)


def _say_recovery(lines: tuple[str, ...]) -> None:
    if lines:
        _say("Recovery report:\n" + "\n".join(f"  - {line}" for line in lines), sys.stdout)


def _say(text: str, stream: TextIO | None) -> None:
    """Print ``text``; a closed window must not keep KYRON Web from stopping."""
    for words in (text, text.replace("\u2014", "-")):  # not every window can show the long dash
        try:
            print(words, file=stream, flush=True)
            return
        except UnicodeEncodeError:
            continue
        except (OSError, ValueError):
            return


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
