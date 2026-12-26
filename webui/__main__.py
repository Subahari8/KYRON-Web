"""``python -m webui``: start the KYRON Web core, stay open, and stop on Ctrl+C (M1 steps 4 and 5).

Since M2 it also runs the one local server and shows the link to its page; Enter gives a new link. Since M4 it says
how the local AI model is, whenever that changes. Since M5-B5 it also stops when Windows ends, or its window is closed. KYRON Desktop's
``main.py`` is separate.
"""

from __future__ import annotations

import msvcrt
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TextIO

from webui.gate import CODE_SECONDS, SignIn
from webui.messages import Messages, ModelState, shown
from webui.server import LocalServer, PageMissing, PortUnavailable
from webui.shutdown import StopRequest
from webui.startup import ExitCode, StartupError, WebCore, start

KEY_SECONDS = 0.2
END_SECONDS = 4.5  # when Windows ends, it gives a program about five seconds
READY = "KYRON core ready \u2014 AI model not connected."  # if no model service is composed
CORE_READY = "KYRON core ready."
MODEL_WORDS = {ModelState.NOT_CONNECTED: "not connected", ModelState.PREPARING: "preparing",
               ModelState.AVAILABLE: "available, it loads with your first message", ModelState.READY: "ready",
               ModelState.UNAVAILABLE: "unavailable"}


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
    stopped = threading.Event()

    def windows_ends() -> None:
        """Called on another thread: Windows waits until this returns."""
        core.request_stop()
        stopped.wait(END_SECONDS)

    try:
        sign_in = SignIn()
        server = _server(core, sign_in)
        server.start()
        _say(READY if core.eren.ai_status() is None else CORE_READY, sys.stdout)
        _ModelNews(core)
        core.eren.watch_windows_end(windows_ends)
        core.eren.report_recovery(core.recovery)
        core.eren.start_is_complete()

        def show_link() -> None:
            host, port = server.address
            _say(f"Open this link within {CODE_SECONDS:.0f} seconds:\n  http://{host}:{port}/#{sign_in.new_code()}\n"
                 "Press Enter for a new link, Ctrl+C to stop.", sys.stdout)

        show_link()
        with _on_enter(show_link, core.request_stop):
            core.wait()
    except PortUnavailable as error:
        port_refused = True
        _say(str(error), sys.stderr)
    except PageMissing as error:
        _say(str(error), sys.stderr)
        core.fail(error)
    except Exception as error:  # noqa: BLE001 - whatever it is, KYRON Web still stops in the controlled way
        core.fail(error)
    _say("KYRON Web is stopping...", sys.stdout)
    server_ended = server is None or server.stop()  # first, so that nobody asks a stopping EREN
    report = core.stop()
    stopped.set()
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


class _ModelNews:
    """Prints the state of the AI model now and after every change, until KYRON Web stops."""

    def __init__(self, core: WebCore) -> None:
        self._core, self._last = core, ""
        if core.eren.ai_status() is not None:
            core.eren.add_ai_observer(self)
            self.on_ai_status()

    def on_ai_status(self, _reported: object = None) -> None:
        """Called on EREN's threads."""
        model = shown(self._core.eren.ai_status())
        words = f"AI model: {MODEL_WORDS[model.state]}{f' ({model.problem})' if model.problem else ''}."
        if words != self._last and not self._core.stop_requested:
            self._last = words
            _say(words, sys.stdout)


def _server(core: WebCore, sign_in: SignIn) -> LocalServer:
    """Return the local server for ``core``; if it is lost, KYRON Web stops."""
    def lost(error: Exception) -> None:
        core.fail(error)
        core.request_stop()

    return LocalServer(Messages(core.eren), sign_in, lost)


@contextmanager
def _on_enter(action: Callable[[], None], stop: Callable[[], None]) -> Iterator[None]:
    """Call ``action`` whenever Enter is pressed in the window. It only looks, and never waits for a key.

    ``stop``: while a key is being read, Windows gives Ctrl+C as a sign instead of a signal.
    """
    ended = threading.Event()

    def look() -> None:
        while not ended.wait(KEY_SECONDS):
            while msvcrt.kbhit():
                sign = msvcrt.getwch()
                if sign == "\r":
                    action()
                elif sign == "\x03":
                    stop()

    thread = threading.Thread(target=look, name="webui-keys", daemon=True)
    thread.start()
    try:
        yield
    finally:
        ended.set()
        thread.join(1)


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
