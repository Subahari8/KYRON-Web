"""Look further when nothing has helped (Web L2; Owner decisions EX-13 to EX-17): one source after the other, never in circles.

1. Ideas of the local AI model. They are marked as not proven, kept with the card, and never carried out.
2. The official help page of the program, opened in Brave after a yes.
3. A web search in Brave, after a yes to the exact words. What is private is taken out before (``eren.learning.clean``).
4. An honest end: what is known and what is not.

KYRON itself reads nothing on the internet: Brave opens the page, and the user reads it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from eren.ai.web import Asked
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.engines.web import HELP_PAGES, search_address
from eren.learning import ideas
from eren.learning.clean import search_words
from eren.learning.memory import Memory
from shared.storage.experience import IDEA, Card

IDEAS = "Ideas of the local AI for \"{problem}\". They are not proven:\n{ideas}\nIf one helps, tell me for example: idea 1 worked."
NO_IDEAS = {Asked.BUSY: "The AI model is answering something else now. Please ask me again afterwards.", Asked.STOPPED: "I stopped.",
            Asked.NOT_ASKED: "The local AI is not available now, or Gaming Mode is on.", Asked.LATE: "The local AI needed too long.",
            Asked.NO_ANSWER: "The local AI has no usable idea."}
NEXT = {"page": "Say \"look further\" again for the official help page of {name}.", "search": "Say \"look further\" again for a web search.",
        "end": "I have no other source after this."}
ASK_PAGE = "Shall I open the official help page of {name} in Brave? Please answer yes or no."
ASK_SEARCH = "Shall I search Google in Brave for these words: \"{words}\"? They leave this computer. Please answer yes or no."
PAGE_OPENED = "Brave has the official help page of {name}. If you find the solution, tell me: I solved it by ..."
SEARCH_OPENED = "Brave has the search. If you find the solution, tell me: I solved it by ..."
END = ("I have looked everywhere I can for \"{problem}\".\nWhat I know: {cause}.\nWhat did not help: {tried}.\nThe card stays unresolved. If you find the solution, tell me: "
       "I solved it by ...")


class Thinks(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool]) -> tuple[Asked, str]: ...

    def stop_check(self) -> None: ...


class Research:
    """Knows for every card how far EREN has looked in this run."""

    def __init__(self, memory: Memory, ai: Thinks | None, gaming: Callable[[], bool]) -> None:
        """``ai``: the local AI service, if there is one."""
        self._memory, self._ai, self._gaming = memory, ai, gaming
        self._done: dict[int, set[str]] = {}
        self._thinking = False

    def cancel(self) -> bool:
        """The user has said stop, from any thread."""
        thinking = self._thinking
        if thinking and self._ai is not None:
            self._ai.stop_check()
        return thinking

    def further(self, card: Card) -> tuple[AppAnswer, tuple[str, str] | None]:
        """Go to the next source for ``card``. Returns the answer, and what a yes to it opens: the address and what to say then."""
        done = self._done.setdefault(card.number, set())
        page = card.about if card.about in HELP_PAGES else "Windows" if card.category in ("Windows", "Files", "Sound") else ""
        words = search_words(card.said, card.about)
        left = [one for one, there in (("ideas", self._ai is not None), ("page", page), ("search", words)) if there and one not in done]
        if not left:
            done.clear()  # the next time it begins again, for example with new failed attempts
            return AppAnswer(ResultStatus.COMPLETED, END.format(problem=card.said, cause=card.cause or "the cause is not proven", tried="; ".join(one.rstrip(".") for one in self._memory.attempts(card)) or "nothing was tried"), "further: end"), None
        source, following = left[0], left[1] if len(left) > 1 else "end"
        hint = NEXT[following].format(name=page)
        if source == "ideas":
            asked, found = self._ideas(card)
            if asked in (Asked.BUSY, Asked.STOPPED):
                return AppAnswer(ResultStatus.COMPLETED, NO_IDEAS[asked], "stopped" if asked is Asked.STOPPED else "further: busy"), None
            done.add(source)
            if not found:
                return AppAnswer(ResultStatus.COMPLETED, f"{NO_IDEAS.get(asked, NO_IDEAS[Asked.NO_ANSWER])} {hint}", "further: no ideas"), None
            listed = "\n".join(f"{number}. {one}" for number, one in enumerate(found, 1))
            return AppAnswer(ResultStatus.COMPLETED, f"{IDEAS.format(problem=card.said, ideas=listed)} {hint}", "further: ideas"), None
        done.add(source)
        if source == "page":
            return AppAnswer(ResultStatus.COMPLETED, ASK_PAGE.format(name=page), "question: page"), (HELP_PAGES[page], PAGE_OPENED.format(name=page))
        return AppAnswer(ResultStatus.COMPLETED, ASK_SEARCH.format(words=words), "question: search"), (search_address(words), SEARCH_OPENED)

    def _ideas(self, card: Card) -> tuple[Asked, tuple[str, ...]]:
        tried = (*self._memory.attempts(card), *self._memory.ideas(card))
        assert self._ai is not None
        self._thinking = True
        try:
            asked, said = self._ai.think(ideas.question(card.said, card.about, card.cause, tried), ideas.FORM, card.category == "Development", lambda: not self._gaming())
        finally:
            self._thinking = False
        found = ideas.ideas_in(said, tried)
        if found:
            self._memory.put(card, *((IDEA, one) for one in found))
        return asked, found
