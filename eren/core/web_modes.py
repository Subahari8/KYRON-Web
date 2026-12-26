"""KYRON Web's three modes, and how busy the computer is (Web M5-F1; Owner decisions MO-1 to MO-5).

* **Gaming**: KYRON's AI models leave the video memory, only critical notifications pop up, and before the AI model
  answers, EREN asks. Everything else works as always.
* **Creation**: EREN asks whether to record or to edit, and opens OpenShot. The AI model stays available.
* **Normal**: as usual. After every start of KYRON the mode is Normal; it is not saved.

When a game begins, Gaming Mode turns on by itself, and when it has ended, the earlier mode returns (Web M5-F2, MO-6 to
MO-9). What the user has said about the mode since then wins.

KYRON never ends, slows down or changes a game or another program. Values, texts and names of games are never logged.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from enum import Enum
from pathlib import Path, PureWindowsPath

from eren.ai.web import Freed, WebRuntime
from eren.conversation.modes import CREATION, GAMING, NORMAL, number_of, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_notifications import Notifications
from eren.engines.games import Added, Events, GameWatch, Short
from eren.engines.system import SystemState, SystemValues

_LOGGER = logging.getLogger(__name__)

FREE_SECONDS = 14.0  # longer than the manager tries it, so that its result is told
QUESTION_SECONDS = 120.0
OPEN_EDITOR = "open openshot"

RECORDING = "Shall I prepare recording, sir?"
RECORD_OR_EDIT = "Would you like to record or to edit?"
ASK_AI = "Gaming Mode is on, and an answer of the AI model could slow down your game. Answer anyway? Please answer yes or no."
NO_AI = "All right, I do not ask the AI model."
DECLINED = "All right."
NO_GAME = "No game that I know is running. If one is, say \"this is a game\" right after you have used it."
NO_PROGRAM = "I have not seen a program that could be a game yet. Please use the game for a moment, come back and say it again."
IS_IT_A_GAME = "The last other program was \"{name}\". Shall I treat it as a game? Please answer yes or no."
KNOWN_BY_THEMSELVES = "Games from Epic, Steam, F:\\Games and E:\\Game are recognised by themselves."
NO_OWN_GAMES = f"Your own list is empty. {KNOWN_BY_THEMSELVES}"
NO_SUCH_GAME = "That number is not in your list of games."
_CHANGED = {Added.DONE: "\"{name}\" is on your list of games now.", Added.ALREADY: "I know \"{name}\" as a game already.",
            Added.FULL: "Your list of games is full.", Added.NOT_SAVED: "I could not save your list of games. Nothing was changed."}
_REMOVED = {Added.DONE: "\"{name}\" is not on your list of games any more. The program itself was not touched.",
            Added.ALREADY: NO_SUCH_GAME, Added.NOT_SAVED: _CHANGED[Added.NOT_SAVED]}
NOT_AVAILABLE = "Not available"
NO_HEAT = "The processor's temperature cannot be read on this PC."
_FREED = {
    Freed.DONE: "KYRON's AI model has left the video memory.",
    Freed.NOTHING: "No AI model of KYRON was in the video memory.",
    Freed.NO_SERVICE: "Ollama does not answer, so there was no AI model to take out of the video memory.",
    Freed.FAILED: "I could not take KYRON's AI model out of the video memory.",
    Freed.LATER: "KYRON's AI model leaves the video memory as soon as Ollama is ready for it.",
}
_NAMES = {GAMING: "Gaming Mode", CREATION: "Creation Mode", NORMAL: "Normal Mode"}
_RECORD = re.compile(r"(?:please )?(?:(?:i (?:want|would like) to|let'?s) )?(?:record|recording)(?: please)?", re.IGNORECASE)
_EDIT = re.compile(r"(?:please )?(?:(?:i (?:want|would like) to|let'?s) )?(?:edit|editing)(?: please)?", re.IGNORECASE)


class _Ask(Enum):
    RECORDING = "recording"
    RECORD_OR_EDIT = "record or edit"
    AI = "ai"
    GAME = "game"


class ModeControl:
    """The present mode and its questions. ``answer`` is called on EREN's request worker only."""

    def __init__(self, system: SystemState, open_app: Callable[[str], AppAnswer | None], runtime: WebRuntime | None = None,
                 *, games: GameWatch | None = None, notes: Notifications | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """``open_app`` hands one request to the applications; ``runtime`` is EREN's one Ollama manager; ``games``
        notices games, and ``notes`` keeps what the user could miss meanwhile."""
        self._system, self._open_app, self._runtime, self._clock = system, open_app, runtime, clock
        self._games, self._notes = games, notes
        self._program: Path | None = None  # that the question about a game means
        self._changing = threading.RLock()  # the mode is changed by the user and by the watcher of games
        self._before: str | None = None  # the mode before a game, as long as the user says nothing about it
        self._changed: Callable[[], None] = lambda: None
        self._mode = NORMAL
        self._question: tuple[_Ask, float, str] | None = None  # what was asked, when, and the message for the AI model
        self._agreed = False  # the user has just said yes to one answer of the AI model
        self._stopped = threading.Event()
        self._waiting = self._closed = False

    @property
    def mode(self) -> str:
        """Return ``normal``, ``gaming`` or ``creation``; from any thread."""
        return self._mode

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts: notice games from now on; ``changed`` is called when one has changed the mode."""
        self._changed = changed
        if self._games is not None and not self._games.begin(Events(self._game_began, self._game_ended, self._short)) and (
                self._notes is not None):
            self._notes.game_list_unusable()

    def values(self) -> SystemValues:
        """Return how busy the computer is; from any thread."""
        return self._system.values()

    def cancel(self) -> bool:
        """Stop waiting for Ollama, from any thread; return whether that was going on."""
        waiting = self._waiting
        if waiting:
            self._stopped.set()
        return waiting

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closed = True
        self._stopped.set()
        if self._games is not None:
            self._games.close()

    def drop_question(self) -> None:
        """Another part has answered, so an open question is over."""
        self._question = None

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with modes or measurements."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            reply = self._reply(question[0], TO_EREN.sub("", " ".join(text.split())).strip(" .!?"))
            if reply is not None:
                return reply
        wish = understand(text)
        if wish is None:
            return None
        if wish in (GAMING, CREATION, NORMAL, "end"):
            with self._changing:
                self._before = None  # from now on the user's own choice counts, also after the game
        if wish == GAMING:
            return self._gaming()
        if wish == CREATION:
            self._change(CREATION)
            return self._ask(_Ask.RECORD_OR_EDIT, f"Creation Mode is on. {RECORD_OR_EDIT}")
        if wish in (NORMAL, "end"):
            was, _ = self._mode, self._change(NORMAL)
            return _done("Normal Mode is on already." if was == NORMAL else "Normal Mode is on. Everything works as usual.", wish)
        if wish == "which":
            return _done(f"{_NAMES[self._mode]} is on.", wish)
        if wish in ("game", "games", "add game", "remove game"):
            return self._about_games(wish, number_of(text))
        return _done(told(wish, self._system.values()), wish)

    # -- the AI model in Gaming Mode -------------------------------------------------------------------------------

    def ask_before_ai(self, text: str) -> str | None:
        """The AI model would answer ``text`` now. Return the question to ask first, or ``None`` to go ahead."""
        if self._mode != GAMING or self._agreed:
            return None
        self._question = (_Ask.AI, self._clock(), text)
        return ASK_AI

    def agreed(self, text: str) -> str | None:
        """If ``text`` is the yes to that question, return the message that the AI model shall answer."""
        question = self._question
        if (question is None or question[0] is not _Ask.AI or self._clock() - question[1] >= QUESTION_SECONDS
                or not YES.fullmatch(TO_EREN.sub("", " ".join(text.split())).strip(" .!?"))):
            return None
        self._question, self._agreed = None, True
        return question[2]

    def answered(self) -> None:
        """That one answer has been given; the next one needs a new yes."""
        self._agreed = False

    def may_answer(self, agreed: bool) -> bool:
        """Whether the AI model may answer a message that has waited; Gaming Mode may have begun meanwhile."""
        return agreed or self._mode != GAMING

    def ai_ended(self) -> None:
        """The AI model has answered. If Gaming Mode began meanwhile, it still has to leave the video memory."""
        if self._mode == GAMING and self._runtime is not None:
            self._runtime.spare_memory()

    # -- the parts -------------------------------------------------------------------------------------------------

    def _gaming(self) -> AppAnswer:
        already = self._mode == GAMING
        self._change(GAMING)
        freed = self._free()
        if already:
            return _done(f"Gaming Mode is on already. {freed}".strip(), GAMING)
        return self._ask(_Ask.RECORDING, f"Gaming Mode is on. {freed} {RECORDING}".replace("  ", " "))

    def _free(self) -> str:
        """Free the video memory and say what came of it; wait a few seconds at most."""
        if self._runtime is None:
            return ""
        if self._runtime.is_answering:
            self._runtime.spare_memory()
            return _FREED[Freed.LATER]
        self._stopped.clear()
        self._waiting = True
        try:
            freeing, end = self._runtime.spare_memory(), time.monotonic() + FREE_SECONDS
            while not freeing.done.wait(0.05) and time.monotonic() < end and not self._stopped.is_set() and not self._closed:
                pass
            return _FREED[freeing.how]
        finally:
            self._waiting = False

    def _change(self, mode: str) -> None:
        with self._changing:
            if mode != GAMING and self._runtime is not None:
                self._runtime.use_memory()
            if mode != self._mode:
                self._mode = mode
                _LOGGER.info("Mode: %s.", mode)

    # -- games, on the thread of their watcher ----------------------------------------------------------------------

    def _game_began(self) -> None:
        with self._changing:
            if self._mode == GAMING:
                return  # the user has chosen it, so it also stays afterwards
            self._before = self._mode
            self._change(GAMING)
            if self._runtime is not None:
                self._runtime.spare_memory()  # nobody waits for the result
        self._changed()
        if self._notes is not None:
            self._notes.game_began()

    def _game_ended(self) -> None:
        with self._changing:
            before, self._before = self._before, None
            if before is None:
                return
            self._change(before)
        self._changed()
        if self._notes is not None:
            self._notes.game_ended()

    def _short(self, what: Short) -> None:
        if self._notes is not None:
            self._notes.short_of(what)

    def _about_games(self, wish: str, number: int) -> AppAnswer:
        """Answer about games. Names are for the answer only."""
        games = self._games
        if games is None:
            return AppAnswer(ResultStatus.UNSUPPORTED, NO_GAME, wish)
        if wish == "game":
            return _done(f"Yes, a game is running: {name}." if (name := games.running()) else NO_GAME, wish)
        own = games.own()
        if wish == "games":
            lines = [f"{at}. {PureWindowsPath(one).name}" for at, one in enumerate(own, 1)]
            return _done("\n".join(("Your own list:", *lines, KNOWN_BY_THEMSELVES)) if own else NO_OWN_GAMES, wish)
        if wish == "remove game":
            if not 1 <= number <= len(own):
                return AppAnswer(ResultStatus.UNSUPPORTED, NO_SUCH_GAME, wish)
            return _changed(games.remove(own[number - 1]), _REMOVED, own[number - 1], wish)
        program = games.last_other()
        if program is None:
            return AppAnswer(ResultStatus.UNSUPPORTED, NO_PROGRAM, wish)
        self._program = program
        return self._ask(_Ask.GAME, IS_IT_A_GAME.format(name=program.name))

    def _ask(self, kind: _Ask, message: str) -> AppAnswer:
        self._question = (kind, self._clock(), "")
        return AppAnswer(ResultStatus.COMPLETED, message, f"question: {kind.value}")

    def _reply(self, kind: _Ask, text: str) -> AppAnswer | None:
        """Return what follows from ``text`` as the answer to a question, or ``None`` if it is something else."""
        if NO.fullmatch(text):
            return AppAnswer(ResultStatus.COMPLETED, NO_AI if kind is _Ask.AI else DECLINED, "declined")
        if kind is _Ask.GAME and YES.fullmatch(text) and self._games is not None and self._program is not None:
            return _changed(self._games.add(self._program), _CHANGED, str(self._program), "add game")
        if kind is _Ask.RECORD_OR_EDIT:
            if YES.fullmatch(text):
                return self._ask(kind, RECORD_OR_EDIT)
            return self._open_app(OPEN_EDITOR) if _RECORD.fullmatch(text) or _EDIT.fullmatch(text) else None
        if kind is _Ask.RECORDING and (YES.fullmatch(text) or _RECORD.fullmatch(text)):
            return self._open_app(OPEN_EDITOR)
        return None


def told(what: str, values: SystemValues) -> str:
    """Say ``what`` of the measurements: one of them, or ``values`` for all."""
    graphics = f"Graphics card: {_percent(values.graphics)}."
    heat = f"Graphics card: {values.graphics_temperature} °C." if values.graphics_temperature is not None else (
        f"The graphics card's temperature: {NOT_AVAILABLE}.")
    lines = {
        "processor": [f"Processor: {_percent(values.processor)}."],
        "memory": [f"Memory: {_size(values.memory_used, values.memory_total)}."],
        "graphics": [graphics, f"Video memory: {_size(values.video_used, values.video_total)}."],
        "disk": [f"Busiest disk: {_percent(values.disk)}."],
        "temperature": [heat, NO_HEAT],
    }
    if what in lines:
        return "\n".join(lines[what])
    return "\n".join((*lines["processor"], *lines["memory"], *lines["graphics"], *lines["disk"], heat))


def _percent(number: int | None) -> str:
    return NOT_AVAILABLE if number is None else f"{number}% busy"


def _size(used: float | None, total: float | None) -> str:
    return NOT_AVAILABLE if used is None or total is None else f"{used} of {total} GB used, {max(total - used, 0):.1f} GB free"


def _changed(how: Added, texts: dict[Added, str], program: str, reason: str) -> AppAnswer:
    status = ResultStatus.COMPLETED if how in (Added.DONE, Added.ALREADY) else ResultStatus.UNSUPPORTED
    return AppAnswer(status, texts[how].format(name=PureWindowsPath(program).name), reason)


def _done(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)
