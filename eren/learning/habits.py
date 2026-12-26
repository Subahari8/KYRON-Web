"""Notice what the user does again and again (Web L2): the same commands after one another on three different days.

Only commands whose words are all EREN's own are noted ("open brave", "set volume to 40"). A search, a name of a file or anything else that
the user has chosen freely is never noted, and it ends a series.
"""

from __future__ import annotations

from datetime import datetime

from eren.learning.memory import Memory
from shared.storage.experience import Measured

PREFIX = "WORDS|"
DAYS = 3
MOST, LEAST = 5, 2  # commands in a series
PAUSE = 300.0  # seconds between two commands of a series
SINCE = 60 * 86400.0


def series(memory: Memory, command: str) -> tuple[str, ...]:
    """Note that ``command`` has worked (an empty text: something that is not noted). Return a series that ends with it and was done on
    three days, the longest one, or nothing."""
    memory.measure(PREFIX + command, "completed" if command else "other")
    if not command:
        return ()
    runs = _runs(memory.measured_all(PREFIX, SINCE))
    if not runs:
        return ()
    now = [one.key.removeprefix(PREFIX) for one in runs[-1]]
    for length in range(min(MOST, len(now)), LEAST - 1, -1):
        wanted = now[-length:]
        if len(set(wanted)) != length:
            continue
        days, goes_on = set(), 0
        for run in runs:
            names = [one.key.removeprefix(PREFIX) for one in run]
            for at in range(len(names) - length + 1):
                if names[at:at + length] == wanted:
                    days.add(datetime.fromtimestamp(run[at].when).date())
                    goes_on += run is not runs[-1] and at + length < len(names)
        if len(days) >= DAYS and goes_on < DAYS - 1:  # otherwise it was always longer: wait for the rest
            return tuple(wanted)
    return ()


def _runs(all_of_them: tuple[Measured, ...]) -> list[list[Measured]]:
    runs: list[list[Measured]] = []
    before: Measured | None = None
    for one in all_of_them:
        if one.outcome != "completed":
            before = None
            continue
        if before is None or one.when - before.when > PAUSE:
            runs.append([])
        runs[-1].append(one)
        before = one
    return runs
