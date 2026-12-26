"""EREN's facade for KYRON Web: the same one, and what only a page with a local model needs (M4; Web M5).

* what names no application is conversation, also if it contains a word like "make" or "open": "make it shorter" is
  no unfinished command. A coding question is conversation too, unless it is a real command for an application
* a running answer can be stopped, by the user or because KYRON Web stops. A message that only says "stop" does it at
  once: it is noticed when it comes, not after what is running (M5-C)
* a message with several steps is done step by step (``eren.core.web_steps``)
* what the user could miss becomes a notification (``eren.core.web_notifications``)
* a request to open an application, and the answer to a question about it, is handled before everything else; the
  answer is what was really seen, not only that a mission exists (``eren.core.web_apps``)
* then a request to shut the computer down or put it to sleep (``eren.core.web_power``)
* then a request about the three modes or about how busy the computer is (``eren.core.web_modes``); in Gaming Mode EREN
  asks before the AI model answers
* then a request about downloads (``eren.core.web_downloads``)
* then a request to type into Notepad or to scroll it (``eren.core.web_typing``)
* then a request to find or open files (``eren.core.web_files``), then one about the system volume
  (``eren.core.web_sound``), then one about open windows (``eren.core.web_windows``)
* what the user tells EREN to forget also leaves the conversation of this session, which the model reads
* everything else is ``ErenFacade``, unchanged

Remembered facts are not given to the model (Owner decision M10-D2).
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from eren.ai.web import WebAIService
from eren.conversation.coding import is_coding_request
from eren.conversation.control import is_stop
from eren.conversation.handler import NOT_UNDERSTOOD_MESSAGE, Outcome, OutcomeKind
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import ERROR_MESSAGE, ErenFacade
from eren.core.web_apps import AppAnswer, AppControl
from eren.core.web_downloads import DownloadControl
from eren.core.web_files import FileControl
from eren.core.web_modes import ModeControl
from eren.core.web_notifications import News, Notifications
from eren.core.web_power import PowerControl
from eren.core.web_sound import SoundControl
from eren.core.web_steps import StepControl
from eren.core.web_typing import TypingControl
from eren.core.web_windows import WindowControl
from eren.engines.apps import AppsView, SettingsProblem  # noqa: F401 - the page's server needs the second one
from eren.engines.system import SystemValues
from eren.memory.commands import CommandKind, MemoryCommand
from eren.planning.plan import is_mission_request

_LOGGER = logging.getLogger(__name__)
APP_RESULT_KIND = "app"  # ``ErenResult.kind`` of an answer about an application
WINDOW_RESULT_KIND = "window"  # and about open windows
SOUND_RESULT_KIND = "sound"  # and about the system volume
FILE_RESULT_KIND = "file"  # and about files and folders
TYPING_RESULT_KIND = "typing"  # and about typing and scrolling in Notepad
POWER_RESULT_KIND = "power"  # and about shutdown and sleep
STEPS_RESULT_KIND = "steps"  # and about several steps
DOWNLOADS_RESULT_KIND = "downloads"  # and about downloads
MODE_RESULT_KIND = "mode"  # and about modes and measurements
NOTES_RESULT_KIND = "notifications"  # and about notifications and Quiet Mode
CONTROL_RESULT_KIND = "control"  # and about stop, what EREN can do, and what it cannot
STOP_SECONDS = 2.0  # for work that has only just begun and cannot be stopped in its first moment
STOPPED = "I stopped what I was doing."
NOTHING_RUNNING = "Nothing was running."
NOT_BEGUN = "I did not start this, because you said stop."


class _Conversation:
    """Passes on what the handler understood, but gives to the conversation what is no command."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler

    def handle(self, text: str) -> Outcome:
        outcome = self._handler.handle(text)
        thought = outcome.thought
        if outcome.kind is OutcomeKind.UNDERSTOOD:
            talk = not is_mission_request(thought) and is_coding_request(text)
        else:
            talk = (thought.engine is None and thought.target is None) or is_coding_request(text)
        if not talk:
            return outcome
        return replace(outcome, kind=OutcomeKind.NOT_UNDERSTOOD, message=NOT_UNDERSTOOD_MESSAGE)


class WebFacade(ErenFacade):
    """The one entry of ``webui`` to EREN."""

    def __init__(self, handler: Any, *, chat: WebAIService | None = None, apps: AppControl | None = None,
                 windows: WindowControl | None = None, sound: SoundControl | None = None,
                 workspace_files: FileControl | None = None, typing: TypingControl | None = None,
                 power: PowerControl | None = None, steps: StepControl | None = None,
                 notifications: Notifications | None = None, downloads: DownloadControl | None = None,
                 modes: ModeControl | None = None, **parts: Any) -> None:
        """Take the parts of ``ErenFacade``; ``chat`` can be stopped, ``apps`` opens applications, ``windows`` manages
        open windows, ``sound`` changes the system volume, ``workspace_files`` finds and opens files,
        ``typing`` types into Notepad, ``power`` shuts the computer down, ``steps`` does several things
        in one message, ``notifications`` keeps what the user could miss, ``downloads`` sorts downloads,
        ``modes`` holds the present mode and measures how busy the computer is."""
        super().__init__(handler if chat is None else _Conversation(handler), chat=chat, **parts)
        self._answers = chat
        self._apps = apps
        self._windows = windows
        self._sound = sound
        self._workspace_files = workspace_files
        self._typing = typing
        self._power = power
        self._steps = steps
        self._notes = notifications
        self._downloads = downloads
        self._modes = modes
        self._cancelled = 0  # the request that the user has stopped last
        self._last_id = 0
        self._stopped_before = 0  # earlier messages that have not begun are not started any more
        self._stops: deque[tuple[bool, int]] = deque()  # for every stop: was something running, how many were waiting
        self._kind = ""  # of the part that has answered last, with its name for the log
        self._name = ""

    def submit(self, request: ErenRequest) -> int:
        """Queue ``request``. If it only says "stop", also end the present work now, without waiting for it."""
        stop = isinstance(request, ErenRequest) and is_stop(request.text)
        aside = stop and self._downloads is not None and self._downloads.stop_automatic()  # it belongs to no message
        with self._lock:
            now = self._current
            if stop:
                self._stopped_before = self._last_id + 1
                self._stops.append((now is not None or aside, self._pending))
        try:
            number = super().submit(request)
        except Exception:
            if stop:
                self._stops.pop()
            raise
        self._last_id = number
        if stop and now is not None and not self.cancel_answer(now):
            threading.Thread(target=self._stop_soon, args=(now,), name="eren-stop", daemon=True).start()
        return number

    def _stop_soon(self, request_id: int) -> None:
        """Work that has only just begun may not be ready to be stopped in its first moment."""
        end = time.monotonic() + STOP_SECONDS
        while time.monotonic() < end and self._current == request_id and not self.cancel_answer(request_id):
            time.sleep(0.05)

    def notifications(self) -> Notifications | None:
        """Return the notification centre, if there is one."""
        return self._notes

    def news(self) -> News:
        """Return how many notifications are unread, the newest one, and whether Quiet Mode is on."""
        return self._notes.news() if self._notes is not None else News()

    def report_recovery(self, lines: tuple[str, ...]) -> None:
        """Keep the recovery report of this start as notifications."""
        if self._notes is not None:
            self._notes.recovered(lines)

    def mode(self) -> str:
        """Return the present mode: ``normal``, ``gaming`` or ``creation``."""
        return self._modes.mode if self._modes is not None else "normal"

    def system_values(self) -> SystemValues:
        """Return how busy the computer is now. It may take a few seconds; what cannot be read is ``None``."""
        return self._modes.values() if self._modes is not None else SystemValues()

    def progress(self) -> str:
        """Return which of several steps is being done ("Step 2 of 3"), or an empty text."""
        return self._steps.progress if self._steps is not None else ""

    def watch_windows_end(self, ends: Callable[[], None]) -> bool:
        """Call ``ends`` once, on a thread of its own, when Windows ends (Web M5-B5). Windows waits a few seconds for it.

        Returns whether that can be heard; everything else works without it.
        """
        return self._power is not None and self._power.watch_end(ends)

    def apps(self) -> AppsView:
        """Return the approved applications with their ON/OFF setting (Web M5-A)."""
        return self._apps.view() if self._apps is not None else AppsView(())

    def set_app(self, app: str, on: bool) -> None:
        """Turn one application ON or OFF for EREN. It opens, closes and changes nothing in Windows.

        Raises:
            KeyError: If ``app`` is not an approved application.
            SettingsProblem: If the settings cannot be read or saved; nothing has changed then.
        """
        if self._apps is None:
            raise KeyError(app)
        self._apps.set_on(app, on)

    def reset_apps(self) -> None:
        """Start again with every application OFF, if the settings are unusable and the user wants it.

        Raises:
            SettingsProblem: If that is not needed or not possible; nothing has changed then.
        """
        if self._apps is not None:
            self._apps.reset()

    def start(self) -> None:
        if self._notes is not None:
            self._notes.begin()
            self.add_ai_observer(self._notes)
        if self._apps is not None:
            self._apps.begin()
            view = self._apps.view() if self._notes is not None else None
            if self._notes is not None and view is not None and not view.usable:
                self._notes.settings_unusable(view.note or "The application settings cannot be used.")
        if self._windows is not None:
            self._windows.begin()
        if self._downloads is not None:
            self._downloads.begin()
        if self._modes is not None:
            self._modes.begin(self._notify_status)
        super().start()

    def cancel_answer(self, request_id: int) -> bool:
        """Stop the work on ``request_id`` if it is being done now: a countdown, a search for files, waiting for an
        application, Notepad, a file, a window or the sound, or the model's answer. Never waits. It ends no application.
        """
        stopped = self._cancel_work(request_id)
        if stopped:
            self._cancelled = request_id
        return stopped

    def _cancel_work(self, request_id: int) -> bool:
        with self._lock:
            now = self._current == request_id
        steps = now and self._steps is not None and self._steps.cancel()  # and the part that does the present step
        if now and any(part is not None and part.cancel() for part in (
                self._apps, self._power, self._modes, self._downloads, self._typing, self._workspace_files, self._sound, self._windows)):
            return True
        return steps or (now and self._answers is not None and self._answers.cancel())

    def stop(self) -> None:
        """Stop a running answer first: nobody will read it, and it must not hold up the stop."""
        if self._steps is not None:
            self._steps.close()
        if self._answers is not None:
            self._answers.close()
        if self._apps is not None:
            self._apps.close()
        if self._power is not None:
            self._power.close()
        if self._modes is not None:
            self._modes.close()
        if self._downloads is not None:
            self._downloads.close()
        if self._typing is not None:
            self._typing.close()
        if self._windows is not None:
            self._windows.close()
        if self._sound is not None:
            self._sound.close()
        if self._workspace_files is not None:
            self._workspace_files.close()
        super().stop()

    def _answer(self, request_id: int, request: ErenRequest) -> ErenResult:
        """Answer, and keep a notification if it took long and nobody stopped it."""
        began = time.monotonic()
        result = self._answer_now(request_id, request)
        if self._notes is not None and self._cancelled != request_id and self._state is not FacadeState.STOPPED:
            self._notes.finished(result, time.monotonic() - began)
        return result

    def _answer_now(self, request_id: int, request: ErenRequest) -> ErenResult:
        """Look for a stop, several steps and then a request for one of the parts; never logs a text."""
        self._kind, self._name = CONTROL_RESULT_KIND, "control"
        if self._modes is not None and request_id >= self._stopped_before and (
                message := self._modes.agreed(request.text)) is not None:
            try:
                return super()._answer(request_id, ErenRequest(message))
            finally:
                self._modes.answered()
        try:
            if is_stop(request.text):
                answer: AppAnswer | None = self._after_stop(request.text)
            elif request_id < self._stopped_before:
                answer = AppAnswer(ResultStatus.UNSUPPORTED, NOT_BEGUN, "not begun")
            else:
                answer = self._steps.answer(request.text, self._by_parts, self._notify_status) if self._steps else None
                if answer is not None and self._steps is not None and self._steps.had_several:
                    self._kind, self._name = STEPS_RESULT_KIND, "steps"
                if answer is None:
                    answer = self._by_parts(request.text)
                if answer is None and self._steps is not None:
                    self._kind, self._name = CONTROL_RESULT_KIND, "control"
                    answer = self._steps.last(request.text)
        except Exception as error:  # noqa: BLE001 - every failure becomes an error result
            _LOGGER.error("EREN request %d %s failed: %s.", request_id, self._name, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=self._kind,
                              message=ERROR_MESSAGE, reason=type(error).__name__, error=type(error).__name__)
        if answer is None:
            return super()._answer(request_id, request)
        with self._lock:
            self._briefed = False  # this was the first message after a briefing
        _LOGGER.info("EREN request %d %s (%s: %s).", request_id, answer.status.value, self._name, answer.reason)
        return ErenResult(request_id=request_id, status=answer.status, kind=self._kind, message=answer.message,
                          reason=answer.reason)

    def _after_stop(self, text: str) -> AppAnswer:
        """Say what "stop" has done; it was done when the message came. It is also a no to every question."""
        running, waiting = self._stops.popleft() if self._stops else (False, 0)
        if self._steps is not None:
            self._steps.drop()
        answer = self._by_parts(text)
        self._kind, self._name = CONTROL_RESULT_KIND, "control"
        if not running and not waiting:
            return answer or AppAnswer(ResultStatus.COMPLETED, NOTHING_RUNNING, "nothing to stop")
        rest = f" {waiting} waiting message{'s were' if waiting > 1 else ' was'} not started." if waiting else ""
        return AppAnswer(ResultStatus.COMPLETED, STOPPED + rest, "stop")

    def _by_parts(self, text: str) -> AppAnswer | None:
        """Give ``text`` to the part that understands it: applications, power, notifications, modes, downloads,
        typing, files, sound, windows."""
        self._kind, self._name = APP_RESULT_KIND, "application"
        answer: AppAnswer | None = self._apps.answer(text) if self._apps is not None else None
        if self._power is not None:
            if answer is not None:
                self._power.drop_question()
            else:
                self._kind, self._name = POWER_RESULT_KIND, "power"
                answer = self._power.answer(text)
        if answer is None and self._notes is not None:
            self._kind, self._name = NOTES_RESULT_KIND, "notifications"
            answer = self._notes.answer(text)
        if self._modes is not None:
            if answer is not None:
                self._modes.drop_question()
            else:
                self._kind, self._name = MODE_RESULT_KIND, "mode"
                answer = self._modes.answer(text)
        if self._downloads is not None:
            if answer is not None:
                self._downloads.drop_question()
            else:
                self._kind, self._name = DOWNLOADS_RESULT_KIND, "downloads"
                answer = self._downloads.answer(text)
        if answer is None and self._typing is not None:
            self._kind, self._name = TYPING_RESULT_KIND, "typing"
            answer = self._typing.answer(text)
        if self._workspace_files is not None:
            if answer is not None:
                self._workspace_files.drop_question()
            else:
                self._kind, self._name = FILE_RESULT_KIND, "file"
                answer = self._workspace_files.answer(text)
        if answer is None and self._sound is not None:
            self._kind, self._name = SOUND_RESULT_KIND, "sound"
            answer = self._sound.answer(text)
        if self._windows is not None:
            if answer is not None:
                self._windows.drop_question()
            else:
                self._kind, self._name = WINDOW_RESULT_KIND, "window"
                answer = self._windows.answer(text)
                if answer is not None and self._workspace_files is not None:
                    self._workspace_files.drop_question(numbers=True)
        return answer

    def _answer_chat(self, request_id: int, text: str, outcome: Outcome) -> ErenResult:
        question = self._modes.ask_before_ai(text) if self._modes is not None else None
        if question is None:
            return super()._answer_chat(request_id, text, outcome)
        _LOGGER.info("EREN request %d completed (mode: question before the AI model).", request_id)
        return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=MODE_RESULT_KIND, message=question,
                          reason="question: ai")

    def _answer_memory(self, request_id: int, command: MemoryCommand, outcome: Outcome) -> ErenResult:
        result = super()._answer_memory(request_id, command, outcome)
        if command.kind is CommandKind.FORGET and self._session is not None:
            self._session.clear()
        return result
