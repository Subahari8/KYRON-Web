"""The user's quick messages (Web QM-1): what the buttons of the conversation say, for every workspace its own (QM-4). A button only sends its text, as if the user had
written it; EREN asks before the same things as always.
"""

from __future__ import annotations

import json
import logging
import threading

from shared.storage.quick import FIRST, QuickStore, checked, filled

_LOGGER = logging.getLogger(__name__)

NOT_SAVED = "I could not save the buttons, so they are as before."
UNREADABLE = "Your own buttons cannot be read now, so these are the first ones. Nothing was changed."


class QuickMessages:
    """What stands on the buttons. Safe to use from any thread."""

    def __init__(self, store: QuickStore) -> None:
        """Nothing is read yet."""
        self._store = store
        self._guard = threading.Lock()

    def do(self, what: str) -> dict[str, object]:
        """``show`` the messages of all workspaces, or change those of one: ``{"place": "develop", "messages": [...]}``, or ``null`` for the first ones.

        Returns all of them, and what to ``told``.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        place, new = "", None
        if what != "show":
            wish = json.loads(what)
            if not isinstance(wish, dict) or set(wish) != {"place", "messages"} or wish["place"] not in FIRST:
                raise ValueError("not understood")
            place, new = wish["place"], None if wish["messages"] is None else checked(wish["messages"])
        with self._guard:
            try:
                before = self._store.load()
            except OSError as error:
                _LOGGER.error("The quick messages cannot be read (%s).", type(error).__name__)
                return {"places": _all({}), "told": UNREADABLE}  # the file is not overwritten
            after = {name: messages for name, messages in before.items() if name != place}
            if new is not None:
                after[place] = new
            if not place or after == before:
                return {"places": _all(before), "told": ""}
            try:
                self._store.save(after)
            except OSError as error:
                _LOGGER.error("The quick messages cannot be saved (%s).", type(error).__name__)
                return {"places": _all(before), "told": NOT_SAVED}
            return {"places": _all(after), "told": ""}


def _all(own: dict[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    return {place: own.get(place) or filled(first) for place, first in FIRST.items()}
