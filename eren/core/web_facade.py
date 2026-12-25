"""EREN's facade for KYRON Web: the same one, and what only a page with a local model needs (M4; Web M5).

* what names no application is conversation, also if it contains a word like "make" or "open": "make it shorter" is
  no unfinished command. A coding question is conversation too, unless it is a real command for an application
* a running answer can be stopped, by the user or because KYRON Web stops
* a request to open an application, and the answer to a question about it, is handled before everything else; the
  answer is what was really seen, not only that a mission exists (``eren.core.web_apps``)
* then a request to shut the computer down or put it to sleep (``eren.core.web_power``)
* then a request to type into Notepad or to scroll it (``eren.core.web_typing``)
* then a request to find or open files (``eren.core.web_files``), then one about the system volume
  (``eren.core.web_sound``), then one about open windows (``eren.core.web_windows``)
* what the user tells EREN to forget also leaves the conversation of this session, which the model reads
* everything else is ``ErenFacade``, unchanged

Remembered facts are not given to the model (Owner decision M10-D2).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from eren.ai.web import WebAIService
from eren.conversation.coding import is_coding_request
from eren.conversation.handler import NOT_UNDERSTOOD_MESSAGE, Outcome, OutcomeKind
from eren.core.contracts import ErenRequest, ErenResult, ResultStatus
from eren.core.facade import ERROR_MESSAGE, ErenFacade
from eren.core.web_apps import AppAnswer, AppControl
from eren.core.web_files import FileControl
from eren.core.web_power import PowerControl
from eren.core.web_sound import SoundControl
from eren.core.web_typing import TypingControl
from eren.core.web_windows import WindowControl
from eren.engines.apps import AppsView, SettingsProblem  # noqa: F401 - the page's server needs the second one
from eren.memory.commands import CommandKind, MemoryCommand
from eren.planning.plan import is_mission_request

_LOGGER = logging.getLogger(__name__)
APP_RESULT_KIND = "app"  # ``ErenResult.kind`` of an answer about an application
WINDOW_RESULT_KIND = "window"  # and about open windows
SOUND_RESULT_KIND = "sound"  # and about the system volume
FILE_RESULT_KIND = "file"  # and about files and folders
TYPING_RESULT_KIND = "typing"  # and about typing and scrolling in Notepad
POWER_RESULT_KIND = "power"  # and about shutdown and sleep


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
                 power: PowerControl | None = None, **parts: Any) -> None:
        """Take the parts of ``ErenFacade``; ``chat`` can be stopped, ``apps`` opens applications, ``windows`` manages
        open windows, ``sound`` changes the system volume, ``workspace_files`` finds and opens files,
        ``typing`` types into Notepad, ``power`` shuts the computer down."""
        super().__init__(handler if chat is None else _Conversation(handler), chat=chat, **parts)
        self._answers = chat
        self._apps = apps
        self._windows = windows
        self._sound = sound
        self._workspace_files = workspace_files
        self._typing = typing
        self._power = power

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
        if self._apps is not None:
            self._apps.begin()
        if self._windows is not None:
            self._windows.begin()
        super().start()

    def cancel_answer(self, request_id: int) -> bool:
        """Stop the work on ``request_id`` if it is being done now: a countdown, a search for files, waiting for an
        application, Notepad, a file, a window or the sound, or the model's answer. Never waits. It ends no application.
        """
        with self._lock:
            now = self._current == request_id
        if now and any(part is not None and part.cancel() for part in (
                self._apps, self._power, self._typing, self._workspace_files, self._sound, self._windows)):
            return True
        return now and self._answers is not None and self._answers.cancel()

    def stop(self) -> None:
        """Stop a running answer first: nobody will read it, and it must not hold up the stop."""
        if self._answers is not None:
            self._answers.close()
        if self._apps is not None:
            self._apps.close()
        if self._power is not None:
            self._power.close()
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
        """Look for a request about an application first, then power, typing, files, sound, windows; never logs a text."""
        kind, name = APP_RESULT_KIND, "application"
        try:
            answer: AppAnswer | None = self._apps.answer(request.text) if self._apps is not None else None
            if self._power is not None:
                if answer is not None:
                    self._power.drop_question()
                else:
                    kind, name = POWER_RESULT_KIND, "power"
                    answer = self._power.answer(request.text)
            if answer is None and self._typing is not None:
                kind, name = TYPING_RESULT_KIND, "typing"
                answer = self._typing.answer(request.text)
            if self._workspace_files is not None:
                if answer is not None:
                    self._workspace_files.drop_question()
                else:
                    kind, name = FILE_RESULT_KIND, "file"
                    answer = self._workspace_files.answer(request.text)
            if answer is None and self._sound is not None:
                kind, name = SOUND_RESULT_KIND, "sound"
                answer = self._sound.answer(request.text)
            if self._windows is not None:
                if answer is not None:
                    self._windows.drop_question()
                else:
                    kind, name = WINDOW_RESULT_KIND, "window"
                    answer = self._windows.answer(request.text)
                    if answer is not None and self._workspace_files is not None:
                        self._workspace_files.drop_question(numbers=True)
        except Exception as error:  # noqa: BLE001 - every failure becomes an error result
            _LOGGER.error("EREN request %d %s failed: %s.", request_id, name, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=kind,
                              message=ERROR_MESSAGE, reason=type(error).__name__, error=type(error).__name__)
        if answer is None:
            return super()._answer(request_id, request)
        with self._lock:
            self._briefed = False  # this was the first message after a briefing
        _LOGGER.info("EREN request %d %s (%s: %s).", request_id, answer.status.value, name, answer.reason)
        return ErenResult(request_id=request_id, status=answer.status, kind=kind, message=answer.message,
                          reason=answer.reason)

    def _answer_memory(self, request_id: int, command: MemoryCommand, outcome: Outcome) -> ErenResult:
        result = super()._answer_memory(request_id, command, outcome)
        if command.kind is CommandKind.FORGET and self._session is not None:
            self._session.clear()
        return result
