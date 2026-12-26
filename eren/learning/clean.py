"""Make search words of a problem without anything private (Web L2): fixed rules.

The user sees the words before they leave the computer. Left out: places and names of files, web and mail addresses, long numbers, what
looks like a key, everything in quotation marks that names a file, and the names of the Windows user and the computer.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from eren.learning.matching import looks_secret

LONGEST = 120
LONGEST_CODE = 14
_OUT = re.compile(r"[\"'\u201c\u2018][^\"'\u201c\u201d\u2018\u2019\n]*\.[a-z0-9]{2,5}[\"'\u201d\u2019]|"  # a name of a file in quotation marks
                  r"\b[a-z][a-z0-9+.\-]*://\S+|\bwww\.\S+|\S+@\S+\.\w+|\b[A-Za-z]:[\\/][^\"'<>|*?\n]*?(?=[\"'<>|*?\n]|\s-|\s\w+ing\b|$)|\\\\\S+|(?<![\w.])(?:~|\.{1,2})?/(?:[\w.\-]+/)+[\w.\-]*|"
                  r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\b\d{6,}\b", re.IGNORECASE)
_FILE = re.compile(r"[\"'\u201c\u2018]?[^\s\"'\u201c\u201d\u2018\u2019]+\.(?!exe\b|dll\b|js\b|NET\b)(?:[a-z][a-z0-9]{1,4})\b[\"'\u201d\u2019]?", re.IGNORECASE)
_LOOSE = frozenset("for at in on with to the a an of and or from is my when".split())  # at the end they stood before something private
_KEPT = re.compile(r"[^\w .+#\-']+")


def search_words(problem: str, about: str = "") -> str:
    """Return words for a web search, or an empty text if nothing useful is left."""
    text = _OUT.sub(" ", problem.replace("\u2019", "'"))
    text = _FILE.sub(" ", text)
    names = {name.casefold() for name in (Path.home().name, os.environ.get("USERNAME", ""), os.environ.get("COMPUTERNAME", "")) if len(name) > 2}
    words = [word for word in _KEPT.sub(" ", text).split() if word.casefold().strip(".'-") not in names and not _is_a_key(word)]
    if about and about.split()[0].casefold() not in {word.casefold() for word in words}:
        words.insert(0, about)
    while words and words[-1].casefold() in _LOOSE:
        words.pop()
    short = ""
    for word in words:
        if len(short) + len(word) + 1 > LONGEST:
            break
        short = f"{short} {word}".strip()
    return short if len(short.split()) >= 2 else ""


def _is_a_key(word: str) -> bool:
    """Whether ``word`` is no word, but letters and numbers mixed. Codes of errors are short: "0x80070005", "E0425"."""
    mixed = re.search(r"\d", word) is not None and re.search(r"[A-Za-z]", word) is not None
    return looks_secret(word) or (mixed and len(word) > LONGEST_CODE)
