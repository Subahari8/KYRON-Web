"""Hand messages from the pages to EREN and keep the latest messages and answers for them (M2 step 2).

Kept in memory only, up to a limit, and gone when KYRON Web ends. Nothing here is logged. No network code.

EREN reports on its own threads and calls no observer while it holds its lock, so ``send`` may hold ours
while EREN accepts a message. That keeps every answer behind its message.

EREN's own state and the AI model are told apart, because EREN can work without a model. The model's status is
that of EREN's one Ollama manager (AI-011), asked through the facade; without one it is "not connected".
"""

from __future__ import annotations

import re
import threading
from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum

from eren.core.contracts import ErenRequest, ErenResult, ErenUnavailableError, FacadeState, FacadeStatus
from eren.core.facade import RuntimeStatus
from eren.core.web_choices import without_the_words
from eren.core.web_facade import WebFacade
from eren.core.web_notifications import News, Notifications

EVENT_LIMIT = 200  # messages and answers together
WAIT_SECONDS = 20.0


class ModelState(str, Enum):
    """The AI model for normal conversation, as a page may show it."""

    NOT_CONNECTED = "not_connected"  # no connection to a model service
    PREPARING = "preparing"  # the service or the model is being started, checked or loaded
    AVAILABLE = "available"  # Ollama answers and the model is installed, but not loaded yet
    READY = "ready"  # the model can answer now
    UNAVAILABLE = "unavailable"  # something needed is missing or has failed


_CLICK = re.compile(r"choose (\d{1,9}) (-[12]|\d{1,2})")
_MODEL_STATES = {  # the states of ``eren.ai.runtime``; any other one is a failure, also one added later
    "not_started": ModelState.NOT_CONNECTED, "stopped": ModelState.NOT_CONNECTED,
    "checking": ModelState.PREPARING, "starting": ModelState.PREPARING, "loading": ModelState.PREPARING,
    "deferred": ModelState.PREPARING, "available": ModelState.AVAILABLE, "ready": ModelState.READY,
}


@dataclass(frozen=True)
class ModelStatus:
    """The state of the model; ``problem`` says what is wrong and is empty unless something is missing."""

    state: ModelState = ModelState.NOT_CONNECTED
    problem: str = ""


@dataclass(frozen=True)
class Event:
    """One message of the user or one answer of EREN, as the page may show it."""

    number: int
    kind: str  # "message" or "answer"
    request: int  # the same for a message and its answer
    text: str
    status: str | None = None  # of an answer: completed, unsupported or error


@dataclass(frozen=True)
class Updates:
    """What a page has not seen yet."""

    events: tuple[Event, ...]
    latest: int  # what the page asks with next time
    state: str  # of EREN itself; it says nothing about the model
    model: ModelStatus
    missed: bool  # older events exist no more
    closing: bool
    step: str = ""  # which of several steps EREN is doing, without what it is
    news: News = News()  # about the notifications
    mode: str = "normal"  # normal, gaming or creation
    speaks: bool = False  # whether EREN speaks its answers
    speaking: str = ""  # why it cannot, or empty
    speaks_alerts: bool = False  # whether EREN says alerts aloud
    alert: int = 0  # the newest one that one page may speak
    missions: int = 0  # changes with every change of a mission; the page then asks for the list
    health: int = 0  # changes with every change of the health check
    experience: int = 0  # changes with every change of what EREN has learned
    show: int = 0  # changes when EREN wants to show something in the galaxy
    place: str = ""  # and what
    code: int = 0  # changes with everything about the user's code projects
    go: int = 0  # changes when EREN goes to another workspace
    to: str = ""  # and where
    projects: int = 0  # changes with everything about the user's projects
    notes: int = 0  # and about their notes and collections
    cards: int = 0  # changes with every change of a flashcard
    computer: int = 0  # changes with every measured folder and every switched startup app
    recording: int = 0  # changes when a recording begins, pauses, ends or gets a mark
    options: dict[str, object] = field(default_factory=dict)  # what the user can click now (``Choices.view``)


class Messages:
    """The conversation of this run, for any number of pages. Observes EREN until ``close()``."""

    def __init__(self, eren: WebFacade, limit: int = EVENT_LIMIT) -> None:
        self._eren, self._limit = eren, limit
        self._changed = threading.Condition()
        self._events: deque[Event] = deque()
        self._latest = 0  # counts events and changes of a state
        self._dropped = 0  # the number of the last event that was removed
        self._state = FacadeState.NOT_STARTED
        self._step = ""
        self._mode = "normal"
        self._news = News()
        self._alert = 0
        self._missions = self._health = self._experience = self._code = 0
        self._place: tuple[int, str] = (0, "")
        self._go: tuple[int, str] = (0, "")
        self._cards = self._own_notes = self._computer = self._own_cards = self._recording = self._options = 0
        self._model = ModelStatus()
        self._closing = False
        eren.add_observer(self)
        eren.add_ai_observer(self)
        eren.add_mission_observer(self)
        centre = self._centre()
        if centre is not None:
            centre.add_listener(self.on_notes)
            self.on_notes()
        self.on_status(eren.status())
        self.on_ai_status()

    def send(self, text: str) -> int:
        """Give ``text`` to EREN and return the number of the request, without waiting for the answer.

        Raises:
            InvalidRequestError: If the text is empty or too long.
            ErenUnavailableError: If EREN or KYRON Web is stopping.
        """
        request = ErenRequest(text)
        with self._changed:
            if self._closing:
                raise ErenUnavailableError("KYRON Web is stopping.")
            number = self._eren.submit(request)
            self._add("message", number, request.text)
            return number

    def choose(self, options: int, at: int) -> int:
        """Do what the user has clicked: the option ``at`` of the options with this number. Returns the number of the request, or 0 if they are not present any more. Raises as ``send``."""
        request = self._eren.click(options, at)
        if request is None:
            return 0
        with self._changed:
            if self._closing:
                raise ErenUnavailableError("KYRON Web is stopping.")
            number = self._eren.submit(request)
            self._add("message", number, request.text)
            return number

    def cancel(self, number: int) -> bool:
        """Stop EREN's answer to the request ``number``; return whether it was being made."""
        return self._eren.cancel_answer(number)

    def apps(self) -> dict[str, object]:
        """Return the approved applications, and what the user should know about their settings (``AppsView``)."""
        return asdict(self._eren.apps())

    def reset_apps(self) -> None:
        """Start again with every application OFF. Raises as ``WebFacade.reset_apps``."""
        self._eren.reset_apps()

    def set_app(self, app: str, on: bool) -> None:
        """Turn one application ON or OFF for EREN. Nothing is opened. Raises as ``WebFacade.set_app``."""
        self._eren.set_app(app, on)

    def missions(self) -> dict[str, object]:
        """Return what Mission Center shows (``eren.core.web_mission_view``)."""
        return self._eren.mission_list()

    def health(self, check: bool) -> dict[str, object]:
        """Return the last result of KYRON's look at itself; ``check``: begin a new one first, which then goes on."""
        if check:
            self._eren.check_health()
        return self._eren.health()

    def stars(self) -> dict[str, int]:
        """Return how many files every star of the galaxy holds."""
        return self._eren.knowledge_counts()

    def knowledge(self, place: str, key: int) -> dict[str, object]:
        """Return what a fixed place, or a folder that was shown, holds."""
        return self._eren.knowledge(place, key)

    def picture(self, key: int) -> bytes:
        """Return a small picture, or nothing."""
        return self._eren.picture(key)

    def open_item(self, key: int, agreed: bool) -> dict[str, object]:
        """Open a file or folder that was shown."""
        return self._eren.open_item(key, agreed)

    def describe(self, key: int, words: str) -> dict[str, object]:
        """Keep the user's words about a file that was shown."""
        return self._eren.describe_item(key, words)

    def experience(self) -> dict[str, object]:
        """Return the cards of what EREN has learned."""
        return self._eren.experience()

    def change_experience(self, what: str) -> dict[str, object]:
        """Change a card as the user wants; return the cards then, and what to tell. Raises ``ValueError`` if ``what`` is not understood."""
        told = self._eren.change_experience(what)
        return {**self._eren.experience(), "told": told}

    def code(self, what: str) -> dict[str, object]:
        """Do what the user does with a code project. Raises ``ValueError`` if ``what`` is not understood."""
        return self._eren.code(what)

    def give(self, program: int, name: str, content: bytes) -> dict[str, object]:
        """Copy a file that the user has chosen into a program of EREN."""
        return self._eren.give_file(program, name, content)

    def quick(self, what: str) -> dict[str, object]:
        """Return the messages on the user's buttons, or change them. Raises ``ValueError`` if ``what`` is not understood."""
        return self._eren.quick(what)

    def home(self, what: str) -> dict[str, object]:
        """Give the briefing to the first page (``hello``), or take where the page is, or what was clicked (``choose 17 2``). Raises ``ValueError`` if ``what`` is not understood."""
        if match := _CLICK.fullmatch(what):
            return {"request": self.choose(int(match[1]), int(match[2]))}
        return self._eren.home(what)

    def make_folders(self) -> dict[str, object]:
        """Make the missing folders of the galaxy, after the user's yes."""
        return self._eren.make_folders()

    def system(self) -> dict[str, object]:
        """Return how busy the computer is now (``SystemValues``); what cannot be read is ``None``."""
        return asdict(self._eren.system_values())

    def set_speaks(self, on: bool) -> dict[str, object]:
        """Turn EREN's voice on or off; return how it is now, and a ``problem``."""
        worked, told = self._eren.set_speaks(on)
        return self._switched(self._eren.speaks(), "" if worked else told)

    def set_alerts(self, on: bool) -> dict[str, object]:
        """Turn spoken alerts on or off; return how it is now, and a ``problem``."""
        worked, told = self._eren.set_alerts(on)
        return self._switched(self._eren.speaks_alerts(), "" if worked else told)

    def _switched(self, now: bool, problem: str) -> dict[str, object]:
        with self._changed:
            self._latest += 1  # the other pages show it too
            self._changed.notify_all()
        return {"speaks": now, "problem": problem}

    def alert_sound(self, number: int, piece: int) -> bytes:
        """Return the sound of one sentence of an alert; only the first page that asks gets it."""
        return self._eren.alert_sound(number, piece)

    def sound(self, request: int, piece: int) -> bytes:
        """Return the sound of one sentence of EREN's answer to ``request``, or nothing."""
        return self._eren.sound(request, piece)

    def _centre(self) -> Notifications | None:
        return self._eren.notifications() if hasattr(self._eren, "notifications") else None  # Desktop's has none

    def notes(self) -> dict[str, object]:
        """Return all notifications, the newest first (``Notifications.view``)."""
        centre = self._centre()
        return centre.view() if centre is not None else {"notes": [], "quiet": False, "problem": ""}

    def read_notes(self, up_to: int) -> None:
        """The user has seen the notifications up to this number."""
        if (centre := self._centre()) is not None:
            centre.mark_read(up_to)

    def clear_notes(self, up_to: int, critical: bool) -> None:
        """Remove the notifications up to this number: only the critical ones, or only all others."""
        if (centre := self._centre()) is not None:
            centre.clear(up_to, critical)

    def set_quiet(self, on: bool) -> None:
        """Begin or end Quiet Mode."""
        if (centre := self._centre()) is not None:
            centre.set_quiet(on)

    def updates(self, after: int, timeout: float = WAIT_SECONDS) -> Updates:
        """Return what came after the number ``after``; wait up to ``timeout`` seconds if there is nothing yet."""
        with self._changed:
            if after > self._latest:  # not a number of this run
                after = 0
            self._changed.wait_for(lambda: self._latest > after or self._closing, timeout)
            return Updates(tuple(event for event in self._events if event.number > after), self._latest,
                           self._state.value, self._model, after < self._dropped, self._closing, self._step, self._news, self._mode,
                           getattr(self._eren, "speaks", lambda: False)(),
                           getattr(self._eren, "speaking_problem", lambda: "Voice is not available.")(),
                           getattr(self._eren, "speaks_alerts", lambda: False)(), self._alert, self._missions, self._health, self._experience, *self._place, self._code, *self._go, self._cards, self._own_notes, self._own_cards, self._computer, self._recording, getattr(self._eren, "options", dict)())

    def close(self) -> None:
        """Free all waiting pages at once and take no more messages; may be called again."""
        self._eren.remove_observer(self)
        with self._changed:
            self._closing = True
            self._changed.notify_all()

    # -- called by EREN on its own threads ---------------------------------------------------------

    def on_status(self, status: FacadeStatus) -> None:
        """Keep the new state. "Stopped" is final: a late report of the worker may come after it."""
        with self._changed:
            step = getattr(self._eren, "progress", str)()  # KYRON Desktop's facade does no steps
            mode = getattr(self._eren, "mode", lambda: "normal")()
            alert = getattr(self._eren, "alert", int)()
            now = (status.state, step, mode, alert, getattr(self._eren, "health_news", int)(), getattr(self._eren, "experience_news", int)(),
                   getattr(self._eren, "place_to_show", lambda: (0, ""))(), getattr(self._eren, "code_news", int)(),
                   getattr(self._eren, "place_to_go", lambda: (0, ""))(), getattr(self._eren, "project_news", int)(),
                   getattr(self._eren, "note_news", int)(), getattr(self._eren, "computer_news", int)(), getattr(self._eren, "card_news", int)(), getattr(self._eren, "recording_news", int)(), getattr(self._eren, "options_news", int)())
            if now != (self._state, self._step, self._mode, self._alert, self._health, self._experience, self._place, self._code, self._go, self._cards, self._own_notes, self._computer, self._own_cards, self._recording, self._options) and self._state is not FacadeState.STOPPED:
                self._state, self._step, self._mode, self._alert, self._health, self._experience, self._place, self._code, self._go, self._cards, self._own_notes, self._computer, self._own_cards, self._recording, self._options = now
                self._latest += 1
                self._changed.notify_all()

    def on_notes(self) -> None:
        """Keep what is new about the notifications; from any thread."""
        with self._changed:
            news = self._eren.news()
            if news != self._news and not self._closing:
                self._news = news
                self._latest += 1
                self._changed.notify_all()

    def on_missions(self, _view: object) -> None:
        """Only note that something has changed; from the thread of the missions."""
        with self._changed:
            if not self._closing:
                self._missions += 1
                self._latest += 1
                self._changed.notify_all()

    def on_ai_status(self, _reported: RuntimeStatus | None = None) -> None:
        """Keep the present status of the model, not the reported one, which a newer one may have overtaken."""
        with self._changed:
            model = shown(self._eren.ai_status())
            if model != self._model and not self._closing:
                self._model = model
                self._latest += 1
                self._changed.notify_all()

    def on_result(self, result: ErenResult) -> None:
        """Keep the answer, without EREN's internal details."""
        with self._changed:
            own = result.kind not in ("chat", "card")  # "Please answer yes or no" is what the buttons are for
            if not self._closing:
                self._add("card" if result.kind == "card" else "answer", result.request_id, without_the_words(result.message) if own else result.message, result.status.value)

    def _add(self, kind: str, request: int, text: str, status: str | None = None) -> None:
        self._latest += 1
        self._events.append(Event(self._latest, kind, request, text, status))
        if len(self._events) > self._limit:
            self._dropped = self._events.popleft().number
        self._changed.notify_all()


def shown(status: RuntimeStatus | None) -> ModelStatus:
    """Translate the status of EREN's model service; without a service there is none."""
    if status is None:
        return ModelStatus()
    state = _MODEL_STATES.get(status.state.value, ModelState.UNAVAILABLE)
    if state is not ModelState.UNAVAILABLE:
        return ModelStatus(state, getattr(status, "notice", ""))  # without the service's own text, which calls "available" already "ready"
    return ModelStatus(state, status.text or "EREN's AI model is not available.")
