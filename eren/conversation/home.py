"""Understand wishes about KYRON as EREN's home (Web EH-1, EH-2): where we are, where to go, and the user's plan. Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN
from eren.conversation.daily import is_plan_statement

PLACES = {"home": "Home", "create": "Create", "develop": "Develop", "record": "Record", "learn": "Learn", "projects": "Projects", "system": "System"}
TABS = {"galaxy": "Knowledge Galaxy", "notes": "Notes", "cards": "Flashcards", "flashcards": "EREN's experience"}  # in Learn; the last one has its name from before the user's own cards (Web FC-1)
MISSIONS = "missions"  # Mission Center stands beside every workspace
STARS = ("References", "Videos", "Images", "Resources", "Folders", "Notes", "Learning cards", "EREN experience", "Projects", "Flashcards", "Gameplay", "Self content")  # as on the page

_ALSO = {"development": "develop", "creation": "create", "recording": "record", "learning": "learn", "project": "projects", "home dashboard": "home", "dashboard": "home",
         "note": "notes", "cards": "cards", "flash cards": "cards", "flashcards": "cards", "learning cards": "cards", "eren's experience": "flashcards", "experience": "flashcards", "mission centre": MISSIONS, "mission center": MISSIONS}
_NAMES = "|".join(sorted((re.escape(name) for name in (*PLACES, "notes", "flashcards", *_ALSO)), key=len, reverse=True))
_POLITE = r"(?:(?:please|now|ok|okay|and|then)[ ,]+)*(?:(?:can|could|will|would) (?:you|we) |let'?s |let us |i (?:want|would like|'d like) to )?(?:please )?"
_END = r"(?: (?:now|please|again|for me))*[ .!?]*"
_WORD = r"(?: (?:workspace|work space|page|tab|panel|view|area|screen))?"
_GO = re.compile(rf"{_POLITE}(?:(?:go|switch|change|move|jump|come|return)(?: back| over)? (?:in)?to|(?:take|bring|lead) (?:me|us)(?: back)? to|open|show(?: me)?)(?: up)? "
                 rf"(?:the |my |your )?(?P<name>{_NAMES}){_WORD}{_END}", re.IGNORECASE)
_HOME = re.compile(rf"{_POLITE}(?:(?:go|come|take me|take us|bring me)(?: back)?|back) home{_END}", re.IGNORECASE)
_STAR = re.compile(rf"{_POLITE}(?:open|show(?: me)?|go to|look into|take me to) (?:the |my )?(?P<name>{'|'.join(re.escape(one) for one in STARS)})(?: (?:folder|star|collection))?"
                   rf"(?P<there> in (?:the |my )?(?:knowledge )?galaxy)?{_END}", re.IGNORECASE)
_WHERE = re.compile(r"(?:where (?:am i|are we)|(?:which|what) (?:workspace|page|place|tab) (?:is (?:this|open)|am i (?:in|on)|are we (?:in|on)))(?: now| right now)?[ ?.!]*", re.IGNORECASE)
_THIS = r"(?:this|it|that)(?: (?:file|folder|picture|image|photo|video|document|one|item))?"
_OPEN = re.compile(rf"{_POLITE}open {_THIS}{_END}", re.IGNORECASE)
_ABOUT = re.compile(rf"(?:what(?:'s| is) (?:{_THIS}|here)|what am i looking at|what do (?:i|you) see(?: here)?|tell me (?:more )?about {_THIS}|"
                    r"(?:describe|explain) this (?:file|folder|picture|image|photo|video)|what can (?:i|you|we) do here|what is this (?:workspace|page|tab|panel) for)[ ?.!]*", re.IGNORECASE)

_PLAN = r"(?:(?:my|the|our|this|your) )?(?:(?:present|current|whole) )?plan"
_SHOW_PLAN = re.compile(rf"{_POLITE}(?:(?:show|tell|read|see)(?: me)? {_PLAN}|what(?:'s| is) {_PLAN}|(?:what|which) steps are (?:left|open)(?: in {_PLAN})?|how far are we(?: with {_PLAN})?|{_PLAN}){_END}", re.IGNORECASE)
_BRIEF = re.compile(rf"{_POLITE}(?:what (?:is|was|did i leave|have i left|do i have) (?:still )?unfinished|what(?:'s| is) (?:still )?(?:left|open) to do|(?:show|tell)(?: me)? (?:my |the )?unfinished work|"
                    rf"(?:give me |tell me |show me )?(?:my |the |a |your )?briefing|brief me|where (?:were|did) we (?:stop|leave off|stopped)?){_END}", re.IGNORECASE)
_GO_ON = re.compile(rf"{_POLITE}(?:go on|continue|carry on|proceed|start|begin|resume) (?:with )?{_PLAN}{_END}", re.IGNORECASE)
_NEXT = re.compile(rf"{_POLITE}(?:(?:go to |start |begin |do )?(?:the )?next step|what(?:'s| is) (?:the )?next(?: step)?|what (?:should|do|can) (?:i|we) do next){_END}", re.IGNORECASE)
_NUMBER = r"(?:(?:the |this |that )?step(?: number)?(?: (?P<n>\d{1,2}))?)"
_DONE = re.compile(rf"{_POLITE}(?:{_NUMBER} (?:is |was |are )?(?:done|finished|ready|complete[d]?)|(?:i(?:'ve| have| am|'m)? )?(?:done|finished|completed?)(?: with)? {_NUMBER.replace('?P<n>', '?P<m>')}|"
                   rf"(?:mark|tick)(?: off)? {_NUMBER.replace('?P<n>', '?P<o>')}(?: (?:off|as done|done))?){_END}", re.IGNORECASE)
_ONLY_DONE = re.compile(r"(?:(?:i am|i'm|it is|it's|that is|that's|this is|all) )?(?:done|finished)(?: with (?:it|that|this))?[ .!]*", re.IGNORECASE)
_NOT_DONE = re.compile(rf"{_POLITE}(?:{_NUMBER} (?:is |was )?not (?:done|finished|ready)(?: yet)?|(?:reopen|open) {_NUMBER.replace('?P<n>', '?P<m>')}(?: again)?){_END}", re.IGNORECASE)
_SKIP = re.compile(rf"{_POLITE}(?:skip|leave out|forget) {_NUMBER}{_END}", re.IGNORECASE)
_DELETE = re.compile(rf"{_POLITE}(?:delete|forget|cancel|remove|drop|throw away|end) {_PLAN}{_END}", re.IGNORECASE)
_CHANGE = re.compile(rf"{_POLITE}(?:change|adjust|update) {_PLAN}(?:[ ,:;-]+(?:so that |to |and )?(?P<more>\S.{{2,}}))?", re.IGNORECASE | re.DOTALL)
_NEW = re.compile(rf"{_POLITE}(?:(?:make|create|write|start|begin)(?: me| us)? (?:a |an |another |the )?(?:new )?plan|(?:a )?new plan|help me (?:to )?plan|plan(?: with me)?|(?:my|our) (?:new )?(?:plan|goal)(?: for today)?(?: is|:)|"
                  r"i have a (?:new )?(?:plan|goal))\b(?P<goal>.*)", re.IGNORECASE | re.DOTALL)
_JOIN = re.compile(r"^[ ,:;.!-]*(?:(?:for|to|how to|that|of|where|is|about)\b[ :]*)?", re.IGNORECASE)
_NO_GOAL = re.compile(r"(?:today|tomorrow|now|please|me|us|it|this|[ .!?])*", re.IGNORECASE)
_WANTS = re.compile(r"(?:(?:well|okay|ok|so|today|first|maybe|then)[ ,]+)*(?:(?:i|we)(?: would|'d)? (?:want|like|plan|need|have|intend|hope|wish)(?: to|:)|(?:i|we)(?:'ll| will| am going to|'m going to|'re going to| are going to| gonna|'m gonna)|"
                    r"(?:let's|let us)|(?:make|create|record|edit|build|write|finish|learn|sort|organi[sz]e|prepare|practi[sc]e|study|work on|develop|design|upload|publish|clean up|tidy)) \S+.*", re.IGNORECASE | re.DOTALL)
_KNOW = re.compile(r"(?:i|we)(?: would|'d)? (?:want|like|need) (?:you )?to (?:know|ask|tell|explain|hear|see|show|open|play|sleep|rest|go|thank)\b", re.IGNORECASE)
_NOTHING = re.compile(r"(?:(?:i have |there (?:is|are) )?(?:nothing|no plans?|not much|not sure|i do(?: not|n't) know|none)(?: yet| today| for today| now| special| planned)*|just (?:relax|chill)\w*(?: today)?)[ .!]*", re.IGNORECASE)
_AGAIN = re.compile(rf"{_POLITE}(?:try|write|make|build)(?: (?:the program|to write))? (?P<name>[^?!\"\n]{{1,60}}?) (?:once )?(?:again|once more){_END}", re.IGNORECASE)
MOST_GOAL = 1500


@dataclass(frozen=True)
class PlaceWish:
    """``where`` are we, ``go`` to a workspace, a tab in Learn or Mission Center (``to``), show a ``star`` of the galaxy (``to``; ``named``: the user has said "in the galaxy"),
    ``open`` or tell ``about`` what is chosen."""

    what: str
    to: str = ""
    named: bool = False


@dataclass(frozen=True)
class PlanWish:
    """``show``, ``brief``, ``go on``, ``next``, ``done``, ``perhaps done``, ``not done``, ``skip`` (``number``: 0 is the present step), ``delete``, ``change`` (``text``),
    ``new`` (``text`` is the goal, or empty), ``again`` (``text`` is the name of a program)."""

    what: str
    number: int = 0
    text: str = ""


def place_wish(text: str) -> PlaceWish | None:
    """Return the wish about a place that ``text`` is, or ``None``."""
    sentence = _plain(text)
    if _WHERE.fullmatch(sentence):
        return PlaceWish("where")
    if _HOME.fullmatch(sentence):
        return PlaceWish("go", "home")
    if match := _GO.fullmatch(sentence):
        name = match["name"].casefold()
        name = _ALSO.get(name, name)
        return PlaceWish("go", f"learn/{name}" if name in TABS else name)
    if match := _STAR.fullmatch(sentence):
        return PlaceWish("star", next(one for one in STARS if one.casefold() == match["name"].casefold()), match["there"] is not None)
    if _OPEN.fullmatch(sentence):
        return PlaceWish("open", named=re.search(r"\bopen it\b", sentence, re.IGNORECASE) is None)
    if _ABOUT.fullmatch(sentence):
        return PlaceWish("about")
    return None


def goes(text: str) -> bool:
    """Whether ``text`` alone takes the user to another place; this can also be one of several steps."""
    wish = place_wish(text)
    return wish is not None and (wish.what in ("where", "go") or wish.what == "star" and wish.named)


def plan_wish(text: str) -> PlanWish | None:
    """Return the wish about the user's plan that ``text`` is, or ``None``."""
    sentence = _plain(text)
    if not sentence or len(sentence) > MOST_GOAL or "```" in sentence:
        return None
    for pattern, what in ((_SHOW_PLAN, "show"), (_BRIEF, "brief"), (_GO_ON, "go on"), (_NEXT, "next"), (_ONLY_DONE, "perhaps done"), (_DELETE, "delete")):
        if pattern.fullmatch(sentence):
            return PlanWish(what)
    for pattern, what in ((_NOT_DONE, "not done"), (_DONE, "done"), (_SKIP, "skip")):
        if match := pattern.fullmatch(sentence):
            return PlanWish(what, int(next((one for one in match.groups() if one), "0")))
    if match := _CHANGE.fullmatch(sentence):
        return PlanWish("change", text=(match["more"] or "").strip())
    if match := _NEW.fullmatch(sentence):
        goal = _JOIN.sub("", match["goal"], count=1).strip()
        if sentence.casefold().startswith("plan") and not re.match(r"plan(?: with me)?\s*[:,]", sentence, re.IGNORECASE):
            return None  # "plan b was better" is no wish
        return PlanWish("new", text="" if _NO_GOAL.fullmatch(goal) else goal)
    if match := _AGAIN.fullmatch(sentence):
        return PlanWish("again", text=match["name"].strip(" '"))
    return None


def goal_in(text: str) -> str:
    """Return what the user wants to do, as an answer to "What are your plans?", or an empty text."""
    sentence = _plain(text)
    if "?" in sentence or len(sentence) > MOST_GOAL or "```" in sentence or _KNOW.match(sentence) or not _WANTS.fullmatch(sentence):
        return ""
    return sentence if is_plan_statement(sentence) or len(sentence.split()) > 2 else ""


def no_plans(text: str) -> bool:
    """Whether ``text`` says that there are none."""
    return _NOTHING.fullmatch(_plain(text)) is not None


def _plain(text: str) -> str:
    return " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
