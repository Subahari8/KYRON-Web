"""Several steps in one message, hints, and what EREN can do (Web M5-C).

Every step is a request of its own: it goes the same way as if the user had written it alone, with all its checks and
questions. Nothing is started unless every step is understood. The first step that does not succeed ends the rest.

Steps that are left after one that failed are kept for a while: "go on" begins again with the one that failed, "skip it" with the next
one. A step that was done is never done again (Web L2).

If a step asks something, the remaining steps wait for the answer to exactly this question. Any other message drops them.
The steps are kept in memory only; nothing here logs a text.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from eren.conversation import apps, code, computer, details, downloads, files, knowledge, mistakes, modes, notifications, power, recording, sound, typing, windows
from eren.conversation.home import goes
from eren.conversation.control import HELP, corrected, divide, health_wanted, help_wanted, hint, impossible, opens, resume_wish
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.engines.web import DEFAULT_SITES, WebAction, parse

MOST_STEPS = 5
Do = Callable[[str], AppAnswer | None]  # hands one request to the part that understands it

NOTHING = "Nothing was started."
TOO_MANY = f"I can do at most {MOST_STEPS} steps at once. {NOTHING}"
NOT_LAST = f"Shutdown and sleep can only be the last step. {NOTHING}"
NOT_UNDERSTOOD = "I do not understand this step: \"{step}\". " + NOTHING
NOT_POSSIBLE = "This step is not possible: \"{step}\". {why} " + NOTHING
MEANT = "Did you mean: {command}? Please answer yes or no."
DECLINED = "All right, nothing was done."
KEPT_SECONDS = 1800.0
HOW_TO_GO_ON = "Say \"go on\" to try again from step {number}, or \"skip it\" to go on without it."
NOTHING_LEFT = "There is no step after that one."
_NO_RESULT = "I found nothing for this step."
_VERB = re.compile(r"(?:open|close|start|launch|type|write|enter|put|find|search|show|list|delete|remove|rename|copy|move|save|"
                   r"send|remind|take|play|mute|unmute|set|turn|increase|decrease|shut|restart|sleep|minimi[sz]e|maximi[sz]e|"
                   r"restore|switch|scroll|click|press|download|install|run|create|make|record)\b", re.IGNORECASE)

_NEXT = re.compile(rf"(?:[,;]|\b(?:and|then)\b)\s+(?:and |then )*{_VERB.pattern}", re.IGNORECASE)


@dataclass(frozen=True)
class _Rest:
    """The steps that wait for an answer: ``steps[at]`` has asked."""

    steps: tuple[str, ...]
    at: int
    report: tuple[str, ...]


def judge(text: str) -> str:
    """Return how ``text`` alone is understood: ``yes``, ``last`` (only as the last step), ``no`` (understood, but not
    possible), ``several`` or an empty text.
    """
    if goes(text) or recording.understand(text) is not None or computer.understand(text) is not None or (asked := details.understand(text)) is not None and asked.sure or code.understand(text) is not None or health_wanted(text) or knowledge.understand(text) is not None:
        return "yes"
    if (app := apps.understand(text)) is not None:
        return {apps.WishKind.SEVERAL: "several", apps.WishKind.UNKNOWN: "no"}.get(app.kind, "yes")
    if (what := power.understand(text)) is not None:
        return "last" if what in ("shut down", "sleep") else "no"
    if notifications.understand(text) is not None:
        return "yes"
    if modes.understand(text) is not None:
        return "yes"
    if (download := downloads.understand(text)) is not None:
        return "no" if download == "start" else "yes"
    web = parse(text)
    if web is not None and (web.action is WebAction.SEARCH or (
            web.action is WebAction.OPEN and web.text.strip(" .!?").casefold() in {site.casefold() for site in DEFAULT_SITES})):
        return "yes"
    if (typed := typing.understand(text)) is not None:
        return "yes" if typed.what in ("type", "scroll") else "no"
    if files.understand(text) is not None:
        return "yes"
    if (heard := sound.understand(text)) is not None:
        return "yes" if heard.what in ("read", "set", "change", "mute", "unmute") else "no"
    if (window := windows.understand(text)) is not None:
        if window.target is windows.Target.SEVERAL:
            return "several"
        return "no" if window.target is windows.Target.ALL else "yes"
    return ""


def is_step(text: str) -> bool:
    """Whether ``text`` alone is a command that EREN has."""
    return judge(text) in ("yes", "last")


def swallows(text: str) -> bool:
    """Whether the rule for files has taken another command as part of a name: "find budget, open 1"."""
    cut = _NEXT.search(text)
    if cut is not None and goes(text[:cut.start()]):  # "go to learn and show my windows" names no window
        return True
    wish = files.understand(text) if judge(text) == "yes" else None
    return wish is not None and _NEXT.search(wish.name) is not None


@dataclass(frozen=True)
class Meant:
    """"Did you mean ``command``?", for what the user ``said``. ``guessed``: by the AI, so that a no makes it conversation."""

    said: str
    command: str
    guessed: bool = False
    yes: bool = False


@dataclass(frozen=True)
class _Kept:
    """What was left when a step failed: ``steps[at]`` did not succeed."""

    steps: tuple[str, ...]
    at: int
    since: float


class StepControl:
    """Runs several steps. ``answer`` is called on EREN's request worker only."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        """Nothing is planned yet."""
        self._clock = clock
        self._kept: _Kept | None = None
        self._talked = False  # with the AI model since then, so that a plain "go on" means that conversation
        self._rest: _Rest | None = None
        self._hint: Meant | None = None
        self._settled: Meant | None = None
        self._guard = threading.Lock()
        self._running = False
        self._stopped = threading.Event()
        self._closed = False
        self.had_several = False  # whether the last answer is the report about several steps
        self.progress = ""  # for the page: "Step 2 of 3", without what the step is

    def cancel(self) -> bool:
        """Start no further step, from any thread; return whether steps were running."""
        with self._guard:
            if self._running:
                self._stopped.set()
            return self._running

    def close(self) -> None:
        """KYRON stops: start nothing any more."""
        self._closed = True
        self._stopped.set()

    def answer(self, text: str, do: Do, changed: Callable[[], None]) -> AppAnswer | None:
        """Answer ``text`` if it has several steps, or answers a question that was asked here; otherwise ``None``.

        ``do`` hands one request to the other parts. ``changed`` is called when ``progress`` has changed.
        """
        self.had_several = False
        rest, self._rest = self._rest, None
        hint, self._hint, self._settled = self._hint, None, None
        plain = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
        if hint is not None and NO.fullmatch(plain):
            self._settled = hint
            return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        if hint is not None and YES.fullmatch(plain):
            answer = self._several(hint.command, do, changed) or do(hint.command)
            self._settled = replace(hint, yes=True)
            return answer
        if rest is None and (kept := self._to_resume(plain)) is not None:
            if not kept.steps:
                return AppAnswer(ResultStatus.COMPLETED, NOTHING_LEFT, "nothing left")
            self.had_several = True
            return self._go_on(kept.steps, kept.at, (), do, changed, None)
        if rest is not None and not judge(text):
            reply = do(text)
            if reply is None:
                return None  # no answer to the question: conversation
            self.had_several = True
            return self._go_on(rest.steps, rest.at, rest.report, do, changed, reply)
        return self._several(text, do, changed)

    def drop(self) -> None:
        """The user has said stop: no step waits for an answer any more."""
        self._rest, self._hint, self._kept = None, None, None

    def talked(self) -> None:
        """The user has written something for the AI model."""
        self._talked = True

    def failed(self, text: str, answer: AppAnswer) -> None:
        """``text`` was one command alone, and this came of it: "try again" means it."""
        if answer.status is ResultStatus.ERROR and judge(text) == "yes":
            self._keep((text,), 0)

    def settled(self) -> Meant | None:
        """Return the "Did you mean ...?" that the last message has answered, once."""
        settled, self._settled = self._settled, None
        return settled

    def guess(self, said: str, command: str) -> AppAnswer:
        """Ask whether ``said`` means ``command``, which the AI has chosen."""
        return self._ask(said, command, guessed=True)

    def last(self, text: str, *, suggest: bool = True) -> AppAnswer | None:
        """Answer what no part understands but the AI model would answer wrongly, or return ``None``. ``suggest``: ask "Did you mean ...?"."""
        if help_wanted(text):
            return AppAnswer(ResultStatus.COMPLETED, HELP, "help")
        if (why := impossible(text)) is not None:
            return AppAnswer(ResultStatus.UNSUPPORTED, why, "not possible")
        command = (mistakes.meant(text, is_step) or hint(text)) if suggest else None
        if command is None or not judge(command):
            return None
        return self._ask(text, command)

    def _ask(self, said: str, command: str, *, guessed: bool = False) -> AppAnswer:
        self._hint = Meant(said, command, guessed)
        return AppAnswer(ResultStatus.COMPLETED, MEANT.format(command=command), "question: hint")

    # -- the parts ---------------------------------------------------------------------------------------------

    def _keep(self, steps: tuple[str, ...], at: int) -> None:
        self._kept, self._talked = _Kept(steps, at, self._clock()), False

    def _to_resume(self, text: str) -> _Kept | None:
        """Return the steps that ``text`` wants to be done now, without any if it was the last one that is skipped."""
        wish, kept = resume_wish(text), self._kept
        if not wish or kept is None or self._clock() - kept.since >= KEPT_SECONDS or (wish == "perhaps" and self._talked):
            return None
        self._kept = None
        if wish == "skip":
            return _Kept(kept.steps if kept.at + 1 < len(kept.steps) else (), kept.at + 1, kept.since)
        return kept

    def _several(self, text: str, do: Do, changed: Callable[[], None]) -> AppAnswer | None:
        whole = judge(text)
        swallowed = swallows(text)
        if whole in ("yes", "last", "no") and not swallowed and not self._perhaps_a_window(text):
            return None
        self.had_several = True
        steps, unknown = divide(text, lambda step: is_step(step) and not swallows(step))
        if not swallowed and (better := corrected(text, is_step, lambda step: mistakes.meant(step, is_step))) is not None:
            self.had_several = False
            return self._ask(text, better)
        if unknown:
            if swallowed or not steps or not (apps.understand(text) or _VERB.match(unknown)):
                self.had_several = False
                return None
            return _no("a step", self._why_not(unknown, do))
        if len(steps) < 2:
            self.had_several = False
            return None
        if len(steps) > MOST_STEPS:
            return _no("too many", TOO_MANY)
        if any(judge(step) == "last" for step in steps[:-1]):
            return _no("not last", NOT_LAST)
        return self._go_on(steps, 0, (), do, changed, None)

    @staticmethod
    def _perhaps_a_window(text: str) -> bool:
        """"Close the letter and mute" names no window, although the rule for windows takes any words."""
        if apps.understand(text) or power.understand(text) or typing.understand(text) or files.understand(text) or (
                sound.understand(text) or parse(text)):
            return False
        wish = windows.understand(text)
        return wish is not None and wish.target is windows.Target.NAMED and not wish.says_window and not apps.named(wish.text)

    @staticmethod
    def _why_not(step: str, do: Do) -> str:
        why = impossible(step)
        if why is None and judge(step) == "no":  # what is understood as not possible does nothing
            refusal = do(step)
            why = refusal.message if refusal is not None else None
        return NOT_POSSIBLE.format(step=step, why=why) if why else NOT_UNDERSTOOD.format(step=step)

    def _go_on(self, steps: tuple[str, ...], at: int, report: tuple[str, ...], do: Do, changed: Callable[[], None],
               reply: AppAnswer | None) -> AppAnswer:
        """Do ``steps`` from number ``at`` on; ``reply``: what followed from the user's answer to that one."""
        with self._guard:
            self._running = True
            if not self._closed:
                self._stopped.clear()
        try:
            while True:
                if reply is None:
                    self.progress = f"Step {at + 1} of {len(steps)}"
                    changed()
                    reply = do(steps[at]) or AppAnswer(ResultStatus.UNSUPPORTED, _NO_RESULT, "no result")
                asks = reply.reason.startswith("question")
                if asks and self._is_needless(steps, at, reply):
                    reply, asks = AppAnswer(ResultStatus.COMPLETED, "Notepad is open already.", "open already"), False
                report = (*report, f"Step {at + 1}: {reply.message}") if not asks else report
                left = len(steps) - at - 1
                if asks:
                    self._rest = _Rest(steps, at, report)
                    then = f"\n(After that: {left} more step{'s' if left > 1 else ''}.)" if left else ""
                    return AppAnswer(reply.status, "\n".join((*report, f"Step {at + 1}: {reply.message}")) + then, reply.reason)
                if reply.status is not ResultStatus.COMPLETED or reply.reason in ("declined", "stopped") or (
                        self._stopped.is_set()):
                    end = f"{left} later step{'s were' if left > 1 else ' was'} not started." if left else ""
                    if left and not self._stopped.is_set() and reply.reason != "stopped":
                        self._keep(steps, at)
                        end += " " + HOW_TO_GO_ON.format(number=at + 1)
                    status = reply.status if reply.status is not ResultStatus.COMPLETED or not left else (
                        ResultStatus.UNSUPPORTED)
                    return AppAnswer(status, "\n".join(filter(None, (*report, end))), "ended early" if left else reply.reason)
                if not left:
                    return AppAnswer(ResultStatus.COMPLETED, "\n".join(report), "all steps")
                at, reply = at + 1, None
        finally:
            with self._guard:
                self._running = False
            if self.progress:
                self.progress = ""
                changed()

    @staticmethod
    def _is_needless(steps: tuple[str, ...], at: int, reply: AppAnswer) -> bool:
        """Notepad is open already, and the next step uses it: whether to switch or to open another one does not matter."""
        if reply.reason != "question: running" or opens(steps[at]) != ("notepad",) or at + 1 >= len(steps):
            return False
        following = typing.understand(steps[at + 1])
        return following is not None and following.what in ("type", "scroll")


def _no(reason: str, message: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
