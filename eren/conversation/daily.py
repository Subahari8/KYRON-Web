"""Fixed texts and phrases of the daily workflow (M14 / SY-003 FR-ST-14 to FR-ST-17).

Three small, pure pieces: the start-up briefing text, the check whether a
message states plans, and the rest phrases. These are fixed interaction
behaviours, not a planning feature (specification §1.1): nothing here
interprets, stores or starts anything.

``is_plan_statement`` is used by the facade **after the Brain**, for the first
message after a briefing only, and can only lead to withholding an action
(Architecture Authority AA-T7; AA-2, AA-M1 and AA-W1 stay in force).
"""

from __future__ import annotations

import re

BRIEFING = "{greeting}. KYRON is ready. What are your plans for today?"
BRIEFING_WITH_SUMMARY = "{greeting}. KYRON is ready. {sentence} What are your plans for today?"  # SY-004 DS-4
PLAN_ANSWER = "Understood. I'll be ready when you need me. Nothing was started."
REST_ANSWER = "Resting. Click the KYRON icon when you need me."

_NAME = r"(?:eren,? )?"
_REST = re.compile(
    rf"{_NAME}(?:please )?(?:you can (?:take a )?rest|take a rest|rest now)(?: now| for now)?(?:,? eren)?", re.IGNORECASE)
_QUESTION = re.compile(
    rf"{_NAME}(?:what|why|how|when|where|who|which|can|could|do|does|did|is|are|am|will|would|should|shall|may)\b", re.IGNORECASE)
_WANTS_AN_ANSWER = re.compile(
    rf"{_NAME}i(?:'d| would)? (?:want|like|need|wanted)(?: you)? to (?:know|ask|tell|explain)\b|{_NAME}i(?:'m| am)? wonder", re.IGNORECASE)
_LEAD_IN = r"(?:(?:well|okay|ok|so|today|first|maybe|mostly|probably),? )*"
_PLAN = re.compile(
    rf"{_NAME}{_LEAD_IN}(?:"
    r"(?:i|we)(?:'m|'re|'ll|'d|'ve)?\b.*"  # first person: "I need to ...", "I'll ...", "we will ..."
    r"|my plans?\b.*"
    r"|(?:just |only )?(?:play|watch|brows|gam|work|edit|relax|study|cod|develop|chill)\w*\b.*"  # an everyday activity
    r"|(?:nothing|no plans?|not much|not sure)\b.*)",
    re.IGNORECASE,
)


def briefing_text(hour: int, sentence: str | None = None) -> str:
    """Return the start-up briefing for ``hour`` (0 to 23) of the PC's clock, with an optional summary ``sentence``."""
    if 5 <= hour < 12:
        greeting = "Good morning"
    elif 12 <= hour < 18:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"
    if sentence is None:
        return BRIEFING.format(greeting=greeting)
    return BRIEFING_WITH_SUMMARY.format(greeting=greeting, sentence=sentence)


def is_plan_statement(text: str) -> bool:
    """Return whether the whole ``text`` clearly states plans (FR-ST-15b); questions and commands do not."""
    request = _normalize(text)
    if "?" in text or _QUESTION.match(request) or _WANTS_AN_ANSWER.match(request):
        return False
    return _PLAN.fullmatch(request) is not None


def is_rest_request(text: str) -> bool:
    """Return whether the whole ``text`` asks EREN to rest (FR-ST-17)."""
    return "?" not in text and _REST.fullmatch(_normalize(text)) is not None


def _normalize(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").split()).rstrip(".! ")
