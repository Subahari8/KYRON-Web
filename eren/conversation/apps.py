"""Understand a request to open an application (Web M5-A): fixed rules, no model.

The **whole** sentence must be such a request, so "how do I open a door" stays conversation. A name leads to an
identifier of the list of approved applications or to nothing; no text of the user is ever passed on.

What is not clearly about a program stays conversation: "run my python program", "open source software". A sentence
that may mean a recording, but does not say so, leads to a question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from eren.brain.phrases import match_phrase
from eren.conversation.coding import is_coding_request

_NAMES: dict[str, tuple[str, ...]] = {  # what the user may say, and which applications are meant
    **dict.fromkeys(("openshot", "open shot", "openshot video editor", "openshot editor", "video editor",
                     "video editing"), ("openshot",)),
    **dict.fromkeys(("blender", "3d editor", "3d modeler"), ("blender",)),
    **dict.fromkeys(("brave", "brave browser", "browser", "web browser", "internet browser"), ("brave",)),
    **dict.fromkeys(("obs", "obs studio"), ("obs",)),
    **dict.fromkeys(("visual studio code", "vs code", "vscode", "code editor"), ("vscode",)),
    **dict.fromkeys(("file explorer", "windows file explorer", "windows explorer", "explorer", "file manager"),
                    ("explorer",)),
    **dict.fromkeys(("notepad", "windows notepad"), ("notepad",)),
    **dict.fromkeys(("calculator", "windows calculator", "calc"), ("calculator",)),
    **dict.fromkeys(("camera", "windows camera", "webcam"), ("camera",)),
    **dict.fromkeys(("epic games launcher", "epic games", "epic launcher", "epic"), ("epic",)),
    "steam": ("steam",),
    **dict.fromkeys(("vlc", "vlc media player", "vlc player", "media player", "video player", "music player"), ("vlc",)),
    **dict.fromkeys(("windows settings", "settings", "pc settings", "computer settings", "system settings"),
                    ("settings",)),
    **dict.fromkeys(("task manager", "windows task manager", "taskmanager"), ("taskmanager",)),
    **dict.fromkeys(("neat download manager", "ndm", "download manager"), ("ndm",)),
    "editor": ("notepad", "vscode", "openshot"),
    "text editor": ("notepad", "vscode"),
    **dict.fromkeys(("recorder", "screen recorder", "recording software", "video recorder"), ("openshot", "obs")),
    **dict.fromkeys(("game launcher", "games launcher", "launcher"), ("steam", "epic")),
}

_BEFORE = (r"(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:eren[ ,:]+)?(?:(?:please|now)[ ,]+)?"
           r"(?:(?:can|could|will|would) you |i (?:want|need) (?:you )?to |i(?:'d| would) like (?:you )?to |let'?s )?"
           r"(?:please )?(?:quickly )?")
_AFTER = r"(?:[ ,]+(?:please|now|for me|again|eren|sir))*"
_OPEN = re.compile(rf"{_BEFORE}(?P<verb>open|launch|start|run|bring|fire)(?: up)? (?P<name>.+?){_AFTER}", re.IGNORECASE)
_ARTICLE = re.compile(r"^(?:the|my|a|an|our)\s+", re.IGNORECASE)
_KIND = re.compile(r"\s+(?:app|application|program|software)", re.IGNORECASE)
_JOINED = re.compile(r"\s*(?:,|\band\b|\bthen\b)\s*", re.IGNORECASE)
_RECORD = re.compile(rf"{_BEFORE}(?:prepare (?:a |the |my |for )?recording|record (?:my |the )?(?:screen|game|gameplay)|"
                     rf"start (?:a |the |my )?(?:screen )?recording){_AFTER}", re.IGNORECASE)
_ALSO_A_WORD = frozenset({"epic", "launcher"})  # "run epic" can be anything; "open epic" is the application
_OTHERS = frozenset((  # well-known programs that are not in the list: here EREN says so itself, without the model
    "photoshop|adobe photoshop|premiere|premiere pro|adobe premiere|after effects|davinci resolve|gimp|audacity|paint|"
    "godot|unity|unreal|unreal engine|chrome|google chrome|edge|microsoft edge|firefox|opera|word|excel|powerpoint|"
    "outlook|teams|onenote|microsoft word|microsoft excel|discord|telegram|whatsapp|slack|zoom|skype|spotify|itunes|"
    "cmd|command prompt|powershell|windows powershell|terminal|windows terminal|registry editor|regedit|"
    "control panel|device manager|snipping tool|visual studio|pycharm|android studio|notepad++|winrar|7-zip").split("|"))
_FILE = re.compile(r"[a-z]:[\\/].*|\S+\.(?:exe|bat|cmd|com|ps1|msi|lnk|vbs|scr)(?:\s[^&|]*)?", re.IGNORECASE)
_CALLED_SO = re.compile(  # "the banking app"
    r"(?:the |my )?(?!(?:the|my|a|an|our|your|this|that) )\S+(?: \S+)? (?:app|application|program)", re.IGNORECASE)
_RECORDED = re.compile(  # what a video or sound recording is made of
    r"\b(?:video|audio|sound|voice|screen|desktop|webcam|camera|game ?play|game|tutorial|podcast|clip|movie|stream|"
    r"openshot)\b", re.IGNORECASE)


class WishKind(Enum):
    """What the user wants."""

    OPEN = "open"  # one of ``apps``; more than one: ask
    RECORD = "record"  # prepare a recording
    PERHAPS_RECORD = "perhaps record"  # it may mean one: ask
    SEVERAL = "several"  # an application and something else in one sentence
    UNKNOWN = "unknown"  # an application that is not in the list


@dataclass(frozen=True)
class Wish:
    """An understood request."""

    kind: WishKind
    apps: tuple[str, ...] = ()


def named(text: str) -> tuple[str, ...]:
    """Return the applications that ``text`` names, and nothing else; empty if it is no name."""
    words = _ARTICLE.sub("", " ".join(text.lower().split()).strip(" .!?\"'"), count=1)
    return _NAMES.get(words) or _NAMES.get(_KIND.sub("", words)) or ()


def understand(text: str) -> Wish | None:
    """Return the request to open an application or to prepare a recording that ``text`` is, or ``None``."""
    sentence = " ".join(text.split()).strip(" .!?")
    if (recording := _recording(sentence)) is not None:
        return Wish(recording, ("openshot",))
    match = _OPEN.fullmatch(sentence)
    if match is None:
        return None
    name = match["name"]
    carefully = match["verb"].lower() not in ("open", "launch")
    if apps := named(name):
        return None if carefully and _plain(name) in _ALSO_A_WORD else Wish(WishKind.OPEN, apps)
    first, *rest = _JOINED.split(name, maxsplit=1)
    if rest and (apps := named(first)):
        return Wish(WishKind.SEVERAL, apps)
    return Wish(WishKind.UNKNOWN) if _is_another_program(name, carefully, text) else None


def _recording(sentence: str) -> WishKind | None:
    """Whether ``sentence`` asks for a video or sound recording: clearly, perhaps or not at all.

    The phrases are those that OBS already has. A sentence that names OBS is left to it.
    """
    if _RECORD.fullmatch(sentence):
        return WishKind.RECORD
    if re.search(r"\bobs\b|\b(?:don'?t|not|never)\b", sentence, re.IGNORECASE) or is_coding_request(sentence):
        return None
    phrase = match_phrase(re.sub(r"^(?:hey )?eren[ ,:]+", "", sentence, flags=re.IGNORECASE))
    if phrase is None or phrase.action != "RECORD_START":
        return None
    return WishKind.RECORD if phrase.name is None or _RECORDED.search(phrase.name) else WishKind.PERHAPS_RECORD


def _plain(name: str) -> str:
    return _KIND.sub("", _ARTICLE.sub("", " ".join(name.lower().split()), count=1))


def _is_another_program(name: str, carefully: bool, text: str) -> bool:
    """Whether ``name`` is surely a program that is not in the list. Everything else is conversation."""
    if _plain(name) in _OTHERS or _FILE.fullmatch(name):
        return True
    return _CALLED_SO.fullmatch(name) is not None and not carefully and not is_coding_request(text)
