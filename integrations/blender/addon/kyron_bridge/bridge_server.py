"""Bridge Server: the Blender side of the command queue (M6; ADR-005 r9 §4.5, §4.7; r11 CR-1).

A ``bpy.app.timers`` callback, about every 0.5 s, claims one command from
``%LOCALAPPDATA%\\KYRON\\blender\\inbox``, hands it to the Adapter, writes
exactly one result atomically to ``outbox`` and only then removes its
``processing`` file.

Claim (r11 CR-1): first create the owner marker ``inbox\\<id>.owner``
exclusively, then rename the command to ``processing``. Ownership comes only
from this Blender session's own successful creation, held in memory (M-1): a
marker created by KYRON, or in an earlier session, means the command is never
processed, read or answered. The add-on never reads or removes a marker (M-5).

Rules (r9 §4.7): at most one result per command id, never overwritten (rule 0);
only files named exactly ``<id>.json`` are claimed, never ``*.tmp`` (rule 0a);
a command whose identifiers cannot be read gets no result (rule 0b);
claim only after creating the owner marker; never touch ``*.owner`` files
otherwise (rule 0a, r11).

Reworked from ErenAI ``Engines/BlenderBridge/bridge_server.py`` (snapshot
S-ERN-1): the shared ``command_queue.json`` read-modify-write, the queue inside
the repository and the missing results are replaced.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any  # bpy and bmesh exist only inside Blender, so no precise type is available

from . import adapter

_LOGGER = logging.getLogger("kyron_bridge")

INTERVAL_SECONDS = 0.5
COMMAND_NAME = re.compile(r"^[0-9a-f]{32}\.json$")
IDENTIFIERS = ("contract_version", "id", "nonce", "operation")
OWNER_SUFFIX = ".owner"
OWNER_IDENTITY = b"bridge"  # diagnostic only (r11 M-2)

_owned: set[str] = set()  # r11 M-1: markers this session created and has not yet claimed through


def queue_root() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\blender`` (the folder KYRON writes to)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "blender"


def _write_result(outbox: Path, command_id: str, result: dict) -> None:
    temporary = outbox / f"{command_id}.json.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(result, handle)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, outbox / f"{command_id}.json")


def _create_marker(path: Path) -> bool:
    """Create the owner marker exclusively; ``False`` if it exists or creation failed (r11 M-1, M-4)."""
    try:
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    except OSError:
        return False  # exists (not ours), or failed: treated as not created
    try:
        os.write(handle, OWNER_IDENTITY)
    except OSError:
        pass  # M-2: the identity is diagnostic only; the creation established ownership
    finally:
        os.close(handle)
    return True


def process_one(root: Path, bpy: Any, bmesh: Any, now: datetime | None = None) -> str | None:
    """Claim and handle at most one command; return its id, or ``None`` when nothing was claimed."""
    inbox, processing, outbox = root / "inbox", root / "processing", root / "outbox"
    if not inbox.is_dir():
        return None
    for name in sorted(n for n in os.listdir(inbox) if COMMAND_NAME.match(n)):
        processing.mkdir(parents=True, exist_ok=True)
        outbox.mkdir(parents=True, exist_ok=True)
        claimed = processing / name
        command_id = name[:-5]
        if command_id not in _owned:
            if not _create_marker(inbox / f"{command_id}{OWNER_SUFFIX}"):
                continue  # owned by KYRON or an earlier session, or not created: never processed
            _owned.add(command_id)
        try:
            os.replace(inbox / name, claimed)  # the claim (r11 §4.5 step 2), only as the owner
        except FileNotFoundError:
            _owned.discard(command_id)  # gone from the inbox: nothing to claim
            continue
        except OSError:
            continue  # locked: still ours, retried at the next tick
        _owned.discard(command_id)
        try:
            command = json.loads(claimed.read_text(encoding="utf-8"))
            if not all(isinstance(command.get(key), str) for key in IDENTIFIERS) or command["id"] != command_id:
                raise ValueError("identifiers")
        except (OSError, ValueError, AttributeError):
            _LOGGER.warning("KYRON command %s could not be read; no result written.", command_id)
            return command_id  # rule 0b: KYRON's deadline procedure decides
        if (outbox / name).exists():
            _LOGGER.warning("KYRON command %s already has a result; not overwritten.", command_id)
            claimed.unlink(missing_ok=True)
            return command_id
        result = adapter.handle(command, bpy=bpy, bmesh=bmesh, now=now)
        if result is None:
            _LOGGER.warning("KYRON command %s stopped before any change; no result written.", command_id)
            return command_id
        _write_result(outbox, command_id, result)
        claimed.unlink(missing_ok=True)
        _LOGGER.info("KYRON command %s: %s.", command_id, result["status"])
        return command_id
    return None


def tick() -> float:
    """Timer callback: handle at most one command, then run again after the interval. Never raises."""
    try:
        import bmesh
        import bpy

        process_one(queue_root(), bpy, bmesh)
    except Exception:  # noqa: BLE001 - the timer must keep running
        _LOGGER.exception("KYRON bridge tick failed.")
    return INTERVAL_SECONDS
