"""OBS executor: the EREN side of M8 (OBS-001; ADR-005 executor for engine ``OBS``; ADR-011 D10/D11).

Capabilities (Owner decisions M8-D4 to M8-D7):

* ``RECORD_START`` — "start recording [series]": a new session part (folder
  and ``session.json``), then recording started and confirmed by OBS, which
  records to **its own** configured folder (M8-D12; KYRON never changes it);
* ``RECORD_STOP`` — "stop recording": OBS stopped and the exact file it
  returned confirmed and recorded in the session. Moving that file into the
  session folder ("organize recording", M8-D13 to M8-D16) is **not**
  implemented: it waits for the Architecture Authority's decision (M8-D14);
* ``SCENE`` — "switch to <name> scene": a scene of OBS, matched ignoring case;
* ``MARK`` — "mark this [as <note>]": a timestamp marker at OBS's own recording
  time (``outputDuration``, M8-D19), stored only in the session's
  ``session.json`` (M8-D20), only for a KYRON-started recording (M8-D21).
  Notes are user text: at most 100 characters and never logged.

Association (F-1 fix, Owner-approved plan of 2026-12-12): a session belongs to
the recording OBS is running only if ``now - outputDuration`` (the moment that
recording's timeline began) lies within ``ASSOCIATION_TOLERANCE`` of the
session's stored ``obs_origin`` or, for a session without one, within
``-1 s .. UNCONFIRMED_WINDOW`` of its ``created`` time. Otherwise a marker is
refused and a stop does not link the file. The clock decides association
only; it never supplies a timestamp. Accepted limitation: a pause in OBS of
more than 3 s looks like a restart.

Anything else (``OPEN``, ``CLOSE`` …) is not a capability, so the registry
refuses it: OBS must already be running and is never launched, closed or
killed by KYRON (M8-D5; ADR-011 D10).

Outcomes follow the evidence (M8-D7, OBS-001 §4): ``REFUSED`` only when
nothing was changed; ``COMPLETED`` only when OBS confirms the result (and, for a
stop, the saved file exists with a non-zero, stable size); ``FAILED`` when OBS
reports an error; ``OUTCOME_UNKNOWN`` when the connection is lost after a change
was requested. Logs carry the action and outcome only — no names, paths or
password (D16).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from eren.engines.obs_session import Session, SessionError, SessionStore
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    not_capable_message,
    outcome_unknown,
    refused,
)
from eren.planning.plan import Action
from integrations.obs.client import (
    ObsAuthFailed,
    ObsClient,
    ObsConnection,
    ObsConnectionLost,
    ObsCredentialMissing,
    ObsLoggingUnsafe,
    ObsRequestFailed,
    ObsUnavailable,
    SETUP_COMMAND,
)

_LOGGER = logging.getLogger(__name__)

ENGINE = "OBS"
CONTRACT_VERSION = "1"  # the ADR-005 V1 executor interface (r9 §4.2)
CAPABILITIES = frozenset({"RECORD_START", "RECORD_STOP", "SCENE", "MARK"})
ACTION_TIMEOUT = 15.0
FILE_WAIT_SECONDS = 5.0
FILE_POLL_SECONDS = 0.5
START_CONFIRM_SECONDS = 5.0  # F-1a: OBS starts its output after answering StartRecord
START_POLL_SECONDS = 0.25
ASSOCIATION_TOLERANCE = 3.0  # s: the same recording's timeline origin stays put (F-1; live spread 28 ms)
UNCONFIRMED_WINDOW = 9.0  # s after ``created`` for sessions without an origin: 5 s start wait + 3 s + 1 s rounding

NO_CREDENTIAL = f"The OBS password is not set up yet, so nothing was done. Store it once with: {SETUP_COMMAND}"
AUTH_FAILED = f"OBS rejected the stored password, so nothing was done. Update it with: {SETUP_COMMAND}"
NOT_RUNNING = "OBS is not running or not reachable. Please start OBS first; nothing was done."
LOGGING_UNSAFE = ("KYRON did not connect to OBS because the OBS library's logging is not silenced and would record "
                  "the password. Nothing was done.")
CONNECTION_LOST_EARLY = "The connection to OBS was lost before anything was changed, so nothing was done."
ALREADY_RECORDING = "OBS is already recording, so nothing was changed."
NOT_RECORDING = "OBS is not recording, so nothing was changed."
START_UNKNOWN = "OBS may or may not be recording: the connection was lost after the start request. Please check OBS."
START_UNCONFIRMED = ("OBS accepted the start request but did not confirm recording within 5 seconds; it may still "
                     "start. Please check OBS.")
STOP_UNKNOWN = "OBS may or may not have stopped: the connection was lost after the stop request. Please check OBS."
FILE_UNCONFIRMED = ("OBS stopped recording, but KYRON could not confirm the saved file. Please check OBS's recording "
                    "folder.")
MAX_NOTE = 100
NOT_RECORDING_MARK = "OBS is not recording, so no marker was added."
NO_SESSION_MARK = ("This recording was not started through KYRON, so no marker was added. Start recordings with "
                   "\"start recording\" to use markers.")
NO_TIME_MARK = "OBS did not report its recording time, so no marker was added."
NOTE_TOO_LONG = f"The marker note is longer than {MAX_NOTE} characters, so no marker was added."
NOT_ASSOCIATED_MARK = ("KYRON cannot confirm that the running recording is the one it started (it may have been "
                       "stopped or restarted in OBS), so no marker was added.")
MARK_NOT_SAVED = ("The marker could not be saved in the recording session; earlier markers are unchanged. Nothing "
                  "changed in OBS.")
NO_SCENE_NAME = "Which scene? Say, for example, \"switch to gameplay scene\". Nothing was changed."


class ObsExecutor:
    """The executor for OBS: start and stop recording sessions and switch scenes."""

    def __init__(
        self,
        client: ObsClient | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        file_wait: float = FILE_WAIT_SECONDS,
        start_wait: float = START_CONFIRM_SECONDS,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        """Use ``client`` (default: the per-user settings and Credential Manager); construction performs no I/O.

        ``now`` returns the current local time; it is used only to associate a session with OBS's recording.
        """
        self._client = client if client is not None else ObsClient()
        self._clock, self._sleep = clock, sleep
        self._now = now if now is not None else _wall_now
        self._file_wait, self._start_wait = file_wait, start_wait

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="OBS", contract_version=CONTRACT_VERSION,
                                action_timeout=ACTION_TIMEOUT)

    @property
    def capabilities(self) -> frozenset[str]:
        return CAPABILITIES

    def execute(self, action: Action) -> ActionResult:
        """Run one OBS action on the mission worker and report what the evidence establishes."""
        if action.action not in CAPABILITIES:
            return refused(not_capable_message(ENGINE, action.action))
        name = dict(action.details).get("name")
        name = name if isinstance(name, str) and name.strip() else None
        try:
            if action.action == "RECORD_START":
                result = self._start(name)
            elif action.action == "RECORD_STOP":
                result = self._stop()
            elif action.action == "MARK":
                result = self._add_marker(name)
            else:
                result = self._scene(name)
        except ObsLoggingUnsafe:
            result = refused(LOGGING_UNSAFE)
        except ObsCredentialMissing:
            result = refused(NO_CREDENTIAL)
        except ObsAuthFailed:
            result = refused(AUTH_FAILED)
        except ObsUnavailable:
            result = refused(NOT_RUNNING)
        except ObsConnectionLost:
            result = refused(CONNECTION_LOST_EARLY)  # only reads had been sent
        _LOGGER.info("OBS %s: %s.", action.action, result.outcome.value)
        return result

    def shutdown(self) -> None:
        """Nothing to stop: KYRON never stops or closes OBS (ADR-011 D10); connections are per action."""

    # -- actions ---------------------------------------------------------------------------------

    def _start(self, series: str | None) -> ActionResult:
        store = SessionStore(self._client.settings().recording_root)
        with self._client.connection() as obs:
            if obs.recording_active():
                return refused(ALREADY_RECORDING)
            self._recover(store)
            try:
                session = store.create(series)
            except SessionError as error:
                return refused(f"{error} Nothing was started.")
            try:
                obs.start_record()
                active, duration = self._wait_until_recording(obs)
            except ObsRequestFailed as error:
                self._mark(store, session, "failed", "OBS rejected the start")
                return ActionResult(ActionOutcome.FAILED, f"OBS could not start recording (code {error.code}).",
                                    PartialChanges.NO)
            except ObsConnectionLost:
                self._mark(store, session, "unknown", "connection lost after the start request")
                return outcome_unknown(START_UNKNOWN)
            if not active:  # F-1a: one "not yet" is no evidence of failure
                self._mark(store, session, "unknown", "start not confirmed in time")
                return outcome_unknown(START_UNCONFIRMED)
            origin = None
            if duration is not None:
                origin = (self._now() - timedelta(milliseconds=duration)).isoformat(timespec="milliseconds")
            self._mark(store, session, "recording", None, started=_now(), obs_origin=origin)
            return completed(f"Recording started: {session.series} {session.part}.")

    def _stop(self) -> ActionResult:
        store = SessionStore(self._client.settings().recording_root)
        with self._client.connection() as obs:
            active, duration = obs.record_status()  # the same request as before; now also the duration (F-1)
            if not active:
                self._recover(store)
                return refused(NOT_RECORDING)
            now = self._now()
            session = store.latest("recording", "unknown")  # the newest session KYRON started, if any
            linked = session is not None and duration is not None and self._associated(session, duration, now)
            stale = session if session is not None and not linked else None
            if not linked:
                session = None  # F-1: never link OBS's file to a session it does not belong to
            try:
                output = obs.stop_record()
            except ObsRequestFailed as error:
                return ActionResult(ActionOutcome.FAILED, f"OBS could not stop recording (code {error.code}).",
                                    PartialChanges.NO)
            except ObsConnectionLost:
                if session is not None:
                    self._mark(store, session, "unknown", "connection lost after the stop request")
                return outcome_unknown(STOP_UNKNOWN)
            if stale is not None:
                self._mark(store, stale, "interrupted", "the stopped recording did not match this session")
            confirmed = output is not None and self._file_confirmed(Path(output))
            if not confirmed:
                if session is not None:
                    self._mark(store, session, "unknown", "saved file not confirmed", stopped=_now(),
                               output_file=output)
                return outcome_unknown(FILE_UNCONFIRMED)
            if session is not None:  # the exact file OBS returned, left where OBS wrote it (M8-D12)
                self._mark(store, session, "saved", None, stopped=_now(), output_file=output)
            if stale is not None:
                return completed(f"Recording saved: {Path(output).name}. It was not the recording KYRON started, "
                                 f"so it was not added to {stale.series} {stale.part}.")
            return completed(f"Recording saved: {Path(output).name}.")

    def _scene(self, name: str | None) -> ActionResult:
        if name is None:
            return refused(NO_SCENE_NAME)
        with self._client.connection() as obs:
            match = next((scene for scene in obs.scene_names() if scene.casefold() == name.casefold()), None)
            if match is None:
                return refused(f"OBS has no scene named \"{name}\", so nothing was changed.")
            if obs.current_scene() == match:
                return completed(f"Scene \"{match}\" is already active.")
            try:
                obs.set_scene(match)
                current = obs.current_scene()
            except ObsRequestFailed as error:
                return ActionResult(ActionOutcome.FAILED, f"OBS could not switch the scene (code {error.code}).",
                                    PartialChanges.NO)
            except ObsConnectionLost:
                return outcome_unknown("OBS may or may not have switched the scene: the connection was lost. "
                                       "Please check OBS.")
            if current != match:
                return ActionResult(ActionOutcome.FAILED, f"OBS did not switch to scene \"{match}\".",
                                    PartialChanges.NO)
            return completed(f"Switched to scene \"{match}\".")

    def _add_marker(self, note: str | None) -> ActionResult:
        note = clean_note(note)
        if note is not None and len(note) > MAX_NOTE:
            return refused(NOTE_TOO_LONG)
        store = SessionStore(self._client.settings().recording_root)
        with self._client.connection() as obs:
            active, milliseconds = obs.record_status()
            now = self._now()
        if not active:
            return refused(NOT_RECORDING_MARK)
        if milliseconds is None:
            return refused(NO_TIME_MARK)  # never a wall-clock substitute (M8-D19)
        session = store.latest("recording")
        if session is None:
            return refused(NO_SESSION_MARK)  # M8-D21
        if not self._associated(session, milliseconds, now):
            return refused(NOT_ASSOCIATED_MARK)  # F-1: a stale session never takes another recording's markers
        try:
            _, marker = store.add_marker(session, milliseconds, note)
        except SessionError:
            return ActionResult(ActionOutcome.FAILED, MARK_NOT_SAVED, PartialChanges.NO)
        shown = marker["timestamp"].split(".")[0]
        return completed(f"Marker {marker['id']} at {shown}" + (f" \u2014 {note}." if note else "."))

    # -- helpers ---------------------------------------------------------------------------------

    def _recover(self, store: SessionStore) -> None:
        """Mark sessions left ``recording`` while OBS is not recording as interrupted (FR-OBS-07)."""
        for session in store.sessions("recording"):
            self._mark(store, session, "interrupted", "OBS was not recording when KYRON checked")

    def _wait_until_recording(self, obs: ObsConnection) -> tuple[bool, int | None]:
        """Poll OBS's record status for a bounded time after StartRecord (F-1a); return (active, duration ms)."""
        end = self._clock() + self._start_wait
        while True:
            active, duration = obs.record_status()
            if active:
                return True, duration
            if self._clock() >= end:
                return False, None
            self._sleep(START_POLL_SECONDS)

    def _associated(self, session: Session, duration_ms: int, now: datetime) -> bool:
        """Whether OBS's running recording is the one ``session`` started (F-1; see the module docstring)."""
        began = now - timedelta(milliseconds=duration_ms)
        origin = _parse_time(session.obs_origin)
        if origin is not None:
            return abs((began - origin).total_seconds()) <= ASSOCIATION_TOLERANCE
        created = _parse_time(session.created)
        if created is None:
            return False
        return -1.0 <= (began - created).total_seconds() <= UNCONFIRMED_WINDOW

    def _mark(self, store: SessionStore, session: Session, state: str, note: str | None, **changes: object) -> None:
        try:
            store.update(session, state=state, note=note, **changes)
        except SessionError:
            _LOGGER.warning("A recording session file could not be updated.")

    def _file_confirmed(self, path: Path) -> bool:
        """The file exists with a non-zero size that stays the same between two checks (bounded wait)."""
        end = self._clock() + self._file_wait
        last = -1
        while True:
            try:
                size = path.stat().st_size if path.is_file() else -1
            except OSError:
                size = -1
            if size > 0 and size == last:
                return True
            if self._clock() >= end:
                return False
            last = size
            self._sleep(FILE_POLL_SECONDS)


def clean_note(note: str | None) -> str | None:
    """Remove control characters and collapse whitespace; an empty note is no note (FR-OBS-14)."""
    if note is None:
        return None
    cleaned = " ".join("".join(ch if ch.isprintable() else " " for ch in note).split())
    return cleaned or None


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _wall_now() -> datetime:
    return datetime.now().astimezone()


def _parse_time(value: str | None) -> datetime | None:
    """Parse a stored ISO 8601 time with a UTC offset; anything else is ``None``."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None
