"""Rule-based extraction of actions, targets and details from normalized tokens.

Reconstructed from ErenAI ``Engines/Brain/classifier.py``,
``entity_extractor.py``, ``engine_extractor.py`` and the nine detail
extractors (commit ``3509a41``). All twelve shared one rule, kept here once:

* categories are checked in table order, and the **first category** with any
  matching token wins (not the first matching token);
* a token matches only a single-word entry, so multi-word entries such as
  ``"look for"`` never match;
* ``quantity`` converts the matching category key to ``int``.

``all_matches`` is new: it lists every matching category so the
conversation seam can detect ambiguous requests without changing the rule.
"""

from __future__ import annotations

from collections.abc import Sequence

from eren.brain.knowledge import WordTable


def first_match(table: WordTable, tokens: Sequence[str]) -> str | None:
    """Return the first category of ``table`` that any token belongs to."""
    for category, words in table.items():
        for token in tokens:
            if token in words:
                return category
    return None


def all_matches(table: WordTable, tokens: Sequence[str]) -> tuple[str, ...]:
    """Return every category of ``table`` that some token belongs to, in table order."""
    return tuple(category for category, words in table.items() if any(token in words for token in tokens))


def extract_quantity(table: WordTable, tokens: Sequence[str]) -> int | None:
    """Return the first matching number as an ``int``, or ``None``."""
    value = first_match(table, tokens)
    return int(value) if value is not None else None
