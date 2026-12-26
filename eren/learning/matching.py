"""Find out whether two texts describe the same problem (Web L1): fixed rules, no model, always the same result.

Only important words count. The names of errors, and codes such as ``0x80070005``, count most. A text must sound like a problem, or
have nearly all important words, and if both texts name programs, one of them must be the same.
"""

from __future__ import annotations

import re

from eren.conversation.apps import _NAMES as _APPS
from eren.conversation.coding import is_coding_request
from eren.engines.apps import APPS

_TOKEN = re.compile(r"[A-Za-z0-9\u00c0-\u024f\u0b80-\u0bff_#+][A-Za-z0-9\u00c0-\u024f\u0b80-\u0bff_#+.\-]*")
_CAMEL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")
_CODE = re.compile(r"0x[0-9a-f]{3,}|(?=[a-z_\-]*\d)(?=[\d_\-]*[a-z])[a-z0-9_\-]{4,}", re.IGNORECASE)
_ERROR_NAME = re.compile(r"(?:[A-Z][a-z]+){2,}|[A-Za-z]+(?:Error|Exception|Warning)|[a-z]+(?:_[a-z]+)+")
_NO_WEIGHT = frozenset("""
a an and are as at be been but by can cannot can't could did didn't do does doesn't don't for from get gets getting got had has have he her
his how i i'm if in is isn't it it's its just me my no not of on or our out please say says said she should so some something than that the
their them then there these they this those to too up us was we were what when where which while who why will with won't would you your
again always anymore any now still today when while after before every time eren kyron hey hi help fix solve solved error errors problem
problems issue issues bug bugs fail fails failed failing wrong work works working worked happen happens happened try tried trying make makes
making use using used want need never only also very really about into over thing things because
""".split())
_SIGNS = re.compile(r"\b(?:not|cannot|can'?t|won'?t|don'?t|doesn'?t|didn'?t|isn'?t|never|no longer|error\w*|exception|fail\w*|crash\w*|problems?|issues?|bugs?|wrong|"
                    r"missing|broken|broke|frozen|freez\w+|stuck|hang\w*|stops?|stopped|slow|laggy|lags?|black|blank|empty|lost|denied|refused|rejected|invalid|corrupt\w*|"
                    r"unable|out of sync|too (?:loud|quiet|big|small|slow|long)|no (?!thanks|thank|problem|idea|one|matter|way|doubt|need|longer|more|worries|and|but|i|it|that|this|not)[a-z]{3,})\b", re.IGNORECASE)
_SAME = {"found": "find", "ran": "run", "froze": "freeze", "frozen": "freeze", "broken": "break", "broke": "break", "lost": "lose", "subtitle": "caption", "subtitles": "caption",
         "audio": "sound", "picture": "image", "folder": "directory", "laggy": "lag", "began": "begin", "written": "write", "wrote": "write", "gone": "missing", "disappeared": "missing",
         "movie": "video", "clip": "video", "clips": "video", "reel": "video", "short": "video", "shorts": "video", "freez": "freeze", "missed": "missing", "denied": "deny"}
_OTHERS = ("lumen", "premiere", "davinci", "capcut", "photoshop", "after effects", "python", "javascript", "typescript", "node", "npm", "git", "github", "java", "rust", "docker",
           "ollama", "chrome", "firefox", "edge", "word", "excel", "discord", "unity", "unreal", "godot", "gta", "roblox", "minecraft", "whatsapp", "pytest", "flask", "django")
_GENERAL = frozenset(("browser", "web browser", "editor", "text editor", "code editor", "video editor", "video editing", "music player", "media player", "video player", "camera", "webcam",
                      "settings", "launcher", "recorder", "explorer", "epic", "steam launcher", "screen recorder", "video recorder"))
_PROGRAMS = {**{name: name for name in _OTHERS}, **{name: apps[0] for name, apps in _APPS.items() if len(apps) == 1 and name not in _GENERAL}}
_PROGRAM = re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, _PROGRAMS), key=len, reverse=True)) + r")\b", re.IGNORECASE)
STRONG = 3.0
ENOUGH = 2.0
SHARE = 0.5
NEARLY_ALL = 0.8
SHORT = 3  # important words

_CATEGORY = (("Blender", re.compile(r"\bblender\b", re.IGNORECASE)),
             ("Video editing", re.compile(r"\b(?:lumen|openshot|premiere|davinci|capcut|after effects|captions?|subtitles?|timeline|transcri\w+|render\w*|video|clips?|reels?|shorts|footage)\b", re.IGNORECASE)),
             ("Development", re.compile(r"\b(?:python|node|npm|git|github|docker|pytest|module|import|compile\w*|terminal|venv|server|localhost|api)\b", re.IGNORECASE)),
             ("Sound", re.compile(r"\b(?:sound|audio|volume|mute\w*|microphone|mic|speakers?|headphones?|headset)\b", re.IGNORECASE)),
             ("Files", re.compile(r"\b(?:files?|folders?|director(?:y|ies)|downloads?|disk|drive|copy|copied|rename\w*)\b", re.IGNORECASE)),
             ("Windows", re.compile(r"\b(?:windows?|program|app|application|driver|updat\w+|taskbar|desktop|screen|monitor|start(?:s|ing)?|open(?:s|ing)?|pc|computer)\b", re.IGNORECASE)))


def programs_in(text: str) -> tuple[str, ...]:
    """Return the programs that ``text`` names, by a fixed name for each."""
    return tuple(dict.fromkeys(_PROGRAMS[" ".join(found.lower().split())] for found in _PROGRAM.findall(text)))


def about(text: str) -> str:
    """Return the first program that ``text`` names as it is shown, or an empty text."""
    found = programs_in(text)
    return (APPS.get(found[0]) or (found[0].upper() if found[0] in ("gta", "npm") else found[0].title())) if found else ""


def category_of(text: str) -> str:
    """Return the category that fits ``text``."""
    if is_coding_request(text) and not re.search(r"\bblender\b", text, re.IGNORECASE):
        return "Development"
    return next((name for name, pattern in _CATEGORY if pattern.search(text)), "Other")


def _stem(word: str) -> str:
    word = _SAME.get(word, word)
    for end in ("ies", "ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 3 and not word.endswith("ss"):
            word = word[:-len(end)] + ("y" if end == "ies" else "")
            break
    word = word[:-1] if len(word) > 4 and word[-1] == word[-2] and word[-1] not in "ls" else word  # "stopp"
    word = word[:-1] if len(word) > 4 and word.endswith("e") else word
    return _SAME.get(word, word)


def important(text: str) -> dict[str, float]:
    """Return the important words of ``text`` in a common form, with their weight."""
    words: dict[str, float] = {}
    for token in _TOKEN.findall(text.replace("\u2019", "'")):
        token = token.strip(".-")
        if _CODE.fullmatch(token):
            words[token.casefold()] = STRONG
            continue
        if _ERROR_NAME.fullmatch(token) and len(token) >= 8:
            words[token.casefold()] = STRONG
            parts = [part for piece in token.split("_") for part in _CAMEL.findall(piece)]
        else:
            parts = re.split(r"[.\-]", token)
        for part in parts:
            part = part.casefold()
            if len(part) > 1 and part not in _NO_WEIGHT:
                words.setdefault(_stem(part), 1.0)
    return words


def sounds_like_a_problem(text: str) -> bool:
    """Whether ``text`` says that something does not work."""
    return _SIGNS.search(text.replace("\u2019", "'")) is not None or any(weight == STRONG for weight in important(text).values())


def fit(problem: str, text: str) -> float:
    """Return how well ``text`` describes ``problem``: 0 if not clearly the same one, otherwise more than 0."""
    known, new = important(problem), important(text)
    here, there = programs_in(problem), programs_in(text)
    if here and there and not set(here) & set(there):
        return 0.0
    shared = sum(weight for word, weight in known.items() if word in new)
    names = {_stem(part) for name in (*here, *there) for part in name.split()}
    beside = sum(1 for word in known if word in new and word not in names)  # the name of the program alone is not enough
    whole = sum(known.values())
    if shared < min(ENOUGH, whole) or not beside or (whole < ENOUGH and len(new) > SHORT):  # "no sound": then the message must be as short
        return 0.0
    share = shared / whole
    if not sounds_like_a_problem(text) and (share < NEARLY_ALL or shared <= ENOUGH):  # nearly the same words need no other sign
        return 0.0
    return shared + share if share >= SHARE else 0.0


_SECRET = re.compile(r"\b(?:pass ?words?|passwort|passcode|passphrase|pin(?: code)?|secret|token|api[ _-]?key|access[ _-]?key|private key|recovery key)\b\s*(?:is|was|=|:)\s*\S+|"
                     r"\bBearer\s+\S{8,}|-----BEGIN", re.IGNORECASE)
_LONG = re.compile(r"[A-Za-z0-9_+/=]{20,}")


def looks_secret(text: str) -> bool:
    """Whether ``text`` seems to hold a password or key, so that it is not saved."""
    if _SECRET.search(text):
        return True
    return any(re.search(r"[0-9]", one) and re.search(r"[a-z]", one) and re.search(r"[A-Z]", one) and "/" not in one for one in _LONG.findall(text))
