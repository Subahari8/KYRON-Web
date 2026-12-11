"""Blender Queue Client: the KYRON side of the command queue (M6; ADR-005 r9 §4.5).

Architecture (Owner decision, OD-1 A)::

    Queue Client -> command queue -> Bridge Server -> Adapter -> Executors -> Blender API

The command queue is ``%LOCALAPPDATA%\\KYRON\\blender\\`` (ADR-011 D9) with
``inbox``, ``processing``, ``outbox`` and ``withdrawn`` folders and one JSON
file per command. This client publishes a command, waits for its result and,
at the deadline, runs the deadline procedure D-1 to D-6. It never touches
``bpy``; the Bridge Server runs inside Blender.

Timing (r9 §4.5 T-1 to T-5) uses admission checks: a file operation is
started only when the monotonic-clock reading just before it shows that the
limit has not been reached, and only calls that complete before the cutoff
count as evidence. A file-system call cannot be interrupted, so the return can
be later than the cutoff by at most one call plus scheduling latency.

Reworked from ErenAI ``Engines/BlenderBridge/queue_client.py`` (snapshot
S-ERN-1): the single read-modify-write ``command_queue.json`` inside the
repository is replaced by atomic one-file-per-command publication outside it.
Imports only ``shared`` and the standard library (validator rule V-4).
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from shared.contracts.blender import BlenderCommand, Classification, ResultClass, classify_result, new_command

_LOGGER = logging.getLogger(__name__)

WAIT_SECONDS = 15.0  # r9 AQ-4: Blender wait
MARGIN_SECONDS = 2.0  # r9 AQ-4: margin of at most 2 s
GRACE_SECONDS = 1.0  # r9 D-3, accepted r7
POLL_SECONDS = 0.1
RETRY_SECONDS = 0.05
FOLDERS = ("inbox", "processing", "outbox", "withdrawn")


def default_queue_root() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\blender`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "blender"


class DeliveryKind(str, Enum):
    """What KYRON can establish about one command (r9 §4.5 states, §4.8 rows)."""

    NOT_PUBLISHED = "not_published"  # B-3: failed before the publication rename was attempted
    VALID = "valid"  # a valid matching result: rows A-1 to A-5
    INCONSISTENT = "inconsistent"  # B-8: matching but inconsistent
    WITHDRAWN = "withdrawn"  # B-5 / D-2: KYRON's own withdrawal rename succeeded (interim rule: not proof, OD-10)
    CLAIM_OBSERVED = "claim_observed"  # B-6 / D-4
    UNRESOLVED = "unresolved"  # B-7 / D-6
    CLOSED = "closed"  # B-4: the client is shut down; nothing was written


@dataclass(frozen=True)
class Delivery:
    """The outcome of one ``submit``."""

    kind: DeliveryKind
    row: str | None = None
    result: dict[str, object] = field(default_factory=dict)
    detail: str = ""


class FileOps:
    """The file operations the client uses; tests replace them to simulate locks and blocking."""

    def write_new(self, path: Path, text: str) -> None:
        with open(path, "x", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

    def replace(self, source: Path, target: Path) -> None:
        os.replace(source, target)

    def read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def exists(self, path: Path) -> bool:
        return path.exists()

    def remove(self, path: Path) -> None:
        path.unlink()

    def names(self, folder: Path) -> list[str]:
        return [entry.name for entry in os.scandir(folder)] if folder.is_dir() else []

    def make_dirs(self, root: Path) -> None:
        for name in FOLDERS:
            (root / name).mkdir(parents=True, exist_ok=True)


class _Cutoff(Exception):
    """The cutoff was observed; no further operation is admitted."""


class BlenderQueueClient:
    """Publish one command at a time and establish what happened to it."""

    def __init__(
        self,
        root: Path | None = None,
        *,
        wait: float = WAIT_SECONDS,
        margin: float = MARGIN_SECONDS,
        grace: float = GRACE_SECONDS,
        poll: float = POLL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        files: FileOps | None = None,
    ) -> None:
        """Use ``root`` (default: the per-user queue folder); nothing is read or written yet."""
        if not 0 < margin <= 2.0:
            raise ValueError("margin must be greater than 0 and at most 2 seconds (r9 AQ-4).")
        self.root = root if root is not None else default_queue_root()
        self._wait, self._margin, self._grace, self._poll = wait, margin, grace, poll
        self._clock, self._sleep, self._now = clock, sleep, now
        self._files = files if files is not None else FileOps()
        self._lock = threading.Lock()
        self._closed = False
        self._awaiting: set[str] = set()
        self._published: set[str] = set()

    # -- public ---------------------------------------------------------------------------

    def submit(self, operation: str, parameters: dict[str, object]) -> Delivery:
        """Publish one command and return what the evidence establishes (r9 §4.5)."""
        with self._lock:
            if self._closed:
                return Delivery(DeliveryKind.CLOSED, detail="shut down")
        command = new_command(operation, parameters, command_id=uuid.uuid4().hex, nonce=secrets.token_hex(16),
                              now=self._now())
        with self._lock:
            self._awaiting.add(command.id)
        try:
            self._remove_late_results()
            return self._submit(command)
        finally:
            with self._lock:
                self._awaiting.discard(command.id)

    def shutdown(self) -> None:
        """Stop sending; try to withdraw this session's commands still in the inbox (one shared grace). Never raises."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            pending = sorted(self._published)
        try:
            end = self._clock() + self._grace
            for command_id in pending:
                source = self.root / "inbox" / f"{command_id}.json"
                while self._clock() < end:  # admission check (T-5)
                    try:
                        self._files.replace(source, self.root / "withdrawn" / f"{command_id}.json")
                        break
                    except FileNotFoundError:
                        break
                    except OSError:
                        self._sleep(RETRY_SECONDS)
        except Exception:  # noqa: BLE001 - shutdown never raises (r9 R-11)
            _LOGGER.exception("Blender queue client shutdown failed.")
        _LOGGER.info("Blender queue client shut down.")

    # -- publication and waiting ------------------------------------------------------------

    def _submit(self, command: BlenderCommand) -> Delivery:
        inbox = self.root / "inbox"
        temporary = inbox / f"{command.id}.json.tmp"
        published = inbox / f"{command.id}.json"
        try:
            self._files.make_dirs(self.root)
            self._files.write_new(temporary, command.to_json())
        except OSError as error:  # r9 B-3: the publication rename was never attempted
            _LOGGER.warning("Blender command %s not published: %s.", command.id, type(error).__name__)
            try:
                self._files.remove(temporary)
            except OSError:
                pass
            return Delivery(DeliveryKind.NOT_PUBLISHED, detail=type(error).__name__)
        start = self._clock()  # r9 §4.5: times are measured from the publication rename attempt
        with self._lock:
            self._published.add(command.id)  # the publication record: attempted from here on (G-1)
        try:
            self._files.replace(temporary, published)
        except OSError as error:  # r9 B-12: publication ambiguous; continue as possibly published
            _LOGGER.warning("Blender command %s publication ambiguous: %s.", command.id, type(error).__name__)
        deadline, cutoff = start + self._wait, start + self._wait + self._margin
        try:
            while self._clock() < deadline:  # T-1 admission check
                found = self._check_result(command, cutoff)
                if found is not None:
                    return self._finish(command, found)
                self._sleep(max(0.0, min(self._poll, deadline - self._clock())))
            return self._finish(command, self._deadline_procedure(command, cutoff))
        except _Cutoff:
            return self._finish(command, Delivery(DeliveryKind.UNRESOLVED, detail="cutoff"))

    def _finish(self, command: BlenderCommand, delivery: Delivery) -> Delivery:
        if delivery.kind in (DeliveryKind.VALID, DeliveryKind.INCONSISTENT, DeliveryKind.WITHDRAWN):
            with self._lock:
                self._published.discard(command.id)
        _LOGGER.info("Blender command %s: %s %s.", command.id, delivery.kind.value, delivery.row or "")
        return delivery

    def _admit(self, cutoff: float) -> None:
        if self._clock() >= cutoff:
            raise _Cutoff()

    def _check_result(self, command: BlenderCommand, cutoff: float) -> Delivery | None:
        """Read ``outbox\\<id>.json`` once; return a delivery for a matching result, else ``None``."""
        path = self.root / "outbox" / f"{command.id}.json"
        self._admit(cutoff)
        try:
            text = self._files.read_text(path)
        except FileNotFoundError:
            return None
        except OSError:  # r9 §4.7 rule 5: a locked result is retried, never treated as a result
            return None
        self._admit(cutoff)  # T-3: evidence only from a call that completed before the cutoff
        try:
            data = json.loads(text)
        except ValueError:
            return None  # V-1: non-matching, ignored
        found: Classification = classify_result(command, data)
        if found.kind is ResultClass.NON_MATCHING:
            _LOGGER.info("Blender command %s: non-matching result ignored (%s).", command.id, found.problem)
            return None
        try:
            self._files.remove(path)
        except OSError:
            pass  # removed later as a late result
        if found.kind is ResultClass.INCONSISTENT:
            _LOGGER.warning("Blender command %s: inconsistent result (%s).", command.id, found.problem)
            return Delivery(DeliveryKind.INCONSISTENT, detail=found.problem, result=found.result)
        return Delivery(DeliveryKind.VALID, row=found.row, result=found.result)

    # -- deadline procedure (r9 §4.5 D-1 to D-6) ---------------------------------------------

    def _deadline_procedure(self, command: BlenderCommand, cutoff: float) -> Delivery:
        found = self._check_result(command, cutoff)  # D-1
        if found is not None:
            return found
        inbox = self.root / "inbox" / f"{command.id}.json"
        withdrawn = self.root / "withdrawn" / f"{command.id}.json"
        grace_end: float | None = None
        while True:  # D-2, then D-3 retries within the grace
            self._admit(cutoff)
            if grace_end is not None and self._clock() >= grace_end:
                return Delivery(DeliveryKind.UNRESOLVED, detail="withdrawal failed within the grace")  # D-3 -> D-6
            try:
                self._files.replace(inbox, withdrawn)
            except FileNotFoundError:
                break  # not in the inbox: D-4 or D-5
            except OSError:
                self._admit(cutoff)
                if not self._files.exists(inbox):
                    break
                if grace_end is None:
                    grace_end = self._clock() + self._grace
                self._sleep(RETRY_SECONDS)
                continue
            self._admit(cutoff)  # T-3: a withdrawal completing after the cutoff proves nothing
            return Delivery(DeliveryKind.WITHDRAWN, detail="withdrawn by KYRON")
        self._admit(cutoff)
        claimed = self._files.exists(self.root / "processing" / f"{command.id}.json")
        found = self._check_result(command, cutoff)  # D-4 / D-5: check the outbox once more
        if found is not None:
            return found
        if claimed:
            return Delivery(DeliveryKind.CLAIM_OBSERVED, detail="claimed, no result")  # D-4
        return Delivery(DeliveryKind.UNRESOLVED, detail="command in no folder")  # D-5 -> D-6

    def _remove_late_results(self) -> None:
        """Remove result files for commands no longer awaited; log only their count (r9 §4.5)."""
        outbox = self.root / "outbox"
        with self._lock:
            awaiting = set(self._awaiting)
        removed = 0
        try:
            for name in self._files.names(outbox):
                if name.endswith(".json") and name[:-5] not in awaiting:
                    try:
                        self._files.remove(outbox / name)
                        removed += 1
                    except OSError:
                        pass
        except OSError:
            return
        if removed:
            _LOGGER.info("Removed %d late Blender result file(s).", removed)
