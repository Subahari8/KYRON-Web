"""Tokenizing and normalizing user text for the EREN Brain.

Reconstructed from ErenAI ``Engines/Brain/tokenizer.py`` and
``normalizer.py`` (commit ``3509a41``) with the same behaviour: lower-case,
split on word characters and apostrophes, then drop the configured ignore
words. Order and duplicates are kept.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

_WORD = re.compile(r"\b[\w']+\b")


def tokenize(sentence: str) -> tuple[str, ...]:
    """Return the lower-cased words of ``sentence``."""
    return tuple(_WORD.findall(sentence.lower()))


def normalize(tokens: Iterable[str], ignore_words: frozenset[str]) -> tuple[str, ...]:
    """Return ``tokens`` without the words in ``ignore_words``."""
    return tuple(token for token in tokens if token not in ignore_words)
