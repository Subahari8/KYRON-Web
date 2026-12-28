"""What the user was choosing when KYRON ended (Web IX-1): one small file, replaced as a whole.

Only fixed words and a number, never a name or a text. A file that cannot be used counts as none.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_ANSWERS = 5
_WORD = re.compile(r"[a-z]{1,12}")


@dataclass(frozen=True)
class Begun:
    """A new plan that is not finished: its type, what was answered, and the number of the project it is for, or 0."""

    kind: str = ""
    answers: tuple[str, ...] = ()
    project: int = 0


class ChoiceStore:
    """Loads and saves it."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> Begun:
        """Return what is kept, or nothing. It is not worth a message if that fails."""
        try:
            data = json.loads(self._path.read_bytes().decode("utf-8"))
            begun = Begun(data["kind"], tuple(data["answers"]), data["project"])
            _check(begun)
            return begun if data["format"] == FORMAT else Begun()
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return Begun()

    def save(self, begun: Begun) -> None:
        """Replace the file. Raises ``OSError`` if that fails, and ``ValueError`` for anything but fixed words."""
        _check(begun)
        write_safely(self._path, json.dumps({"format": FORMAT, **asdict(begun)}).encode("utf-8"))


def _check(begun: Begun) -> None:
    if type(begun.project) is not int or begun.project < 0 or len(begun.answers) > MOST_ANSWERS or not all(isinstance(one, str) and _WORD.fullmatch(one) for one in (begun.kind or "none", *begun.answers)):
        raise ValueError("no fixed words")
