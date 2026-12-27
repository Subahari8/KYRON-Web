"""The user's quick messages (Web QM-1): what the buttons of the conversation say. A button only sends its text, as if the user had
written it; EREN asks before the same things as always.
"""

from __future__ import annotations

import json
import logging
import threading

from shared.storage.quick import FIRST, QuickStore, checked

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
        """``show`` the messages, or save the ones that ``what`` holds as a JSON list; return them, and what to ``told``.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        new = None if what == "show" else checked(json.loads(what))
        with self._guard:
            try:
                before = self._store.load()
            except OSError as error:
                _LOGGER.error("The quick messages cannot be read (%s).", type(error).__name__)
                return {"messages": FIRST, "told": UNREADABLE}  # the file is not overwritten
            if new is None or new == before:
                return {"messages": before, "told": ""}
            try:
                self._store.save(new)
            except OSError as error:
                _LOGGER.error("The quick messages cannot be saved (%s).", type(error).__name__)
                return {"messages": before, "told": NOT_SAVED}
            return {"messages": new, "told": ""}
