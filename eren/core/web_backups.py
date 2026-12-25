"""Backups of KYRON Web that EREN's forgetting also reaches (M3).

``data\\forgotten.json`` lists what the user has forgotten: only a keyed checksum (HMAC) of each name, never the
name or the value. It is written **before** a fact is taken out of the memory. Every backup holds the list as it was
then, so what the present list has and the backup's own list has not must still be taken out of that backup.
That also works later, when a backup drive is connected again, and it leaves alone what the user told EREN
again after forgetting it.

The list has a record and a copy like EREN's memory (``shared.storage.safe_file``). A damaged list is kept in
``backups\\damaged`` and never used; its copy takes its place. If both are lost, forgetting goes on with a new list,
but nobody can tell any more what older backups should not hold. Then every fact in a backup that EREN does not
remember now is in **doubt**, and that is said until the backups hold none or the user has them cleaned.

Managed are only the backups that ``webui.maintenance`` made in the folders named in ``config\\backup.json``, and only
those that the key can authenticate. The key lies sealed in ``protection``, beside the runtime folder. Copies made by
hand or anywhere else are neither found nor changed. The checksum hides a name from a casual look; somebody who has
the list and guesses a name can confirm the guess.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from eren.core.web_purge import clean_memory
from eren.memory import user_memory
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.configuration.sealed import SealBroken, read_sealed, write_sealed
from shared.storage import backup
from shared.storage.safe_file import DAMAGED, ProtectedFile, write_safely

_FORMAT = "kyron-forgotten"
_MOST = 2000
_KEY_PURPOSE = "backup key"


class KeyMissing(RuntimeError):
    """The key for the backups is missing or damaged; the message is safe to show."""


@dataclass(frozen=True)
class Cleaned:
    """How forgetting went in the backups."""

    cleaned: int  # backups from which something was taken out now
    left: int  # backups, or whole backup folders, that may still hold it


@dataclass
class _Forgotten:
    """The content of the list."""

    salt: str = field(default_factory=lambda: secrets.token_hex(16))
    entries: dict[str, str] = field(default_factory=dict)  # checksum of the name: when
    waiting: bool = False  # a backup may still hold one of them
    begun: str | None = None  # noted, but nobody knows yet whether the memory was changed
    doubt: bool = False  # an earlier list was lost

    def written(self) -> bytes:
        data = {"format": _FORMAT, "format_version": 1, "salt": self.salt, "waiting": self.waiting,
                "begun": self.begun, "doubt": self.doubt, "forgotten": self.entries}
        return json.dumps(data, indent=1).encode("utf-8")


class ManagedBackups:
    """The backups of one runtime folder."""

    def __init__(self, paths: ExperimentalPaths) -> None:
        """Use ``paths``; nothing is read or written yet."""
        self._setting, self._memory_file = paths.backup_config, paths.memory
        self._key_file = paths.protection / "backup-key.sealed"
        self._file = ProtectedFile(paths.forgotten, paths.backups, valid=_is_list)
        self._memory, self._own = (backup.name_in(paths.runtime.parent, f) for f in (paths.memory, paths.forgotten))
        self._before: _Forgotten | None = None
        self.damage_kept = False  # a damaged list was found and set apart by this object

    # -- where they are, and the key -----------------------------------------------------------------------

    def folders(self) -> list[Path]:
        """Return the backup folders, the present one first.

        Raises:
            ValueError: If the setting is damaged.
            OSError: If it cannot be read.
        """
        if not self._setting.exists():
            return []
        data = json.loads(self._setting.read_bytes())
        folders = data.get("folders") if isinstance(data, dict) else None
        if not isinstance(folders, list) or not all(isinstance(f, str) and Path(f).is_absolute() for f in folders):
            raise ValueError("not a list of folders")
        return [Path(folder) for folder in folders]

    def use_folder(self, folder: Path) -> None:
        """Make ``folder`` the one for new backups; earlier ones stay managed. The very first one gets a new key.

        Raises:
            KeyMissing: If there may be backups already whose key is gone; a new key would make them worthless.
            ValueError, OSError: As in ``folders()``, or if the setting cannot be written.
        """
        before = self.folders()
        if not before and not self._key_file.exists() and not backup.find(folder):
            self._key_file.parent.mkdir(exist_ok=True)
            write_sealed(self._key_file, secrets.token_bytes(32), _KEY_PURPOSE)
        self.key()
        folders = [folder, *(other for other in before if other != folder)]
        write_safely(self._setting,
                     json.dumps({"folders": [str(f) for f in folders]}, indent=2).encode("utf-8"))

    def key(self) -> bytes:
        """Return the key that authenticates the backups.

        Raises:
            KeyMissing: If there is none that can be used. A new one is never made in silence.
        """
        try:
            key = read_sealed(self._key_file, _KEY_PURPOSE)
        except (OSError, SealBroken):
            key = b""
        if len(key) != 32:
            raise KeyMissing("The key for the backups is missing or damaged. Bring it back with your exported key: "
                             "backup import-key FILE.")
        return key

    def import_key(self, key: bytes) -> None:
        """Use an exported ``key``, if there is no good one; a damaged key file is kept under another name.

        Raises:
            ValueError: If there is a good key already.
            OSError: If it cannot be written.
        """
        try:
            self.key()
        except KeyMissing:
            pass
        else:
            raise ValueError("there is a good key")
        self._key_file.parent.mkdir(exist_ok=True)
        if self._key_file.exists():
            os.rename(self._key_file, _free(self._key_file.parent, "backup-key", ".damaged"))
        write_sealed(self._key_file, key, _KEY_PURPOSE)

    # -- the list ------------------------------------------------------------------------------------------

    def _load(self) -> _Forgotten:
        """Return the list; set damaged files apart first and go on with the copy or a new list.

        Raises:
            OSError: If a file cannot be read, set apart or written.
        """
        try:
            self._file.finish()
        except ValueError:
            self._set_apart(self._file.record)
        path, copy = self._file.path, self._file.copy
        if path.exists() and _is_list(path.read_bytes()):
            return _parsed(path.read_bytes())
        copied = copy.read_bytes() if copy.exists() else None
        if not path.exists() and copied is None:
            return _Forgotten()
        good = copied is not None and _is_list(copied)
        found = _parsed(copied) if good else _Forgotten(waiting=True, doubt=True)
        if path.exists():
            self._set_apart(path)
        if copied is not None and not good:
            self._set_apart(copy)
        self._save(found)
        return found

    def _set_apart(self, file: Path) -> None:
        """Keep a damaged file. It is copied first: a crash must not turn "damaged" into "there never was one"."""
        self.damage_kept = True
        folder = self._file.copy.parent / DAMAGED
        folder.mkdir(exist_ok=True)
        content = file.read_bytes()
        if not any(kept.read_bytes() == content for kept in folder.glob("forgotten-*") if kept.suffix != ".tmp"):
            write_safely(_free(folder, "forgotten", file.suffix), content)
        if file != self._file.path:  # the list itself is replaced by the next save
            file.unlink()

    def _save(self, state: _Forgotten) -> None:
        self._file.save(state.written())

    # -- forgetting ----------------------------------------------------------------------------------------

    def note(self, key: str) -> None:
        """Write down that ``key`` is being forgotten.

        Raises:
            OSError: If that fails; then nothing may be forgotten yet.
        """
        new = not self._file.path.exists() and not self._file.copy.exists()
        state = self._settled(self._load())
        self._before = None if new else _parsed(state.written())
        state.entries.pop(name := _checksum(state.salt, key), None)
        state.entries[name] = datetime.now(timezone.utc).isoformat()
        state.entries = dict(list(state.entries.items())[-_MOST:])
        state.waiting, state.begun = True, name
        self._save(state)

    def withdraw(self) -> None:
        """Take the last ``note()`` back, because the memory was not changed."""
        try:
            if self._before is not None:
                self._save(self._before)
            else:
                self._file.copy.unlink(missing_ok=True)
                self._file.path.unlink(missing_ok=True)
        except OSError:
            pass  # the next start sees that the memory still has it, and takes the note back

    def _settled(self, state: _Forgotten) -> _Forgotten:
        """Decide about a note whose program ended: if the memory still has the fact, nothing was forgotten."""
        if state.begun is not None:
            content = self._now()
            if not user_memory.is_store(content):
                return state  # judged when the memory can be read again
            if any(_checksum(state.salt, name) == state.begun for name in _names(content)):
                state.entries.pop(state.begun, None)
            state.begun = None
        return state

    def waiting(self) -> bool:
        """Whether a backup may still hold something forgotten, or a damaged list must be looked after."""
        try:
            state = self._load()
        except OSError:
            return True
        return state.waiting or state.doubt or state.begun is not None

    @property
    def in_doubt(self) -> bool:
        """Whether an earlier list was lost, so that older backups cannot be judged completely."""
        try:
            return self._load().doubt
        except OSError:
            return True

    def clean(self, key: str | None = None, *, unremembered: bool = False) -> Cleaned:
        """Take everything forgotten out of every managed backup, and look again whether it is gone.

        Args:
            key: The name forgotten just now, if any: with it, damaged files in a backup can be cleaned as well.
            unremembered: The user wants everything out that EREN does not remember now.
        """
        cleaned = left = 0
        try:
            state = self._load()
            if key is not None:
                state.begun = None  # the memory has been changed
            state = self._settled(state)
            remembered = self._remembered() if state.doubt or unremembered else None
            folders = self.folders()
        except (OSError, ValueError):
            return Cleaned(0, 1)
        if state.begun is None and not state.entries and not state.doubt and not unremembered:
            state.waiting = False
            return self._cleaned(state, 0, 0)
        for folder in folders:
            try:
                secret = self.key()
                backup.check_folder(folder)
                backup.remove_incomplete(folder)
                found = backup.find(folder)
            except (OSError, KeyMissing, backup.BackupError):
                left += 1  # the drive is not connected or locked, others can use it, or the key is gone
                continue
            for one in found:
                try:
                    backup.authenticate(one, secret)
                    did, sure = self._clean(one / "files", state, key, remembered, unremembered,
                                            lambda contents, one=one: backup.replace_files(one, contents, secret))
                    cleaned, left = cleaned + did, left + (not sure)
                except (OSError, ValueError, backup.BackupError):
                    left += 1
        state.waiting, state.doubt = bool(left), state.doubt and bool(left)
        return self._cleaned(state, cleaned, left)

    def _cleaned(self, state: _Forgotten, cleaned: int, left: int) -> Cleaned:
        try:
            if not self._file.path.exists() and not state.entries and not state.doubt:
                return Cleaned(cleaned, left)
            if self._file.path.read_bytes() != state.written():
                self._save(state)
        except OSError:
            pass  # it is tried again at the next start
        return Cleaned(cleaned, left)

    def clean_restored(self, folder: Path) -> bool:
        """Take everything forgotten since the backup out of a restored copy; return whether nothing is in doubt.

        Raises:
            OSError, ValueError: If that cannot be done or judged.
        """
        def write(contents: dict[str, bytes]) -> None:
            for name, content in contents.items():
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                write_safely(folder / name, content)
        state = self._settled(self._load())
        return self._clean(folder, state, None, self._remembered() if state.doubt else None, False, write)[1]

    def _remembered(self) -> set[str]:
        """Return the names that EREN has now.

        Raises:
            ValueError: If the memory is damaged, so that nobody can tell.
        """
        content = self._now()
        if not user_memory.is_store(content):
            raise ValueError("the memory is damaged")
        return set(_names(content))

    def _now(self) -> bytes:
        """Return EREN's memory; a missing file is an empty one."""
        return self._memory_file.read_bytes() if self._memory_file.exists() else user_memory.store_content([])

    def _clean(self, files: Path, state: _Forgotten, key: str | None, remembered: set[str] | None, all_others: bool,
               write: object) -> tuple[bool, bool]:
        """Clean one copy and check it.

        Returns whether something was taken out of its memory, and whether surely nothing forgotten is left.
        """
        memory, own = files / self._memory, files / self._own
        done = own.read_bytes() if own.exists() else b""
        listed = _parsed(done) if _is_list(done) else _Forgotten()
        gone = {name for name, moment in state.entries.items()
                if listed.salt != state.salt or listed.entries.get(name) != moment}
        before = memory.read_bytes() if memory.exists() else user_memory.store_content([])

        def others(content: bytes) -> set[str]:
            if remembered is None:
                return set()
            if not user_memory.is_store(content):
                raise ValueError("damaged, so nobody can tell")
            return set(_names(content)) - remembered

        if gone or all_others and others(before):
            after = _without(before, state.salt, gone, key, others(before) if all_others else set())
            contents = {self._own: _Forgotten(state.salt, state.entries).written()}
            if after != before:
                contents = {self._memory: after, **contents}
            write(contents)  # type: ignore[operator]
            now = memory.read_bytes() if memory.exists() else user_memory.store_content([])
            if _without(now, state.salt, gone, key, set()) != now:
                raise ValueError("it is still there")
            return after != before, not others(now)
        return False, not others(before)


def _without(content: bytes, salt: str, gone: set[str], key: str | None, others: set[str]) -> bytes:
    """Return a memory file's ``content`` without the names in ``gone`` (checksums) and ``others``.

    Raises:
        ValueError: If the content is damaged and only a checksum of the name is known.
    """
    if user_memory.is_store(content):
        names = [{"key": name} for name in _names(content) if name in others or _checksum(salt, name) in gone]
    elif key is not None and gone <= {_checksum(salt, key)}:
        names = [{"key": key}] if gone else []
    else:
        raise ValueError("damaged, so nobody can tell")
    if not names:
        return content
    cleaned = clean_memory(content, names)
    return user_memory.store_content([]) if cleaned is None else cleaned


def _names(content: bytes) -> list[str]:
    return [fact["key"] for fact in json.loads(content)["facts"]]


def _checksum(salt: str, key: str) -> str:
    return hmac.new(bytes.fromhex(salt), key.encode("utf-8"), hashlib.sha256).hexdigest()


def _is_list(content: bytes) -> bool:
    try:
        _parsed(content)
    except ValueError:
        return False
    return True


def _parsed(content: bytes) -> _Forgotten:
    """Return the list in ``content``, or raise ``ValueError``."""
    try:
        data = json.loads(content)
        state = _Forgotten(data["salt"], data["forgotten"], data["waiting"], data["begun"], data["doubt"])
        bytes.fromhex(state.salt)
        if (data["format"] != _FORMAT or data["format_version"] != 1 or not isinstance(state.entries, dict)
                or not all(isinstance(moment, str) for moment in state.entries.values())
                or not isinstance(state.waiting, bool) or not isinstance(state.doubt, bool)
                or not isinstance(state.begun, str | None)):
            raise ValueError("not a list")
        return state
    except (KeyError, TypeError, AttributeError, RecursionError) as error:
        raise ValueError("not a list of forgotten facts") from error


def _free(folder: Path, stem: str, suffix: str) -> Path:
    """Return an unused name in ``folder``."""
    begin, number = f"{stem}-{datetime.now():%Y%m%d-%H%M%S}", 1
    place = folder / f"{begin}{suffix}"
    while place.exists():
        number += 1
        place = folder / f"{begin}-{number}{suffix}"
    return place
