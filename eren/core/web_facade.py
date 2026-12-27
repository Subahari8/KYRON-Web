"""EREN's facade for KYRON Web: the same one, and what only a page with a local model needs (M4; Web M5).

* what names no application is conversation, also if it contains a word like "make" or "open": "make it shorter" is
  no unfinished command. A coding question is conversation too, unless it is a real command for an application
* a running answer can be stopped, by the user or because KYRON Web stops. A message that only says "stop" does it at
  once: it is noticed when it comes, not after what is running (M5-C)
* the AI model answers beside everything else, so that commands need not wait for it (``eren.core.web_answers``, M5-H)
* a message with several steps is done step by step (``eren.core.web_steps``)
* what the user could miss becomes a notification (``eren.core.web_notifications``)
* a request to open an application, and the answer to a question about it, is handled before everything else; the
  answer is what was really seen, not only that a mission exists (``eren.core.web_apps``)
* then a request to shut the computer down or put it to sleep (``eren.core.web_power``)
* then a request about the three modes or about how busy the computer is (``eren.core.web_modes``); in Gaming Mode EREN
  asks before the AI model answers
* EREN speaks its answers if the user wants it (``eren.voice.speaking``, VO2), and important alerts (``eren.voice.alerts``, VO3)
* then a request about downloads (``eren.core.web_downloads``)
* then a request to type into Notepad or to scroll it (``eren.core.web_typing``)
* then a request to find or open files (``eren.core.web_files``), then one about the system volume
  (``eren.core.web_sound``), then one about open windows (``eren.core.web_windows``)
* what the user tells EREN to forget also leaves the conversation of this session, which the model reads
* what nobody understands may be a sentence that the user has taught EREN (``eren.core.web_experience``, E1)
* what still nobody understands may be a command in the user's own words: EREN asks "Did you mean ...?" (``eren.core.web_guess``)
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
from typing import TYPE_CHECKING, Any

from eren.ai.web import CUT_OFF, WebAIService
from eren.conversation.coding import is_coding_request
from eren.conversation import mistakes
from eren.conversation.continuity import local_now
from eren.conversation.daily import briefing_text
from eren.conversation.control import is_stop, voice_wish
from eren.conversation.handler import NOT_UNDERSTOOD_MESSAGE, Outcome, OutcomeKind
from eren.core import web_experience, web_mission_view
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, FacadeStatus, ResultStatus
from eren.core.facade import ERROR_MESSAGE, ErenFacade
from eren.core.web_answers import Answers, Question
from eren.core.web_apps import AppAnswer, AppControl
from eren.core.web_details import DetailControl
from eren.core.web_recording import RecordControl
from eren.core.web_downloads import DownloadControl
from eren.core.web_experience import ExperienceControl
from eren.core.web_flashcards import FlashcardControl
from eren.core.web_files import FileControl
from eren.core.web_guess import Guesser
from eren.core.web_health import Health
from eren.core.web_interrupted import Interrupted
from eren.core.web_keeper import KeeperControl
from eren.core import web_code, web_offers
from eren.core.web_code import CodeControl
from eren.core.web_computer import ComputerControl
from eren.core.web_knowledge import NOT_NOW, NOTHING, KnowledgeControl
from eren.core.web_modes import ModeControl
from eren.core.web_notifications import News, Notifications
from eren.core.web_notes import NoteControl
from eren.core.web_places import PlaceControl
from eren.core.web_plans import Begin, PlanControl
from eren.core.web_power import PowerControl
from eren.core.web_programs import ProgramControl
from eren.core.web_projects import ProjectControl
from eren.core.web_quick import QuickMessages
from eren.core.web_sound import SoundControl
from eren.core.web_steps import StepControl
from eren.core.web_typing import TypingControl
from eren.core.web_windows import WindowControl
from eren.engines.apps import AppsView, SettingsProblem  # noqa: F401 - the page's server needs the second one
from eren.engines.system import SystemValues
from eren.execution.history import HISTORY_LIMIT
from eren.execution.models import MissionsView
from eren.memory.commands import CommandKind, MemoryCommand
from eren.planning.plan import is_mission_request

if TYPE_CHECKING:  # they read the texts of this file, so they are made in the composition
    from eren.voice.alerts import Alerts
    from eren.voice.speaking import Speaking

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
EXPERIENCE_RESULT_KIND = "experience"  # and about what EREN has learned
CARD_RESULT_KIND = "card"  # a card for a similar problem, before the answer itself
NOTES_RESULT_KIND = "notifications"  # and about notifications and Quiet Mode
CODE_RESULT_KIND = "code"  # and about the user's code projects
FLASHCARD_RESULT_KIND = "flashcard"  # and about the user's own flashcards
RECORDING_RESULT_KIND = "recording"  # EREN answers this kind itself, too
COMPUTER_RESULT_KIND = "computer"  # and about storage, startup apps and the network
NOTE_RESULT_KIND = "note"  # and about the user's notes and collections
PROJECT_RESULT_KIND = "project"  # and about the user's projects
PLACE_RESULT_KIND = "place"  # and about where the user is in KYRON
PLAN_RESULT_KIND = "plan"  # and the briefing and the user's plan
CONTROL_RESULT_KIND = "control"  # and about stop, what EREN can do, and what it cannot
STOP_SECONDS = 2.0  # for work that has only just begun and cannot be stopped in its first moment
STOPPED = "I stopped what I was doing."
NOTHING_RUNNING = "Nothing was running."
NO_VOICE = "Voice is not available."
_FIXED_COMMANDS = frozenset(mistakes.commands())
HUSH = "All right. If my voice is on, it stays on for the next answers. Say \"stop speaking to me\" to turn it off."
NOT_BEGUN = "I did not start this, because you said stop."
GAMING_NOW = "Gaming Mode has begun meanwhile, so I did not ask the AI model. Please send this message again if you still want an answer."
_LATER = "later"  # ``ErenResult.kind`` inside this file: the AI model answers later, and nobody gets this result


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
                 modes: ModeControl | None = None, interrupted: Interrupted | None = None,
                 speaking: Speaking | None = None,
                 alerts: Alerts | None = None, health: Health | None = None,
                 knowledge: KnowledgeControl | None = None, keeper: KeeperControl | None = None,
                 experience: ExperienceControl | None = None, code: CodeControl | None = None, quick: QuickMessages | None = None, guesser: Guesser | None = None, programs: ProgramControl | None = None,
                 places: PlaceControl | None = None, plans: PlanControl | None = None, projects: ProjectControl | None = None, own_notes: NoteControl | None = None, computer: ComputerControl | None = None, own_cards: FlashcardControl | None = None, details: DetailControl | None = None, recording: RecordControl | None = None, **parts: Any) -> None:
        """Take the parts of ``ErenFacade``; ``chat`` can be stopped, ``apps`` opens applications, ``windows`` manages
        open windows, ``sound`` changes the system volume, ``workspace_files`` finds and opens files,
        ``typing`` types into Notepad, ``power`` shuts the computer down, ``steps`` does several things
        in one message, ``notifications`` keeps what the user could miss, ``downloads`` sorts downloads,
        ``modes`` holds the present mode and measures how busy the computer is, ``interrupted`` tells what a crash has
        interrupted, ``speaking`` speaks the answers,
        ``alerts`` says important alerts, ``health`` looks at KYRON itself,
        ``knowledge`` shows what lies behind the galaxy, ``keeper`` takes over shared files and keeps EREN's space,
        ``experience`` is what EREN has learned, ``code`` the user's code projects for the page,
        ``quick`` the user's own messages on the buttons, ``guesser`` finds the command that a sentence could mean,
        ``programs`` writes programs, ``places`` knows where the user is in KYRON, ``plans`` gives the briefing and keeps the user's plan,
        ``projects`` keeps the user's projects, ``own_notes`` their notes and collections,
        ``computer`` tells about storage, startup apps and the network, ``own_cards`` keeps the user's flashcards, ``details`` tells what this computer is, ``recording`` records with OBS."""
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
        self._interrupted, self._speaking = interrupted, speaking
        self._alerts, self._health, self._knowledge, self._keeper = alerts, health, knowledge, keeper
        self._experience, self._code, self._quick = experience, code, quick
        self._guesser, self._writer = guesser, programs
        self._places, self._plans, self._greeted = places, plans, False
        self._cards = projects
        self._own_notes, self._last_said = own_notes, ""
        self._computer = computer
        self._own_cards = own_cards
        self._details = details
        self._recording = recording
        self._was_recording = False
        if own_cards is not None:
            own_cards.last_answer = lambda: self._last_said
        if own_notes is not None:
            own_notes.last_answer = lambda: self._last_said
        self._talk_only = False  # the present message is conversation: the user has said no to a guess
        self._note = ""  # of the present message, for the AI model
        if alerts is not None:
            alerts.changed = self._notify_status
        self._was_gaming = False
        self._beside = Answers(self._answer_beside, self._answered_beside) if chat is not None else None
        self._forgotten = 0  # how often the user has made EREN forget something
        self._cancelled: set[int] = set()  # requests that the user has stopped and that have not ended yet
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
            if stop:
                beside, self._stopped_before = self._beside, self._last_id + 1  # first, so that the answer worker sees it or is seen
                now = [one for one in (self._current, beside.current if beside is not None else None) if one is not None]
                self._stops.append((bool(now) or aside, self._pending + (beside.waiting if beside is not None else 0)))
        try:
            number = super().submit(request)
        except Exception:
            if stop:
                self._stops.pop()
            raise
        self._last_id = number
        if self._guesser is not None:
            self._guesser.cancel()  # a new message need not wait for a guess about the one before, which is conversation then
        if self._speaking is not None and not stop:
            self._speaking.prepare()
        for one in now if stop else ():
            if not self.cancel_answer(one):
                threading.Thread(target=self._stop_soon, args=(one,), name="eren-stop", daemon=True).start()
        return number

    def status(self) -> FacadeStatus:
        """Return the present status; also while only the AI model works, EREN is working."""
        status, beside = super().status(), self._beside
        if beside is None or status.state not in (FacadeState.IDLE, FacadeState.PROCESSING):
            return status
        current, waiting = beside.current, beside.waiting
        if current is None and not waiting:
            return status
        return FacadeStatus(FacadeState.PROCESSING, status.pending + waiting, status.current_request if status.current_request is not None else current)

    def _is_done_now(self, request_id: int) -> bool:
        return self._current == request_id or (self._beside is not None and self._beside.current == request_id)

    def _stop_soon(self, request_id: int) -> None:
        """Work that has only just begun may not be ready to be stopped in its first moment."""
        end = time.monotonic() + STOP_SECONDS
        while time.monotonic() < end and self._is_done_now(request_id) and not self.cancel_answer(request_id):
            time.sleep(0.05)

    def notifications(self) -> Notifications | None:
        """Return the notification centre, if there is one."""
        return self._notes

    def news(self) -> News:
        """Return how many notifications are unread, the newest one, and whether Quiet Mode is on."""
        return self._notes.news() if self._notes is not None else News()

    def start_is_complete(self) -> None:
        """KYRON's start is complete, so EREN's voice may be loaded if it is on: the first answer need not wait for it."""
        if self._speaking is not None:
            self._speaking.open()
        if self._health is not None:
            self._health.open()

    def report_recovery(self, lines: tuple[str, ...]) -> None:
        """Keep the recovery report of this start as notifications."""
        if self._notes is not None:
            self._notes.recovered(lines)
        if self._health is not None:
            self._health.recovered(lines)

    def knowledge_counts(self) -> dict[str, int]:
        """Return how many files every star of the galaxy holds. It may take a few seconds."""
        return self._knowledge.counts() if self._knowledge is not None else {}

    def knowledge(self, place: str = "", key: int = 0) -> dict[str, object]:
        """Return what a star, a fixed folder or a folder that was shown holds."""
        return self._knowledge.look(place, key) if self._knowledge is not None else dict(NOTHING)

    def picture(self, key: int) -> bytes:
        """Return a small picture of a file that was shown, or nothing; 0: of what OBS shows now, but not in Gaming Mode."""
        if key == 0:
            return self._recording.picture() if self._recording is not None and self.mode() != "gaming" else b""
        return self._knowledge.picture(key) if self._knowledge is not None else b""

    def open_item(self, key: int, agreed: bool) -> dict[str, object]:
        """Open a file or folder that was shown; ``agreed``: the user has said yes to the program."""
        return self._knowledge.open(key, agreed) if self._knowledge is not None else {"told": NOT_NOW, "ask": ""}

    def describe_item(self, key: int, words: str) -> dict[str, object]:
        """Keep the user's own words about a file that was shown; an empty text removes them."""
        return {"told": self._keeper.describe(key, words) if self._keeper is not None else NOT_NOW, "ask": ""}

    def experience(self) -> dict[str, object]:
        """Return what EREN has learned, as cards for the page."""
        return web_experience.shown(self._experience.experience) if self._experience is not None else {"usable": False, "categories": [], "numbers": {}, "cards": []}

    def experience_news(self) -> int:
        """Return a number that changes with every change of a card."""
        return self._experience.experience.news if self._experience is not None else 0

    def change_experience(self, what: str) -> str:
        """Add, correct, mark or delete a card as the user wants on the page; return what to tell.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        return web_experience.changed_by_page(self._experience.experience, what) if self._experience is not None else web_experience.GONE

    def code(self, what: str) -> dict[str, object]:
        """Do what the user does on the page with a code project. Raises ``ValueError`` if ``what`` is not understood."""
        return self._code.do(what) if self._code is not None else dict(web_code.NOT_NOW)

    def offers(self, message: str) -> tuple[str, ...]:
        """Return the commands that EREN names in an answer, for buttons on the page."""
        return web_offers.offers(message)

    def give_file(self, program: int, name: str, content: bytes) -> dict[str, object]:
        """Copy a file that the user has chosen on the page into a program of EREN."""
        return self._writer.give(program, name, content) if self._writer is not None else dict(web_code.NOT_NOW)

    def quick(self, what: str) -> dict[str, object]:
        """Return the messages on the user's buttons, or change them. Raises ``ValueError`` if ``what`` is not understood."""
        return self._quick.do(what) if self._quick is not None else {"places": {}, "told": NOT_NOW}

    def code_news(self) -> int:
        """Return a number that changes with everything about the code projects that a page should show."""
        return (self._code.news if self._code is not None else 0) + (self._writer.news if self._writer is not None else 0)

    def home(self, what: str) -> dict[str, object]:
        """``hello``: a page is open, so give the briefing, once in every run of KYRON; returns the number of that answer, or 0.
        ``at`` and where the page is now, as JSON. ``projects`` and what the user does there (``ProjectControl.do``),
        ``notes`` the same for the notes (``NoteControl.do``), ``computer`` for storage, startup apps and the network (``ComputerControl.do``),
        ``cards`` for the flashcards (``FlashcardControl.do``), ``details`` for this computer itself (``DetailControl.do``), ``record`` for recording (``RecordControl.do``). Raises ``ValueError`` if ``what`` is nothing of that."""
        if what.startswith("at ") and self._places is not None:
            self._places.told(what[3:])
        elif what.startswith("projects "):
            return self._cards.do(what[9:]) if self._cards is not None else {"projects": [], "present": 0, "chosen": None, "events": [], "month": 0, "told": NOT_NOW}
        elif what.startswith("computer "):
            return self._computer.do(what[9:]) if self._computer is not None else {"drives": [], "places": [], "apps": [], "network": None, "measuring": False, "told": NOT_NOW}
        elif what.startswith("details "):
            return self._details.do(what[8:]) if self._details is not None else {"told": NOT_NOW}
        elif what.startswith("record "):
            return self._recording.do(what[7:]) if self._recording is not None else {"told": NOT_NOW}
        elif what.startswith("cards "):
            return self._own_cards.do(what[6:]) if self._own_cards is not None else {"cards": [], "queue": [], "removed": [], "told": NOT_NOW}
        elif what.startswith("notes "):
            return self._own_notes.do(what[6:]) if self._own_notes is not None else {"notes": [], "collections": [], "removed": [], "told": NOT_NOW}
        elif what != "hello" and not what.startswith("at "):
            raise ValueError("not understood")
        return {"request": self._greet() if what == "hello" else 0}

    def _greet(self) -> int:
        with self._lock:
            if self._plans is None or self._greeted or self._state not in (FacadeState.IDLE, FacadeState.PROCESSING):
                return 0
            self._greeted = True
            number = next(self._ids)
        try:
            answer = self._plans.briefing(briefing_text(local_now(self._clock(), self._local_zone).hour).partition(".")[0], start=True)
        except Exception as error:  # noqa: BLE001 - without a briefing everything else still works
            _LOGGER.error("The briefing failed: %s.", type(error).__name__)
            return 0
        _LOGGER.info("EREN has given the briefing (%s).", answer.reason)
        self._notify_result(ErenResult(request_id=number, status=answer.status, kind=PLAN_RESULT_KIND, message=answer.message, reason=answer.reason))
        return number

    def project_news(self) -> int:
        """Return a number that changes with everything about the user's projects."""
        return self._cards.news if self._cards is not None else 0

    def note_news(self) -> int:
        """Return a number that changes with everything about the user's notes and collections."""
        return self._own_notes.news if self._own_notes is not None else 0

    def recording_news(self) -> int:
        """Return a number that changes with everything about recording that the page should show."""
        return self._recording.news if self._recording is not None else 0

    def computer_news(self) -> int:
        """Return a number that changes with every measured folder and every switched startup app."""
        return (self._computer.news if self._computer is not None else 0) + (self._details.news if self._details is not None else 0)

    def card_news(self) -> int:
        """Return a number that changes with every change of a flashcard."""
        return self._own_cards.news if self._own_cards is not None else 0

    def place_to_go(self) -> tuple[int, str]:
        """Return a number that changes when EREN goes to another workspace, and where."""
        return self._places.wanted if self._places is not None else (0, "")

    def place_to_show(self) -> tuple[int, str]:
        """Return a number that changes when EREN wants to show something in the galaxy, and the place."""
        return self._keeper.shown if self._keeper is not None else (0, "")

    def make_folders(self) -> dict[str, object]:
        """Make the missing folders of the galaxy; the user has said yes."""
        return self._knowledge.make_folders() if self._knowledge is not None else {"told": NOT_NOW, "ask": ""}

    def health(self) -> dict[str, object]:
        """Return the last result of KYRON's look at itself."""
        return self._health.view() if self._health is not None else {"running": False, "at": None, "state": "", "rows": []}

    def check_health(self) -> bool:
        """Begin such a look; return whether one is running now. It changes nothing."""
        return self._health is not None and self._health.check()

    def health_news(self) -> int:
        """Return a number that changes with that result."""
        return self._health.news if self._health is not None else 0

    def mission_list(self) -> dict[str, object]:
        """Return the present mission, what waits and all that is kept of what has ended, as Mission Center may show it."""
        return web_mission_view.shown(self._missions.view(HISTORY_LIMIT) if self._missions is not None else MissionsView())

    def mode(self) -> str:
        """Return the present mode: ``normal``, ``gaming`` or ``creation``."""
        return self._modes.mode if self._modes is not None else "normal"

    def system_values(self) -> SystemValues:
        """Return how busy the computer is now. It may take a few seconds; what cannot be read is ``None``."""
        return self._modes.values() if self._modes is not None else SystemValues()

    def speaks(self) -> bool:
        """Whether EREN speaks its answers."""
        return self._speaking is not None and self._speaking.on

    def speaking_problem(self) -> str:
        """Return why EREN cannot speak, or an empty text."""
        return self._speaking.problem() if self._speaking is not None else NO_VOICE

    def set_speaks(self, on: bool) -> tuple[bool, str]:
        """Turn EREN's voice on or off; return whether that worked, and what to tell the user."""
        return self._speaking.turn(on) if self._speaking is not None else (False, NO_VOICE)

    def speaks_alerts(self) -> bool:
        """Whether EREN says alerts aloud."""
        return self._alerts is not None and self._alerts.on

    def set_alerts(self, on: bool) -> tuple[bool, str]:
        """Turn spoken alerts on or off; return whether that worked, and what to tell the user."""
        return self._alerts.turn(on) if self._alerts is not None else (False, NO_VOICE)

    def alert(self) -> int:
        """Return the number of the newest alert that one page may speak, or 0."""
        return self._alerts.newest if self._alerts is not None else 0

    def alert_sound(self, number: int, piece: int) -> bytes:
        """Return the sound of one sentence of one alert, for the first page that asks, or nothing."""
        return self._alerts.sound(number, piece) if self._alerts is not None else b""

    def sound(self, request: int, piece: int) -> bytes:
        """Return the sound of one sentence of one answer, or nothing. It may take a second."""
        return self._speaking.sound(request, piece) if self._speaking is not None else b""

    def _notify_status(self) -> None:
        gaming = self.mode() == "gaming"
        if gaming and not self._was_gaming and self._speaking is not None:
            self._speaking.rest()  # the memory is for the game
        if gaming and not self._was_gaming and self._answers is not None:
            self._answers.stop_check()  # the video memory is for the game
        recording = self._recording is not None and self._recording.recording
        if recording and not self._was_recording and self._speaking is not None:
            self._speaking.rest()  # not one more word, because it would be in the recording
        over, self._was_gaming = self._was_gaming and not gaming, gaming
        recorded, self._was_recording = self._was_recording and not recording, recording
        super()._notify_status()
        if (over or recorded) and not gaming and not recording and self._alerts is not None:
            self._alerts.game_is_over("game" if over else "recording")

    def progress(self) -> str:
        """Return which of several steps is being done ("Step 2 of 3"), or an empty text."""
        steps = self._steps.progress if self._steps is not None else ""
        return steps or (self._keeper.progress if self._keeper is not None else "") or (self._writer.step if self._writer is not None else "") or (self._plans.step if self._plans is not None else "") or (
            self._own_notes.step if self._own_notes is not None else "") or (self._own_cards.step if self._own_cards is not None else "")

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
        if self._keeper is not None and not self._keeper.begin(self._notify_status) and self._notes is not None:
            self._notes.knowledge_unusable()
        if self._experience is not None and not self._experience.experience.begin(self._notify_status) and self._notes is not None:
            self._notes.experience_unusable()
        if self._code is not None:
            self._code.begin(self._notify_status)
        if self._writer is not None:
            self._writer.changed = self._notify_status
        if self._places is not None:
            self._places.changed = self._notify_status
        if self._cards is not None:
            self._cards.begin(self._notify_status)
        if self._own_notes is not None:
            self._own_notes.begin(self._notify_status)
        if self._own_cards is not None:
            self._own_cards.begin(self._notify_status)
        if self._computer is not None:
            self._computer.begin(self._notify_status)
        if self._details is not None:
            self._details.begin(self._notify_status)
        if self._recording is not None:
            self._recording.begin(self._notify_status)
        if self._downloads is not None:
            self._downloads.begin(self._keeper.notice if self._keeper is not None else lambda: None)
        if self._modes is not None:
            self._modes.begin(self._notify_status)
        if self._health is not None:
            self._health.begin(self._notify_status)
        if self._speaking is not None and not self._speaking.begin() and self._notes is not None:
            self._notes.voice_setting_unusable()
        if self._alerts is not None and not self._alerts.begin() and self._notes is not None:
            self._notes.alert_setting_unusable()
        if self._beside is not None:
            self._beside.start()
        super().start()
        if self._interrupted is not None and self._notes is not None and self._interrupted.found():
            self._notes.interrupted()

    def cancel_answer(self, request_id: int) -> bool:
        """Stop the work on ``request_id`` if it is being done now: a countdown, a search for files, waiting for an
        application, Notepad, a file, a window or the sound, or the model's answer. Never waits. It ends no application.

        The page names its oldest message. If that is one for the AI model, a command that runs beside it is stopped too:
        whoever presses Stop during the countdown to a shutdown means the countdown.
        """
        if self._beside is not None and self._beside.current == request_id and self._answers is not None:
            self._cancelled.add(request_id)
            program = (self._writer is not None and self._writer.cancel()) | (self._plans is not None and self._plans.cancel()) | (
                self._own_notes is not None and self._own_notes.cancel()) | (self._own_cards is not None and self._own_cards.cancel())
            stopped, command = self._answers.cancel() or program, self._current
            if not stopped:
                self._cancelled.discard(request_id)
            return (command is not None and self._cancel_command(command)) or stopped
        return self._cancel_command(request_id)

    def _cancel_command(self, request_id: int) -> bool:
        if self._current != request_id:
            return False
        self._cancelled.add(request_id)
        stopped = self._cancel_work(request_id)
        if not stopped:
            self._cancelled.discard(request_id)
        return stopped

    def _cancel_work(self, request_id: int) -> bool:
        with self._lock:
            now = self._current == request_id
        steps = now and self._steps is not None and self._steps.cancel()  # and the part that does the present step
        if now and any(part is not None and part.cancel() for part in (
                self._apps, self._power, self._modes, self._downloads, self._typing, self._workspace_files, self._sound, self._windows,
                self._health, self._keeper, self._experience, self._code, self._guesser)):
            return True
        return steps

    def stop(self) -> None:
        """Stop a running answer first: nobody will read it, and it must not hold up the stop."""
        if self._health is not None:
            self._health.close()
        if self._knowledge is not None:
            self._knowledge.close()
        if self._keeper is not None:
            self._keeper.close()
        if self._writer is not None:
            self._writer.cancel()
        if self._plans is not None:
            self._plans.cancel()
        if self._own_notes is not None:
            self._own_notes.cancel()
        if self._own_cards is not None:
            self._own_cards.cancel()
        if self._computer is not None:
            self._computer.close()
        if self._details is not None:
            self._details.close()
        if self._recording is not None:
            self._recording.close()
        if self._cards is not None:
            self._cards.close()
        if self._code is not None:
            self._code.close()
        if self._alerts is not None:
            self._alerts.close()
        if self._speaking is not None:
            self._speaking.close()
        if self._steps is not None:
            self._steps.close()
        if self._beside is not None:
            self._beside.close()
        if self._answers is not None:
            self._answers.close()
        if self._beside is not None:
            self._beside.join()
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
        if result.kind != _LATER:
            self._keep_note(request_id, result, began)
        return result

    def _keep_note(self, request_id: int, result: ErenResult, began: float) -> None:
        stopped = request_id in self._cancelled
        self._cancelled.discard(request_id)
        if self._notes is not None and not stopped and self._state is not FacadeState.STOPPED:
            self._notes.finished(result, time.monotonic() - began)

    def _notify_result(self, result: ErenResult) -> None:
        if result.kind != _LATER:
            if result.kind not in (NOTE_RESULT_KIND, CARD_RESULT_KIND, FLASHCARD_RESULT_KIND):  # for "write that down"; only in memory
                self._last_said = result.message
            if self._speaking is not None:
                self._speaking.keep(result)  # first, because a page may ask for it at once
            super()._notify_result(result)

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
            elif (answer := self._about_experience(request.text)) is None:
                if (first := self._about_plans(request.text) or self._about_flashcards(request.text) or self._about_notes(request.text) or self._about_projects(request.text) or self._about_programs(request.text)) is not None:
                    if not isinstance(first, AppAnswer):
                        return self._beside_the_rest(request_id, request.text, first)
                    answer = first
                else:
                    answer = self._command(request.text)
                meant = self._steps.settled() if self._steps is not None else None
                if meant is not None and self._experience is not None and (meant.guessed or meant.command in _FIXED_COMMANDS):
                    self._experience.meant(meant.said, meant.command, meant.yes)
                if meant is not None and meant.guessed and not meant.yes:
                    return self._as_talk(request_id, meant.said)
                if answer is None or answer.reason == "a step":  # then nothing was started
                    answer = self._learned(request.text) or answer
                if answer is None and self._steps is not None:
                    self._kind, self._name = CONTROL_RESULT_KIND, "control"
                    answer = self._steps.last(request.text, suggest=self._experience is None or not self._experience.declined(request.text))
                if answer is None:
                    answer = self._about_the_voice(request.text)
                if answer is None and self._interrupted is not None:
                    answer = self._interrupted.answer(request.text)
                if self._experience is not None:
                    answer = self._experience.after(request.text, answer)
        except Exception as error:  # noqa: BLE001 - every failure becomes an error result
            _LOGGER.error("EREN request %d %s failed: %s.", request_id, self._name, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=self._kind,
                              message=ERROR_MESSAGE, reason=type(error).__name__, error=type(error).__name__)
        if answer is None:
            if self._steps is not None:
                self._steps.talked()
            self._recall(request_id, request.text)
            return super()._answer(request_id, request)
        with self._lock:
            self._briefed = False  # this was the first message after a briefing
        _LOGGER.info("EREN request %d %s (%s: %s).", request_id, answer.status.value, self._name, answer.reason)
        return ErenResult(request_id=request_id, status=answer.status, kind=self._kind, message=answer.message,
                          reason=answer.reason)

    def _as_talk(self, request_id: int, text: str) -> ErenResult:
        """Answer ``text`` as conversation, without looking for a command in it again."""
        self._talk_only = True
        try:
            return super()._answer(request_id, ErenRequest(text))
        finally:
            self._talk_only = False

    def _guess(self, request_id: int, text: str) -> ErenResult | None:
        """Ask "Did you mean ...?" if ``text``, which nobody understood, could be a command in the user's own words."""
        if self._guesser is None or self._steps is None or self._talk_only or self._note or (
                self._experience is not None and self._experience.declined(text)):
            return None
        command = self._guesser.command_for(text)
        if not command or request_id < self._stopped_before:
            return None
        if self._experience is not None:
            self._experience.drop()  # only one question waits
        answer = self._steps.guess(text, command)
        _LOGGER.info("EREN request %d %s (control: question: guess).", request_id, answer.status.value)
        return ErenResult(request_id=request_id, status=answer.status, kind=CONTROL_RESULT_KIND, message=answer.message, reason="question: guess")

    def _recall(self, request_id: int, text: str) -> None:
        """Show what EREN has learned about such a problem at once; the usual answer follows."""
        self._note = ""
        known = self._experience.recall(text) if self._experience is not None else None
        if known is None:
            return
        line, self._note = known
        _LOGGER.info("EREN request %d: a card fits (experience).", request_id)
        card = ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=CARD_RESULT_KIND, message=line, reason="experience: card")
        if self._speaking is not None:
            self._speaking.keep_before(card)
        super()._notify_result(card)

    def _command(self, text: str) -> AppAnswer | None:
        """Do ``text`` if it is one or several of EREN's commands, or answers a question."""
        answer = self._steps.answer(text, self._by_parts, self._notify_status) if self._steps else None
        if answer is not None and self._steps is not None and self._steps.had_several:
            self._kind, self._name = STEPS_RESULT_KIND, "steps"
        if answer is not None:
            return answer
        answer = self._by_parts(text)
        if answer is not None and self._steps is not None:
            self._steps.failed(text, answer)
        return answer

    def _about_experience(self, text: str) -> AppAnswer | None:
        """Answer what is about EREN's experience; every question of another part is then over."""
        answer = self._experience.answer(text) if self._experience is not None else None
        if answer is not None:
            self._kind, self._name = EXPERIENCE_RESULT_KIND, "experience"
            if self._steps is not None:
                self._steps.drop()
            for part in (self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows, self._code, self._places, self._plans, self._cards, self._own_notes, self._computer, self._own_cards, self._details, self._recording):
                if part is not None and not (part is self._apps and answer.reason == "question: enable"):  # that one was asked just now
                    part.drop_question()
        return answer

    def _learned(self, text: str) -> AppAnswer | None:
        """Do what the user has taught EREN to do for ``text``, as if they had written the commands."""
        card = self._experience.meaning(text) if self._experience is not None else None
        if card is None or self._experience is None:
            return None
        answer = self._experience.use(card, self._command)
        if answer.reason == "not possible any more":
            self._kind, self._name = EXPERIENCE_RESULT_KIND, "experience"
        return answer

    def _about_programs(self, text: str) -> AppAnswer | Callable[[], AppAnswer] | None:
        """Answer what is about programs that EREN writes, or return what has to be done for it; every question of another part is then over."""
        answer = self._writer.answer(text) if self._writer is not None else None
        if answer is not None:
            self._only_programs()
        return answer

    def _about_plans(self, text: str) -> AppAnswer | Callable[[], AppAnswer] | None:
        """Answer what is about the briefing or the user's plan, or return what has to be done for it."""
        answer = self._plans.answer(text) if self._plans is not None else None
        if answer is None:
            return None
        if self._writer is not None:
            self._writer.drop_question()
        if isinstance(answer, Begin):  # a program that is a step of the plan: from here on as if the user had asked for it
            return self._about_programs(answer.wish) or AppAnswer(ResultStatus.UNSUPPORTED, ERROR_MESSAGE, "no program")
        self._only(PLAN_RESULT_KIND, "plan")
        return answer

    def _about_flashcards(self, text: str) -> AppAnswer | Callable[[], AppAnswer] | None:
        """Answer what is about the user's flashcards, also a reply in a quiz, or return what has to be done for it."""
        answer = self._own_cards.answer(text) if self._own_cards is not None else None
        if answer is not None:
            if self._writer is not None:
                self._writer.drop_question()
            self._only(FLASHCARD_RESULT_KIND, "flashcard")
        return answer

    def _about_notes(self, text: str) -> AppAnswer | Callable[[], AppAnswer] | None:
        """Answer what is about the user's notes and collections, or return what has to be done for it."""
        answer = self._own_notes.answer(text) if self._own_notes is not None else None
        if answer is not None:
            if self._writer is not None:
                self._writer.drop_question()
            self._only(NOTE_RESULT_KIND, "note")
        return answer

    def _about_projects(self, text: str) -> AppAnswer | None:
        """Answer what is about the user's projects."""
        answer = self._cards.answer(text) if self._cards is not None else None
        if answer is not None:
            if self._writer is not None:
                self._writer.drop_question()
            self._only(PROJECT_RESULT_KIND, "project")
        return answer

    def _only_programs(self) -> None:
        self._only(CODE_RESULT_KIND, "program")

    def _only(self, kind: str, name: str) -> None:
        """This part has taken the message, so the question of every other one is over."""
        self._kind, self._name = kind, name
        if self._steps is not None:
            self._steps.drop()
        if self._experience is not None:
            self._experience.drop()
        for part in (self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows, self._code, self._places, self._cards if name != "project" else None, self._own_notes if name != "note" else None, self._computer, self._details, self._recording, self._own_cards if name != "flashcard" else None):
            if part is not None:
                part.drop_question()

    def _beside_the_rest(self, request_id: int, text: str, job: Callable[[], AppAnswer]) -> ErenResult:
        """Let the thread of the AI's answers do ``job``, so that commands go on meanwhile."""
        assert self._beside is not None
        self._beside.add(request_id, text, None, agreed=False, forgotten=self._forgotten, job=job, part=self._name)
        return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=_LATER, message="", reason=_LATER)

    def _about_the_voice(self, text: str) -> AppAnswer | None:
        wish = voice_wish(text) if self._speaking is not None else None
        if wish is None:
            return None
        if wish == "hush":  # the page is silent since this message was sent
            return AppAnswer(ResultStatus.COMPLETED, HUSH, "hush")
        worked, told = self.set_alerts(wish == "alerts on") if wish.startswith("alerts") else self.set_speaks(wish == "on")
        return AppAnswer(ResultStatus.COMPLETED if worked else ResultStatus.UNSUPPORTED, told, f"voice {wish}")

    def _after_stop(self, text: str) -> AppAnswer:
        """Say what "stop" has done; it was done when the message came. It is also a no to every question."""
        running, waiting = self._stops.popleft() if self._stops else (False, 0)
        if self._steps is not None:
            self._steps.drop()
        if self._experience is not None:
            self._experience.drop()
        if self._plans is not None:
            self._plans.drop_question()
        if self._cards is not None:
            self._cards.drop_question()
        if self._own_notes is not None:
            self._own_notes.drop_question()
        if self._own_cards is not None:
            self._own_cards.drop_question()
            self._own_cards.end_quiz()
        answer = self._by_parts(text)
        self._kind, self._name = CONTROL_RESULT_KIND, "control"
        if not running and not waiting:
            return answer or AppAnswer(ResultStatus.COMPLETED, NOTHING_RUNNING, "nothing to stop")
        rest = f" {waiting} waiting message{'s were' if waiting > 1 else ' was'} not started." if waiting else ""
        return AppAnswer(ResultStatus.COMPLETED, STOPPED + rest, "stop")

    def _by_parts(self, text: str) -> AppAnswer | None:
        """Give ``text`` to the part that understands it: places, code, applications, power, notifications, modes, downloads,
        typing, files, sound, windows."""
        if self._recording is not None and (told := self._recording.answer(text)) is not None:
            self._kind, self._name = RECORDING_RESULT_KIND, "recording"
            for part in (self._places, self._computer, self._details, self._code, self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows):
                if part is not None:
                    part.drop_question()
            return told
        if self._places is not None and (at := self._places.answer(text)) is not None:
            self._kind, self._name = PLACE_RESULT_KIND, "place"
            for part in (self._recording, self._computer, self._details, self._code, self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows):
                if part is not None:
                    part.drop_question()
            return at
        if self._computer is not None and (told := self._computer.answer(text)) is not None:
            self._kind, self._name = COMPUTER_RESULT_KIND, "computer"
            for part in (self._details, self._code, self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows):
                if part is not None:
                    part.drop_question()
            return told
        if self._details is not None and (told := self._details.answer(text)) is not None:
            self._kind, self._name = COMPUTER_RESULT_KIND, "computer"
            for part in (self._code, self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows):
                if part is not None:
                    part.drop_question()
            return told
        self._kind, self._name = CODE_RESULT_KIND, "code"
        answer: AppAnswer | None = self._code.answer(text) if self._code is not None else None
        if answer is not None:
            for part in (self._apps, self._power, self._modes, self._keeper, self._downloads, self._workspace_files, self._windows):
                if part is not None:
                    part.drop_question()
            return answer
        self._kind, self._name = APP_RESULT_KIND, "application"
        answer = self._apps.answer(text) if self._apps is not None else None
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
        if self._keeper is not None:
            if answer is not None:
                self._keeper.drop_question()
            else:
                self._kind, self._name = FILE_RESULT_KIND, "own space"
                answer = self._keeper.answer(text)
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
        if answer is None and self._health is not None:
            self._kind, self._name = CONTROL_RESULT_KIND, "health"
            answer = self._health.answer(text)
        return answer

    def _answer_chat(self, request_id: int, text: str, outcome: Outcome) -> ErenResult:
        if self._writer is not None and not self._talk_only and (about := self._writer.perhaps(text)) is not None:
            self._only_programs()
            _LOGGER.info("EREN request %d completed (program: %s).", request_id, about.reason)
            return ErenResult(request_id=request_id, status=about.status, kind=CODE_RESULT_KIND, message=about.message, reason=about.reason)
        if (guessed := self._guess(request_id, text)) is not None:
            return guessed
        if self._guesser is not None:
            self._guesser.talked()
        gaming = self.mode() == "gaming"  # and no question then means that the user has said yes
        question = self._modes.ask_before_ai(text) if self._modes is not None else None
        if question is None and self._beside is not None:
            note, self._note = self._note, ""
            self._beside.add(request_id, text, outcome, agreed=gaming, forgotten=self._forgotten, note=note)
            return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=_LATER, message="", reason=_LATER)
        if question is None:
            return super()._answer_chat(request_id, text, outcome)
        _LOGGER.info("EREN request %d completed (mode: question before the AI model).", request_id)
        return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=MODE_RESULT_KIND, message=question,
                          reason="question: ai")

    def _answer_memory(self, request_id: int, command: MemoryCommand, outcome: Outcome) -> ErenResult:
        result = super()._answer_memory(request_id, command, outcome)
        if command.kind is CommandKind.FORGET and self._session is not None:
            self._forgotten += 1  # before the conversation is cleared, so that an answer that ends now is noticed
            self._session.clear()
        return result

    # -- on the thread of the AI model's answers ----------------------------------------------------------------------

    def _answer_beside(self, question: Question) -> ErenResult:
        """Let the AI model answer, unless the user has said stop or Gaming Mode has begun meanwhile."""
        try:
            self._notify_status()
            return self._answer_question(question)
        except Exception as error:  # noqa: BLE001 - the next message must still get an answer
            _LOGGER.error("EREN request %d chat failed: %s.", question.request, type(error).__name__)
            return ErenResult(request_id=question.request, status=ResultStatus.ERROR, kind="chat", message=ERROR_MESSAGE,
                              reason=type(error).__name__, error=type(error).__name__)

    def _answer_question(self, question: Question) -> ErenResult:
        if question.request < self._stopped_before:
            jobs = {"program": self._writer, "plan": self._plans, "note": self._own_notes, "flashcard": self._own_cards}.get(question.part) if question.job is not None else None
            if jobs is not None:
                jobs.forget_job()
            return ErenResult(request_id=question.request, status=ResultStatus.UNSUPPORTED, kind=CONTROL_RESULT_KIND, message=NOT_BEGUN,
                              reason="not begun")
        if question.job is not None:
            answer = question.job()
            if question.part == "program" and self._plans is not None:
                answer = self._plans.after(answer)
            _LOGGER.info("EREN request %d %s (%s: %s).", question.request, answer.status.value, question.part, answer.reason)
            return ErenResult(request_id=question.request, status=answer.status, kind={"plan": PLAN_RESULT_KIND, "note": NOTE_RESULT_KIND, "flashcard": FLASHCARD_RESULT_KIND}.get(question.part, CODE_RESULT_KIND), message=answer.message, reason=answer.reason)
        if self._modes is not None and not self._modes.may_answer(question.agreed):
            return ErenResult(request_id=question.request, status=ResultStatus.UNSUPPORTED, kind=MODE_RESULT_KIND, message=GAMING_NOW,
                              reason="gaming mode")
        if self._answers is not None:
            self._answers.note_for_next(question.note)
        result = super()._answer_chat(question.request, question.text, question.outcome)
        if self._answers is not None and self._answers.was_cut_off and result.status is ResultStatus.COMPLETED:
            result = replace(result, message=f"{result.message}\n\n{CUT_OFF}")  # not kept in the conversation with the model
        if question.forgotten != self._forgotten and self._session is not None:
            self._session.clear()  # what the user wanted to be forgotten may be in this message or answer
        if self._modes is not None and not question.agreed:
            self._modes.ai_ended()
        return result

    def _answered_beside(self, question: Question, result: ErenResult) -> None:
        self._keep_note(question.request, result, question.began)
        self._notify_result(result)
        self._notify_status()
