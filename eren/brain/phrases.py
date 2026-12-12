"""Recording and scene phrases for OBS (M8; Owner decision M8-D4; OBS-001 FR-OBS-01).

The Brain matches single words only, so "start recording" (start = OPEN) and
free-text names (a series or a scene) cannot be expressed by its word tables.
This matcher runs **before** the word matching and recognizes only these
anchored, case-insensitive patterns (an optional "please", "in obs" or a
negation prefix is allowed; a negated request is still answered by the
conversation handler's negation guard):

* "start recording" or "begin recording" [<series>] [in obs], or just "record"
  [in obs] → ``RECORD_START`` (with ``name`` = series, if given; a bare
  "record" takes no name, so sentences such as "record a clip with the camera"
  keep their source meaning);
* "stop recording", "end recording", "finish recording", "stop (the) obs
  recording" [in obs] → ``RECORD_STOP``;
* "switch to <name> scene", "switch obs scene to <name>", "change scene to
  <name>" [in obs] → ``SCENE`` (with ``name``); the sentence must say "scene"
  or "obs".

* "mark this", "mark it", "mark this clip/moment", "mark (the) clip", "add (a)
  marker", "marker" [as|for <note>] [in obs] → ``MARK`` (with ``name`` = the
  optional note; Owner decisions M8-D17, M8-D18).

A trailing "now" or "please" is allowed on every phrase (F-3), and a leading
article ("a", "an", "the") is removed from a name (F-4). Everything else
returns ``None`` and is handled by the word tables unchanged.
The name keeps the user's spelling (the OBS executor matches scenes ignoring
case and sanitizes series names).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PREFIX = r"(?:(?:please\s+)?(?:don'?t|do\s+not|never|not)\s+)?(?:please\s+)?"
_OBS = r"(?:\s+(?:in|on|with|using)\s+(?:the\s+)?obs(?:\s+studio)?)?(?:\s+(?:now|please))*"
_START = re.compile(rf"^{_PREFIX}(?:start\s+recording|start\s+record|begin\s+recording)"
                    rf"(?:\s+(?P<name>.+?))??{_OBS}$", re.IGNORECASE)
_RECORD = re.compile(rf"^{_PREFIX}record{_OBS}$", re.IGNORECASE)
_STOP = re.compile(rf"^{_PREFIX}(?:stop|end|finish)\s+(?:the\s+)?(?:obs\s+)?record(?:ing)?{_OBS}$", re.IGNORECASE)
_SCENE = re.compile(rf"^{_PREFIX}(?:switch|change|go)\s+(?:(?:the\s+)?obs\s+)?(?:(?:the\s+)?scene\s+)?to\s+"
                    rf"(?:the\s+)?(?P<name>.+?)(?:\s+scene)?{_OBS}$", re.IGNORECASE)
_MARK = re.compile(rf"^{_PREFIX}(?:mark\s+(?:this|it)(?:\s+(?:clip|moment))?|mark\s+(?:the\s+)?clip|"
                   rf"add\s+(?:a\s+)?marker|marker)(?:\s+(?:(?:as|for)\s+)?(?P<name>.+?))??{_OBS}$", re.IGNORECASE)
_MENTIONS_SCENE_OR_OBS = re.compile(r"\b(?:scene|obs)\b", re.IGNORECASE)
_NOT_A_NAME = {"obs", "obs studio", "in obs", "the obs"}


@dataclass(frozen=True)
class PhraseMatch:
    """A recognized OBS phrase."""

    action: str
    name: str | None = None


def _clean(sentence: str) -> str:
    return " ".join(sentence.split()).strip(" .!?")


def _name(value: str | None) -> str | None:
    if value is None:
        return None
    value = re.sub(r"^(?:a|an|the)\s+", "", value.strip(" \"'"), flags=re.IGNORECASE)
    return None if not value or value.lower() in _NOT_A_NAME else value


def match_phrase(sentence: str) -> PhraseMatch | None:
    """Return the OBS phrase in ``sentence``, or ``None``."""
    text = _clean(sentence)
    if match := _STOP.match(text):
        return PhraseMatch("RECORD_STOP")
    if match := _START.match(text):
        return PhraseMatch("RECORD_START", _name(match.group("name")))
    if _RECORD.match(text):
        return PhraseMatch("RECORD_START")
    if match := _MARK.match(text):
        return PhraseMatch("MARK", _name(match.group("name")))
    if _MENTIONS_SCENE_OR_OBS.search(text) and (match := _SCENE.match(text)):
        name = _name(match.group("name"))
        return PhraseMatch("SCENE", name) if name else None
    return None
