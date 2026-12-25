"""``python -m webui.maintenance``: bring EREN's memory back, and make, check and restore backups (M3).

It works only while KYRON Web is stopped, after the same checks as a start, and never shows what EREN remembers.

  memory list                    the dated versions of the memory
  memory restore                 bring back facts that disappeared, and keep the present ones
  memory restore VERSION         use one version; the present memory is kept as a version first
  memory accept                  keep the memory as it is now, although facts disappeared
  folders show                   whether the data folders are the accepted ones, and what they hold; changes nothing
  folders accept                 accept the present data folders: before the first start, or after you replaced them
  backup folder FOLDER           where backups go from now on; a new folder is made for you alone
  backup create                  make a backup and compare it
  backup list                    every backup, compared with its list
  backup restore BACKUP FOLDER   copy a backup to a new folder; it never writes over anything
  backup clean                   take forgotten facts out of backups that could not be reached before
  backup clean unremembered      take everything out of the backups that EREN does not remember now
  backup export-key FILE         write the key for the backups to a file; keep it safe and away from the backups
  backup import-key FILE         bring the key back, for example on a new computer

Exit codes: 0 done, 1 not done, 2 wrong command or access refused, 3 KYRON Web is running.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from eren.core.web_backups import KeyMissing, ManagedBackups
from eren.core.web_data import EMPTY_MEMORY, facts_in, merge_memory, protected_files
from shared.configuration import experimental_paths
from shared.configuration.experimental_paths import LOCK_NAME, ExperimentalPaths, start_paths
from shared.configuration.folder_permissions import compare_folders, make_private_folder, remember_folders
from shared.configuration.original_guard import PathIsolationError
from shared.storage import backup
from shared.storage.safe_file import DAMAGED, ProtectedFile
from webui import startup
from webui.instance_lock import InstanceLock
from webui.recovery import set_aside

DONE, NOT_DONE, REFUSED, RUNNING = 0, 1, 2, 3
LEFT_OUT = frozenset({"app/.venv",  # it can be made again from requirements.txt
                      "protection"})  # the key must never lie beside the backups
LEFT_OUT_OF_RUNTIME = ("locks", "logs", "cache", "backups")
LEFT_OUT_ANYWHERE = frozenset({"__pycache__", ".pytest_cache"})


class _Problem(Exception):
    """Why something was not done; the message is safe to show."""


def main(arguments: Sequence[str] | None = None) -> int:
    """Carry out one command and return the exit code."""
    parser = argparse.ArgumentParser(prog="python -m webui.maintenance", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("area", choices=("memory", "folders", "backup"))
    parser.add_argument("action")
    parser.add_argument("names", nargs="*")
    try:
        given = parser.parse_args(arguments)
    except SystemExit as end:
        return int(end.code or 0)
    command = _COMMANDS.get((given.area, given.action, len(given.names)))
    if command is None:
        print("This command does not exist. See --help.", file=sys.stderr)
        return REFUSED
    try:
        if command is _show_folders:
            _show_folders()
            return DONE
        with _data(new_folders=given.area == "folders") as paths:
            command(paths, *given.names)
            return DONE
    except startup.StartupError as error:
        print(error, file=sys.stderr)
        return RUNNING if error.code is startup.ExitCode.ALREADY_RUNNING else REFUSED
    except PathIsolationError as error:
        print(f"Refused. {error}", file=sys.stderr)
        return REFUSED
    except (_Problem, KeyMissing, backup.BackupError) as error:
        print(f"Not done. {error}", file=sys.stderr)
    except (OSError, ValueError) as error:  # its own words may hold a path or a fact
        print(f"Not done ({type(error).__name__}). Close other programs that use KYRON Web's files and try again.",
              file=sys.stderr)
    return NOT_DONE


@contextmanager
def _data(*, new_folders: bool) -> Iterator[ExperimentalPaths]:
    """Give the checked and held paths while no KYRON Web runs."""
    startup.check_location()
    startup.install_original_guard()
    runtime = experimental_paths.RUNTIME_ROOT
    if new_folders:
        startup.check_program()
        startup.check_data(runtime, known=False)
    else:
        startup.check_access()
    if not runtime.exists() and not new_folders:
        raise _Problem("KYRON Web has no data yet. Start it once first.")
    paths = start_paths()
    lock = InstanceLock(paths.locks / LOCK_NAME)
    try:
        if not lock.acquire():
            raise startup.StartupError("taking the lock", startup.ExitCode.ALREADY_RUNNING,
                                       "KYRON Web is running. Stop it first.")
        paths.verify()
        startup.check_data(paths.runtime, known=not new_folders)
        yield paths
    finally:
        paths.release()
        lock.release()


# -- memory --------------------------------------------------------------------------------------------


def _memory(paths: ExperimentalPaths) -> ProtectedFile:
    """Return the memory file after a change that was interrupted has been completed."""
    file = protected_files(paths)["memory"]
    if file.finish() == "in use":
        raise _Problem("A recovery file is in use by another program. Close it and try again.")
    return file


def _list_versions(paths: ExperimentalPaths) -> None:
    file = _memory(paths)
    for name, one in (("now", file.path), ("last copy", file.copy), *((v.name, v) for v in file.versions())):
        count = facts_in(one.read_bytes()) if one.exists() else None
        if one.exists() or name == "now":
            print(f"  {name:<36} " + ("missing" if not one.exists() else "damaged" if count is None else
                                      f"{count} fact{'' if count == 1 else 's'}"))


def _restore_lost(paths: ExperimentalPaths) -> None:
    file = _memory(paths)
    copy = file.copy.read_bytes() if file.copy.exists() else None
    earlier = [state for state in (file.newest_version(), copy) if state is not None and facts_in(state) is not None]
    if not earlier:
        raise _Problem("There is no good last copy. Choose a version: memory list, then memory restore VERSION.")
    now = file.path.read_bytes() if file.path.exists() else None
    if now is not None and facts_in(now) is None:
        raise _Problem("The memory file is damaged. Start KYRON Web: it restores the last good copy itself.")
    try:
        content = now if now is not None else earlier[0]
        for state in earlier:  # the copy last: it is the newest state if it was not lost as well
            content = merge_memory(state, content)
    except ValueError:
        raise _Problem("Both together would be too many facts. Choose a version instead.") from None
    _use(file, content, now, copy)


def _restore_version(paths: ExperimentalPaths, name: str) -> None:
    file = _memory(paths)
    chosen = next((version for version in file.versions() if version.name == name), None)
    if chosen is None:
        raise _Problem("There is no version with this name. See: memory list.")
    content = chosen.read_bytes()
    if not facts_in(content):
        raise _Problem("This version is damaged.")
    now = file.path.read_bytes() if file.path.exists() else None
    if now is not None and facts_in(now) is None:
        set_aside(file.path, file.copy.parent / DAMAGED)
    copy = file.copy.read_bytes() if file.copy.exists() else None
    _use(file, content, now, copy)


def _accept(paths: ExperimentalPaths) -> None:
    file = _memory(paths)
    if not file.path.exists() and file.copy.exists():
        raise _Problem("The memory file is missing. Start KYRON Web: it handles this itself.")
    now = file.path.read_bytes() if file.path.exists() else EMPTY_MEMORY
    if facts_in(now) is None:
        raise _Problem("The memory file is damaged. Start KYRON Web: it handles this itself.")
    _use(file, now, file.newest_version(), file.copy.read_bytes() if file.copy.exists() else None)


def _use(file: ProtectedFile, content: bytes, *earlier: bytes | None) -> None:
    """Keep the ``earlier`` states as versions, and only then make ``content`` the memory and its copy."""
    for state in earlier:
        if state is not None and state != content:
            file.keep_version(state)
    file.save(content)
    if file.path.read_bytes() != content:
        raise _Problem("The memory file could not be saved.")
    file.accept()  # last: whoever is interrupted before this is asked again
    count = facts_in(content)
    print(f"Done. EREN now remembers {count} fact{'' if count == 1 else 's'}. Earlier states: memory list.")


def _show_folders() -> None:
    """Say whether the data folders are the accepted ones and what is in them. Nothing is made, changed or repaired."""
    startup.check_location()
    startup.install_original_guard()
    paths = ExperimentalPaths(experimental_paths.RUNTIME_ROOT)
    try:
        for name, state in compare_folders(paths.runtime).items():
            print(f"  {name or 'runtime':<10} {state}")
    except PathIsolationError as error:
        print(f"  {error}")
    file = protected_files(paths)["memory"]
    newest = next(iter(file.versions()), None)
    for name, one in (("memory", file.path), ("last copy", file.copy), ("newest version", newest)):
        count = facts_in(one.read_bytes()) if one is not None and one.exists() else 0
        words = "missing" if one is None or not one.exists() else "damaged" if count is None else (
            f"{count} fact{'' if count == 1 else 's'}, last changed {datetime.fromtimestamp(one.stat().st_mtime):%Y-%m-%d %H:%M}")
        print(f"  {name:<15} {words}")
    print("Nothing was changed. If these are the right folders: folders accept.")


def _accept_folders(paths: ExperimentalPaths) -> None:
    remember_folders(paths.runtime)
    print("Done. KYRON Web uses the present data folders from now on.")


# -- backups -------------------------------------------------------------------------------------------


def _use_backup_folder(paths: ExperimentalPaths, name: str) -> None:
    folder = Path(name)
    if not folder.is_absolute() or not (folder.is_dir() or folder.parent.is_dir() and not folder.exists()):
        raise _Problem("Give the full path of a folder. It may be new, but the folder above it must exist.")
    folder = folder.resolve()
    home = paths.runtime.parent
    if folder.is_relative_to(home) or home.is_relative_to(folder):
        raise _Problem("The backup folder must be outside KYRON Web's own folder.")
    if not folder.exists():
        make_private_folder(folder)
    try:
        backup.check_folder(folder)
    except backup.BackupError as error:
        raise _Problem(f"{error} Name a new folder below it instead: KYRON Web makes it for you alone.") from None
    ManagedBackups(paths).use_folder(folder)
    print("Done. New backups go there. Backups in earlier folders are still cleaned when EREN forgets something.\n"
          "Backups can be restored only with their key. If you have not done it yet, keep a copy of it in a safe place that "
          "is not this computer: backup export-key FILE.")


def _create_backup(paths: ExperimentalPaths) -> None:
    backups = ManagedBackups(paths)
    folders = backups.folders()
    if not folders:
        raise _Problem("Choose a backup folder first: backup folder FOLDER.")
    _memory(paths)
    if backups.waiting():
        backups.clean()
    made = backup.create(paths.runtime.parent, folders[0], left_out(paths), backups.key())
    print(f"Done. {made.name} was made and compared. It is not encrypted by KYRON Web.")


def left_out(paths: ExperimentalPaths):  # noqa: ANN201 - a function from a path to a yes or no
    """Return what a backup leaves out: what can be made again, and what must not live on in it."""
    fixed = LEFT_OUT | {f"{paths.runtime.name}/{name}" for name in LEFT_OUT_OF_RUNTIME}
    return lambda name: name in fixed or name.rsplit("/", 1)[-1] in LEFT_OUT_ANYWHERE


def _every_backup(paths: ExperimentalPaths) -> list[Path]:
    found = []
    for folder in ManagedBackups(paths).folders():
        try:
            found += backup.find(folder)
        except OSError:
            print("  A backup folder cannot be reached now.")
    return found


def _list_backups(paths: ExperimentalPaths) -> None:
    bad, key = 0, ManagedBackups(paths).key()
    for one in _every_backup(paths):
        problems = backup.verify(one, key)
        bad += bool(problems)
        print(f"  {one.name}  " + (f"DAMAGED OR NOT AUTHENTIC: {'; '.join(problems[:3])}" if problems else
                                    f"good, made {backup.authenticate(one, key)[:16].replace('T', ' ')}"))
    if bad:
        raise _Problem(f"Backups that must not be used: {bad}.")


def _restore_backup(paths: ExperimentalPaths, name: str, target: str) -> None:
    chosen = next((one for one in _every_backup(paths) if one.name == name), None)
    if chosen is None:
        raise _Problem("There is no backup with this name. See: backup list.")
    folder = Path(target)
    if not folder.is_absolute() or folder.resolve().is_relative_to(paths.runtime.parent):
        raise _Problem("Give the full path of a new folder outside KYRON Web's own folder.")
    backups, sure = ManagedBackups(paths), []
    backup.restore(chosen, folder, backups.key(), lambda place: sure.append(backups.clean_restored(place)))
    print("Done. The restored copy was compared, and facts forgotten since then were taken out of it."
          + ("" if all(sure) else " It may still hold facts that you forgot before the list of them was damaged."))


def _clean_backups(paths: ExperimentalPaths, which: str = "") -> None:
    if which not in ("", "unremembered"):
        raise _Problem("This command does not exist. See --help.")
    done = ManagedBackups(paths).clean(unremembered=bool(which))
    if done.left:
        raise _Problem("A backup may still hold forgotten facts, because it cannot be reached, trusted or judged now.")
    print("Done. No managed backup holds a forgotten fact.")


def _export_key(paths: ExperimentalPaths, name: str) -> None:
    file, backups = Path(name), ManagedBackups(paths)
    if not file.is_absolute() or not file.parent.is_dir() or file.exists():
        raise _Problem("Give the full path of a new file.")
    if any(file.resolve().is_relative_to(place) for place in (paths.runtime.parent, *backups.folders())):
        raise _Problem("Choose a place outside KYRON Web and outside the backups. Together with a backup the key is no protection.")
    key = backups.key().hex()
    with open(file, "x", encoding="utf-8") as writing:
        writing.write(f"KYRON Web backup key\n{key}\n{_check(key)}\nWhoever has this can make backups that KYRON Web "
                      "believes. Keep it safe, and away from the backups.\n")
        writing.flush()
        os.fsync(writing.fileno())
    print("Done. The file holds the key in readable form. Keep it in a safe place, for example a password manager.")


def _import_key(paths: ExperimentalPaths, name: str) -> None:
    lines = Path(name).read_text("utf-8").splitlines()
    if len(lines) < 3 or lines[0] != "KYRON Web backup key" or lines[2] != _check(lines[1]):
        raise _Problem("This is not an exported key, or it is damaged.")
    try:
        ManagedBackups(paths).import_key(bytes.fromhex(lines[1]))
    except ValueError:
        raise _Problem("There is a good key already. Nothing was changed.") from None
    print("Done. Backups made with this key can be used again.")


def _check(key: str) -> str:
    return "check " + hashlib.sha256(b"KYRON Web backup key" + key.encode()).hexdigest()[:8]


_COMMANDS = {
    ("memory", "list", 0): _list_versions, ("memory", "restore", 0): _restore_lost,
    ("memory", "restore", 1): _restore_version, ("memory", "accept", 0): _accept,
    ("folders", "show", 0): _show_folders, ("folders", "accept", 0): _accept_folders,
    ("backup", "folder", 1): _use_backup_folder, ("backup", "create", 0): _create_backup,
    ("backup", "list", 0): _list_backups, ("backup", "restore", 2): _restore_backup,
    ("backup", "clean", 0): _clean_backups, ("backup", "clean", 1): _clean_backups,
    ("backup", "export-key", 1): _export_key, ("backup", "import-key", 1): _import_key,
}


if __name__ == "__main__":
    sys.exit(main())
