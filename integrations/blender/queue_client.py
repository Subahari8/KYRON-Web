"""Blender Queue Client: the KYRON side of the command queue (M6; ADR-005 r9 §4.5, r11 CR-1).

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

Owner markers (r11 CR-1, rules M-1 to M-8): the Bridge Server claims a command,
and KYRON withdraws it, only after creating ``inbox\\<id>.owner`` exclusively,
so exactly one of them owns it. KYRON's ownership is recorded only in this
process's memory, never read from a marker (M-1, M-2). A withdrawal is reported
only when KYRON created the marker and the command was still in ``inbox``
afterwards (M-3). Markers are never removed while a command is live (M-5); a
stale marker is removed, command file first, at the next ``submit`` (M-6, M-7),
which runs on the mission worker after the Mission Manager has recorded the
outcome of every earlier action, including those of an earlier run.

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
OWNER_SUFFIX = ".owner"  # r11 CR-1: inbox\<id>.owner
OWNER_IDENTITY = "kyron"  # diagnostic only (M-2)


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
    WITHDRAWN = "withdrawn"  # B-5 / D-2: KYRON created the owner marker and the command was still in the inbox (M-3)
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

    def create_exclusive(self, path: Path, identity: str) -> None:
        """Create ``path`` only if it does not exist (``FileExistsError`` otherwise), then write ``identity``.

        Success of the creation alone establishes ownership (r11 M-1); a failure to
        write the identity is ignored, because the contents are diagnostic only (M-2).
        """
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
        try:
            os.write(handle, identity.encode("ascii"))
        except OSError:
            pass
        finally:
            os.close(handle)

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
        self._owned: set[str] = set()  # r11 M-1: markers this process created; never read from disk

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
            self._remove_stale_markers()
            return self._submit(command)
        finally:
            with self._lock:
                self._awaiting.discard(command.id)

    def shutdown(self) -> None:
        """Stop sending; try to withdraw this session's commands still in the inbox (one shared grace). Never raises.

        Each attempt follows D-2 and the owner-marker rules (r11): only a command whose
        marker KYRON created, and which was still in the inbox, is moved to ``withdrawn``.
        """
        with self._lock:
            if self._closed:
                return
            self._closed = True
            pending = sorted(self._published)
        try:
            end = self._clock() + self._grace
            for command_id in pending:
                while self._clock() < end:  # admission check (T-5)
                    state = self._create_marker(command_id)
                    if state == "failed":  # M-4: not created; retry within the shared grace
                        self._sleep(RETRY_SECONDS)
                        continue
                    if state == "created" and self._files.exists(self._inbox_file(command_id)):  # M-3
                        self._move_to_withdrawn(command_id)
                    break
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

    # -- owner markers (r11 CR-1, M-1 to M-7) -------------------------------------------------

    def _inbox_file(self, command_id: str) -> Path:
        return self.root / "inbox" / f"{command_id}.json"

    def _create_marker(self, command_id: str) -> str:
        """Try to own ``command_id``: ``created`` (this process owns it), ``exists`` or ``failed`` (M-1, M-4)."""
        with self._lock:
            if command_id in self._owned:
                return "created"  # this process already created it, for example during shutdown
        try:
            self._files.create_exclusive(self.root / "inbox" / f"{command_id}{OWNER_SUFFIX}", OWNER_IDENTITY)
        except FileExistsError:
            with self._lock:
                return "created" if command_id in self._owned else "exists"  # never assumed to be ours (M-4)
        except OSError:
            return "failed"  # M-4: treated as not created
        with self._lock:
            self._owned.add(command_id)
        return "created"

    def _move_to_withdrawn(self, command_id: str) -> bool:
        """Housekeeping after the evidence (M-3): move the command to ``withdrawn``; a failure changes nothing."""
        try:
            self._files.replace(self._inbox_file(command_id), self.root / "withdrawn" / f"{command_id}.json")
            return True
        except OSError:
            return False

    def _command_expired(self, path: Path) -> bool:
        """Whether the command at ``path`` has a readable ``expires_at`` that has passed (M-7)."""
        try:
            expires = datetime.fromisoformat(str(json.loads(self._files.read_text(path))["expires_at"]))
        except (OSError, ValueError, KeyError, TypeError):
            return False  # unreadable: never treated as expired
        return expires.tzinfo is not None and self._now() > expires

    def _remove_stale_markers(self) -> None:
        """Remove stale owner markers, command file first (r11 M-5 to M-7). Never changes an outcome.

        Runs at the start of ``submit``, on the mission worker: every command not awaited
        now has a recorded outcome (this run's earlier actions, or an earlier run's,
        recorded by the Mission Manager at start), so condition (1) of M-6 holds.
        """
        inbox = self.root / "inbox"
        with self._lock:
            awaiting, owned = set(self._awaiting), set(self._owned)
        try:
            names = [n for n in self._files.names(inbox) if n.endswith(OWNER_SUFFIX)]
            if names:
                self._files.make_dirs(self.root)  # the move target may not exist yet in a new session
        except OSError:
            return
        removed = 0
        for name in names:
            command_id = name[: -len(OWNER_SUFFIX)]
            if command_id in awaiting:
                continue
            command = self._inbox_file(command_id)
            try:
                if self._files.exists(command):  # M-6: a marker beside a command in the inbox is never stale
                    if command_id not in owned and not self._command_expired(command):
                        continue  # M-7: a leftover KYRON does not own is moved only after expires_at
                    if not self._move_to_withdrawn(command_id):
                        continue  # retried at the next pass; the marker stays
                self._files.remove(inbox / name)
                removed += 1
            except OSError:
                continue
            with self._lock:
                self._owned.discard(command_id)
        if removed:
            _LOGGER.info("Removed %d stale Blender owner marker(s).", removed)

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
        grace_end: float | None = None
        while True:  # D-2 (r11: create the owner marker), then D-3 retries within the grace
            self._admit(cutoff)
            if grace_end is not None and self._clock() >= grace_end:
                return Delivery(DeliveryKind.UNRESOLVED, detail="marker creation failed within the grace")  # D-6
            state = self._create_marker(command.id)
            if state != "failed":
                break
            if grace_end is None:  # D-3 / M-4
                grace_end = self._clock() + self._grace
            self._sleep(RETRY_SECONDS)
        self._admit(cutoff)  # T-3: a creation completing after the cutoff is not evidence
        if state == "created":
            present = self._files.exists(self._inbox_file(command.id))  # M-3 (b)
            self._admit(cutoff)  # T-3
            if present:
                if self._clock() < cutoff:  # T-2: housekeeping is admitted like any other call
                    self._move_to_withdrawn(command.id)
                return Delivery(DeliveryKind.WITHDRAWN, detail="withdrawn by KYRON")  # B-5
        claimed = state == "exists" or self._files.exists(self.root / "processing" / f"{command.id}.json")  # D-4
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
