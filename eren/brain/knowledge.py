"""EREN Brain knowledge: the JSON word tables the intent pipeline matches against.

Reconstructed from ErenAI ``Managers/knowledge_manager.py`` (commit
``3509a41``). The twelve tables are byte-identical copies of the ErenAI
``Knowledge/*.json`` files, kept beside this module. Tables are loaded once,
validated, and exposed read-only; category order is preserved because the
pipeline returns the first matching category.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

_LOGGER = logging.getLogger(__name__)

KNOWLEDGE_DIRECTORY = Path(__file__).resolve().parent / "knowledge"
CATEGORY_TABLES: tuple[str, ...] = (
    "engines",
    "objects",
    "numbers",
    "colors",
    "materials",
    "modifiers",
    "directions",
    "units",
    "file_types",
    "project_types",
)

WordTable = Mapping[str, tuple[str, ...]]


class KnowledgeError(RuntimeError):
    """A knowledge file is missing, unreadable or malformed."""


class KnowledgeBase:
    """Read-only access to the Brain's word tables."""

    def __init__(self, directory: Path = KNOWLEDGE_DIRECTORY) -> None:
        """Load and validate every table from ``directory``.

        Raises:
            KnowledgeError: If a file is missing, is not valid JSON, or does
                not have the expected shape.
        """
        self._directory = directory
        commands = self._load("brain_commands")
        if not isinstance(commands, dict):
            raise KnowledgeError("brain_commands must be an object.")
        self.actions: WordTable = self._table(commands.get("actions"), "brain_commands.actions")
        self.targets: WordTable = self._table(commands.get("targets"), "brain_commands.targets")
        language = self._load("language")
        ignore = language.get("ignore_words") if isinstance(language, dict) else None
        self.ignore_words: frozenset[str] = frozenset(self._words(ignore, "language.ignore_words"))
        self.categories: Mapping[str, WordTable] = MappingProxyType(
            {name: self._table(self._load(name), name) for name in CATEGORY_TABLES},
        )
        _LOGGER.debug("EREN knowledge loaded: %d tables.", len(CATEGORY_TABLES) + 2)

    def category(self, name: str) -> WordTable:
        """Return the category table ``name`` (for example ``"colors"``).

        Raises:
            KeyError: If ``name`` is not a category table.
        """
        return self.categories[name]

    def _load(self, name: str) -> object:
        path = self._directory / f"{name}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except OSError as error:
            raise KnowledgeError(f"Knowledge file {name}.json could not be read.") from error
        except json.JSONDecodeError as error:
            raise KnowledgeError(f"Knowledge file {name}.json is not valid JSON.") from error

    @classmethod
    def _table(cls, value: object, name: str) -> WordTable:
        if not isinstance(value, dict):
            raise KnowledgeError(f"Knowledge table {name} must be an object.")
        return MappingProxyType(
            {str(key): cls._words(words, f"{name}.{key}") for key, words in value.items()},
        )

    @staticmethod
    def _words(value: object, name: str) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(word, str) for word in value):
            raise KnowledgeError(f"Knowledge entry {name} must be a list of strings.")
        return tuple(value)
