"""KYRON Web V1, M1 step 5: what the change record holds, what stays behind, and honest answers after failures."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

import pytest

from eren.core.web_purge import clean_memory
from eren.memory.commands import parse
from eren.memory.user_memory import MemoryAnswer, UserMemory, is_store
from shared.storage import safe_file
from shared.storage.safe_file import DAMAGED, NOT_RESTORED, ProtectedFile

SECRET = b"zebrafinch"
FACT = b'{"facts": [{"key": "hidden pet", "value": "zebrafinch"}]}'


class Store:
    """A memory with a copy and three old recovery files, all with the same invented fact."""

    def __init__(self, folder: Path) -> None:
        self.root, self.backups = folder, folder / "backups"
        for name in (DAMAGED, NOT_RESTORED):
            (self.backups / name).mkdir(parents=True)
        self.file = ProtectedFile(folder / "user_memory.json", self.backups, valid=is_store, clean=clean_memory)
        self.memory = UserMemory(self.file.path, protected=self.file)
        self.say("remember my hidden pet is zebrafinch")
        self.say("remember my other word is kept")
        content = self.file.path.read_bytes()
        (self.backups / DAMAGED / "user_memory-1.json").write_bytes(content[:-9])
        (self.backups / DAMAGED / "user_memory-2.json").write_bytes(b"\xff" + content)
        (self.backups / NOT_RESTORED / "user_memory-3.json").write_bytes(content)

    def say(self, text: str) -> MemoryAnswer:
        command = parse(text)
        assert command is not None
        return self.memory.execute(command)

    def holding(self, text: bytes = SECRET) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*")
                      if p.is_file() and text in p.read_bytes())


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path)


# -- the record ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["forget my hidden pet", "remember my hidden pet is goldfish"])
def test_no_record_or_temporary_file_ever_holds_what_is_forgotten(store, monkeypatch, text):
    written: list[tuple[str, bytes]] = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda source, target: (
        written.append((Path(source).name, Path(source).read_bytes())), real(source, target)))
    store.say(text)
    assert len(written) == 6 and written[0][0] == "user_memory.unfinished.tmp"
    for name, content in written:
        assert SECRET not in content and b"zebr" not in content, name
        assert text.startswith("remember") or b"hidden" not in content, name
    assert store.holding() == [] and not store.file.record.exists() and not list(store.root.rglob("*.tmp"))


def test_a_file_in_use_leaves_a_record_without_the_forgotten_text(store):
    with (store.backups / DAMAGED / "user_memory-1.json").open("rb"):
        answer = store.say("forget my hidden pet")
    assert "still holds it" in answer.message
    assert store.holding() == ["backups/damaged/user_memory-1.json"] and store.file.record.exists()
    assert store.file.finish() == "cleaned" and store.holding() == [] and not store.file.record.exists()


def test_a_record_cannot_make_kyron_write_or_delete_elsewhere(store):
    outside = store.root / "outside.txt"
    outside.write_text("invented")
    for name in ("../outside.txt", "damaged/../../outside.txt", str(outside), "damaged\\..\\..\\outside.txt", "other/x"):
        store.file.record.write_text(json.dumps({"files": {name: None}}))
        with pytest.raises(ValueError):
            store.file.finish()
    assert outside.read_text() == "invented"


# -- what an earlier crash left ------------------------------------------------------------------------

LEFTOVERS = ["user_memory.json.tmp", "user_memory.tmp", "backups/user_memory.json.tmp", "backups/user_memory.unfinished.tmp",
             "backups/damaged/user_memory-1.json.tmp", "backups/damaged/user_memory-9.json.tmp"]


@pytest.mark.parametrize("name", LEFTOVERS)
@pytest.mark.parametrize("content", [FACT, FACT[:50], b""], ids=["whole", "half written", "empty"])
@pytest.mark.parametrize("known", [True, False])
def test_a_temporary_file_of_an_earlier_crash_does_not_survive_a_forget(store, name, content, known):
    if not known:
        store.say("forget my hidden pet")
    (store.root / name).write_bytes(content)
    answer = store.say("forget my hidden pet")
    assert "in use" not in answer.message
    assert store.holding() == [] and store.holding(b"hidden") == [] and not (store.root / name).exists()
    assert not store.file.record.exists()


@pytest.mark.parametrize("name", LEFTOVERS)
def test_a_start_removes_temporary_files(store, name):
    (store.root / name).write_bytes(FACT)
    before = store.file.path.read_bytes()
    assert store.file.finish() is None and not (store.root / name).exists() and store.file.path.read_bytes() == before


def test_a_file_moved_aside_by_the_store_itself_is_purged_too(store):
    aside = store.root / "user_memory.corrupt"
    aside.write_bytes(store.file.path.read_bytes())
    store.say("forget my hidden pet")
    assert store.holding() == [] and b'"kept"' in aside.read_bytes()


# -- failures at every step ----------------------------------------------------------------------------


def failing(monkeypatch: pytest.MonkeyPatch, step: int, lasting: bool, error: OSError) -> Callable[[], int]:
    """Make the disk step number ``step`` fail, and with ``lasting`` every later one."""
    count = 0

    def watch(name: str) -> None:
        real = getattr(os, name)

        def call(*args: object, **kwargs: object) -> object:
            nonlocal count
            count += 1
            if count == step or lasting and count > step:
                raise error
            return real(*args, **kwargs)
        monkeypatch.setattr(os, name, call)
    for name in ("replace", "unlink", "fsync"):
        watch(name)
    return lambda: count


@pytest.mark.parametrize("lasting", [False, True])
@pytest.mark.parametrize("error", [PermissionError(13, "invented"), OSError(28, "invented: disk full")])
def test_after_a_failure_at_any_step_the_answer_is_true_and_the_next_start_finishes(tmp_path, monkeypatch, lasting, error):
    for step in range(1, 40):
        store = Store(tmp_path / f"{step}")
        with monkeypatch.context() as patch:
            count = failing(patch, step, lasting, error)
            message = store.say("forget my hidden pet").message
        if count() < step:
            assert step > 10
            return
        assert SECRET not in (store.file.record.read_bytes() if store.file.record.exists() else b""), step
        now = store.holding()
        store.file.finish()
        later = store.holding()
        assert not list(store.root.rglob("*.tmp"))
        if "nothing was changed" in message:
            assert "user_memory.json" in now and "user_memory.json" in later, (step, message)
        elif "next start" in message or "still holds it" in message:
            assert later == [], (step, message)
        else:
            assert "I've forgotten" in message and now == later == [], (step, message)
        assert is_store(store.file.path.read_bytes()) and store.holding(b'"kept"')
    raise AssertionError("the operation never ended")


def test_a_recorded_change_is_finished_before_the_next_command(store, monkeypatch):
    """Otherwise the next save would start from the old facts and bring the forgotten one back."""
    replace, unlink = os.replace, os.unlink

    def refuse(real: Callable[..., None], refused: Path) -> Callable[..., None]:
        def call(*paths: object, **kwargs: object) -> None:
            if Path(str(paths[-1])) == refused:
                raise PermissionError(13, "invented")
            real(*paths, **kwargs)
        return call
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", refuse(replace, store.file.path))
        patch.setattr(os, "unlink", refuse(unlink, store.file.record))
        assert "next start" in store.say("forget my hidden pet").message
    assert "remember your late word" in store.say("remember my late word is new").message
    assert store.holding() == [] and store.holding(b'"late word"') == ["backups/user_memory.json", "user_memory.json"]


# -- Windows -------------------------------------------------------------------------------------------


def test_every_content_is_flushed_before_it_replaces_a_file(store, monkeypatch):
    order: list[str] = []
    flush, replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda number: (order.append("flush"), flush(number)))
    monkeypatch.setattr(os, "replace", lambda source, target: (order.append("replace"), replace(source, target)))
    store.say("forget my hidden pet")
    assert order == ["flush", "replace"] * 6


@pytest.mark.parametrize("obstacle", ["open", "read-only", "folder"])
def test_a_replacement_that_windows_refuses_leaves_the_old_file_whole(tmp_path, obstacle):
    path = tmp_path / "file.json"
    if obstacle == "folder":
        path.mkdir()
    else:
        path.write_bytes(b"old")
    if obstacle == "read-only":
        path.chmod(0o444)
    handle = path.open("rb") if obstacle == "open" else None
    try:
        with pytest.raises(OSError):
            safe_file.write_safely(path, b"new")
    finally:
        if handle is not None:
            handle.close()
        path.chmod(0o666)
    assert path.is_dir() if obstacle == "folder" else path.read_bytes() == b"old"
    assert not list(tmp_path.glob("*.tmp"))
