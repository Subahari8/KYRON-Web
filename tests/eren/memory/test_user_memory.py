"""MM-004 User Memory store (FR-MM-10 to FR-MM-19; AA-M2, AA-M4): T-08 to T-17."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from eren.memory import user_memory as module
from eren.memory.commands import parse
from eren.memory.user_memory import MAX_FACTS, AnswerStatus, Fact, MemoryAnswer, UserMemory, default_store_path


def run(memory: UserMemory, text: str) -> MemoryAnswer:
    command = parse(text)
    assert command is not None, text
    return memory.execute(command)


def write_store(path: Path, facts: list[tuple[str, str]], **root: object) -> bytes:
    data: dict[str, object] = {"format": "kyron-user-memory", "format_version": 1,
                               "facts": [{"key": k, "value": v} for k, v in facts]}
    data.update(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data).encode("utf-8")
    path.write_bytes(content)
    return content


@pytest.fixture
def memory(tmp_path: Path) -> UserMemory:
    return UserMemory(tmp_path / "memory" / "user_memory.json")


def test_default_location_is_the_per_user_folder(isolated_local_app_data: Path) -> None:
    assert default_store_path() == isolated_local_app_data / "KYRON" / "memory" / "user_memory.json"


# -- T-08 remember ------------------------------------------------------------------------------


def test_t08_remember_creates_the_exact_file_structure(memory: UserMemory) -> None:
    answer = run(memory, "remember my favourite colour is Black")
    assert answer == MemoryAnswer(AnswerStatus.COMPLETED, "saved", "I'll remember your favourite colour.")
    raw = memory.path.read_bytes()
    assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf") and raw.endswith(b"\n")
    assert json.loads(raw) == {"format": "kyron-user-memory", "format_version": 1,
                               "facts": [{"key": "favourite colour", "value": "Black"}]}
    assert not memory.temporary_path.exists()


def test_t08_update_keeps_the_place_and_non_ascii_is_kept(memory: UserMemory) -> None:
    run(memory, "remember my a is 1")
    run(memory, "remember my b is 2")
    answer = run(memory, "remember my a is ünïcode ✓")
    assert answer == MemoryAnswer(AnswerStatus.COMPLETED, "updated", "I've updated your a.")
    assert memory.facts() == [Fact("a", "ünïcode ✓"), Fact("b", "2")]
    assert "ünïcode ✓" in memory.path.read_text(encoding="utf-8")


def test_t08_first_is_splits_key_and_value(memory: UserMemory) -> None:
    run(memory, "remember my answer is yes is final")
    assert memory.facts() == [Fact("answer", "yes is final")]


@pytest.mark.parametrize("text", ["remember my " + "k" * 81 + " is v", "remember my k is " + "v" * 501])
def test_t08_bounds_are_refused_without_writing(memory: UserMemory, text: str) -> None:
    answer = run(memory, text)
    assert (answer.status, answer.reason) == (AnswerStatus.UNSUPPORTED, "too_long")
    assert answer.message == "That fact is too long to remember (key up to 80 characters, value up to 500)."
    assert not memory.path.exists()


def test_t08_bounds_at_the_limit_are_accepted(memory: UserMemory) -> None:
    assert run(memory, "remember my " + "k" * 80 + " is " + "v" * 500).reason == "saved"


def test_t08_full_store_refuses_a_new_fact_and_writes_nothing(memory: UserMemory) -> None:
    before = write_store(memory.path, [(f"k{i}", "v") for i in range(MAX_FACTS)])
    answer = run(memory, "remember my one more is v")
    assert answer == MemoryAnswer(AnswerStatus.UNSUPPORTED, "full", "EREN's memory is full (200 facts). Forget one first.")
    assert memory.path.read_bytes() == before
    assert run(memory, "remember my k0 is new").reason == "updated"  # updating still works when full


# -- T-09 to T-12 recall and forget ------------------------------------------------------------


def test_t09_exact_recall(memory: UserMemory) -> None:
    run(memory, "remember my favourite colour is black")
    assert run(memory, "what is my favourite colour") == MemoryAnswer(
        AnswerStatus.COMPLETED, "recalled", "Your favourite colour is black.")


def test_t09_single_partial_match_names_the_stored_key(memory: UserMemory) -> None:
    run(memory, "remember my favourite colour is black")
    assert run(memory, "what's my colour").message == "Your favourite colour is black."
    assert run(memory, "what is my favourite colour of all time").message == "Your favourite colour is black."


def test_t09_partial_match_is_word_based(memory: UserMemory) -> None:
    run(memory, "remember my page number is 12")
    assert run(memory, "what is my age").reason == "not_found"  # "age" is not the word "page"


def test_t10_forget_removes_exactly_one_fact(memory: UserMemory) -> None:
    for text in ("remember my a is 1", "remember my b is 2", "remember my c is 3"):
        run(memory, text)
    assert run(memory, "forget my b") == MemoryAnswer(AnswerStatus.COMPLETED, "forgotten", "I've forgotten your b.")
    assert memory.facts() == [Fact("a", "1"), Fact("c", "3")]


def test_t10_partial_key_does_not_forget(memory: UserMemory) -> None:
    run(memory, "remember my favourite colour is black")
    before = memory.path.read_bytes()
    assert run(memory, "forget my colour") == MemoryAnswer(AnswerStatus.COMPLETED, "not_found", "I don't remember your colour.")
    assert memory.path.read_bytes() == before


def test_t11_several_matches_in_saving_order_at_most_five(memory: UserMemory) -> None:
    for i in range(7):
        run(memory, f"remember my car {i} is v{i}")
    answer = run(memory, "what is my car")
    assert answer.reason == "recalled_several"
    assert answer.message == ("Your car 0 is v0; your car 1 is v1; your car 2 is v2; your car 3 is v3; "
                              "your car 4 is v4; …and 2 more.")
    run(memory, "forget my car 5")
    run(memory, "forget my car 6")
    run(memory, "forget my car 4")
    assert run(memory, "what is my car").message == ("Your car 0 is v0; your car 1 is v1; your car 2 is v2; "
                                                      "your car 3 is v3.")


def test_t11_two_shared_words_match(memory: UserMemory) -> None:
    run(memory, "remember my brother home town is Leeds")
    assert run(memory, "what is my home town now").message == "Your brother home town is Leeds."


def test_t12_no_match_writes_nothing(memory: UserMemory) -> None:
    assert run(memory, "what is my ip address") == MemoryAnswer(
        AnswerStatus.COMPLETED, "not_found", "I don't remember your ip address.")
    assert not memory.path.exists() and not memory.path.parent.exists()


def test_list_order_cap_and_empty(memory: UserMemory) -> None:
    assert run(memory, "what do you remember") == MemoryAnswer(AnswerStatus.COMPLETED, "empty", "I don't remember anything yet.")
    run(memory, "remember my a is 1")
    run(memory, "remember my b is 2")
    assert run(memory, "what do you remember").message == "I remember: a is 1; b is 2."
    for i in range(10):
        run(memory, f"remember my k{i} is {i}")
    message = run(memory, "what do you remember about me").message
    assert message.startswith("I remember: a is 1; b is 2; k0 is 0;") and message.endswith("k7 is 7; …and 2 more.")


# -- T-13 to T-15 unusable store: never changed ------------------------------------------------

ALL = ("remember my a is 1", "what is my a", "forget my a", "what do you remember")


def _assert_unchanged_for_all_commands(memory: UserMemory, before: bytes, reason: str, message: str) -> None:
    for text in ALL:
        answer = run(memory, text)
        assert (answer.status, answer.reason, answer.message) == (AnswerStatus.UNSUPPORTED, reason, message), text
        assert memory.path.read_bytes() == before
        assert not memory.temporary_path.exists()


UNREADABLE = "EREN's memory file could not be read, so nothing was changed."


@pytest.mark.parametrize("content", [b"not json {", b"\xff\xfe\x00bad", b"\xef\xbb\xbf{}", b""])
def test_t13_unreadable_json(memory: UserMemory, content: bytes) -> None:
    memory.path.parent.mkdir(parents=True)
    memory.path.write_bytes(content)
    _assert_unchanged_for_all_commands(memory, content, "store_unreadable", UNREADABLE)


def test_t13_a_folder_at_the_path_is_a_read_failure(memory: UserMemory) -> None:
    memory.path.mkdir(parents=True)
    for text in ALL:
        assert run(memory, text).reason == "store_unreadable"
    assert memory.path.is_dir() and not memory.temporary_path.exists()


@pytest.mark.parametrize("version", [2, 0, -1])
def test_t14_unsupported_version(memory: UserMemory, version: int) -> None:
    before = write_store(memory.path, [("a", "1")], format_version=version)
    _assert_unchanged_for_all_commands(memory, before, "store_unsupported_version",
                                       "EREN's memory file has an unsupported version, so nothing was changed.")


@pytest.mark.parametrize("root", [
    [], "text", {"format": "kyron-user-memory", "format_version": 1},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [], "extra": 1},
    {"format": "other", "format_version": 1, "facts": []},
    {"format": "kyron-user-memory", "format_version": True, "facts": []},
    {"format": "kyron-user-memory", "format_version": "1", "facts": []},
    {"format": "kyron-user-memory", "format_version": 1, "facts": {}},
    {"format": "kyron-user-memory", "format_version": 1, "facts": ["a"]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a", "value": "1", "note": ""}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": 1, "value": "1"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "A", "value": "1"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a  b", "value": "1"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "", "value": "1"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a", "value": " "}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a", "value": "v" * 501}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": "a", "value": "1"}, {"key": "a", "value": "2"}]},
    {"format": "kyron-user-memory", "format_version": 1, "facts": [{"key": f"k{i}", "value": "v"} for i in range(201)]},
])
def test_t15_invalid_root_or_facts(memory: UserMemory, root: object) -> None:
    memory.path.parent.mkdir(parents=True)
    before = json.dumps(root).encode("utf-8")
    memory.path.write_bytes(before)
    _assert_unchanged_for_all_commands(memory, before, "store_unreadable", UNREADABLE)


def test_a_leftover_temporary_file_is_ignored_and_replaced(memory: UserMemory) -> None:
    memory.path.parent.mkdir(parents=True)
    memory.temporary_path.write_bytes(b"garbage from a crash")
    assert run(memory, "what do you remember").reason == "empty"
    run(memory, "remember my a is 1")
    assert memory.facts() == [Fact("a", "1")] and not memory.temporary_path.exists()


# -- T-16, T-17 save failures: the existing file is never changed -----------------------------

SAVE_FAILED = "EREN could not save its memory file, so nothing was changed."


def test_t16_temporary_write_failure(memory: UserMemory, monkeypatch: pytest.MonkeyPatch) -> None:
    before = write_store(memory.path, [("a", "1")])

    def failing_open(*args: object, **kwargs: object) -> object:
        raise PermissionError("denied")

    monkeypatch.setattr(module, "open", failing_open, raising=False)
    answer = run(memory, "remember my b is 2")
    assert answer == MemoryAnswer(AnswerStatus.ERROR, "save_failed", SAVE_FAILED, "PermissionError")
    assert memory.path.read_bytes() == before and not memory.temporary_path.exists()


def test_t16_sync_failure_after_a_partial_write_removes_the_temporary_file(memory: UserMemory,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    before = write_store(memory.path, [("a", "1")])

    def failing_fsync(fd: int) -> None:
        raise OSError("disk")

    monkeypatch.setattr(module.os, "fsync", failing_fsync)
    assert run(memory, "forget my a").reason == "save_failed"
    assert memory.path.read_bytes() == before and not memory.temporary_path.exists()


def test_t16_folder_creation_failure(tmp_path: Path) -> None:
    (tmp_path / "memory").write_bytes(b"a file where the folder should be")
    memory = UserMemory(tmp_path / "memory" / "user_memory.json")
    answer = run(memory, "remember my a is 1")
    assert (answer.status, answer.reason, answer.message) == (AnswerStatus.ERROR, "save_failed", SAVE_FAILED)
    assert (tmp_path / "memory").read_bytes() == b"a file where the folder should be"


def test_t17_atomic_replacement_failure(memory: UserMemory, monkeypatch: pytest.MonkeyPatch) -> None:
    before = write_store(memory.path, [("a", "1")])

    def failing_replace(source: object, target: object) -> None:
        raise PermissionError("locked by another program")

    monkeypatch.setattr(module.os, "replace", failing_replace)
    for text in ("remember my b is 2", "remember my a is 9", "forget my a"):
        answer = run(memory, text)
        assert answer == MemoryAnswer(AnswerStatus.ERROR, "save_failed", SAVE_FAILED, "PermissionError"), text
        assert memory.path.read_bytes() == before and not memory.temporary_path.exists()


def test_reads_never_write(memory: UserMemory, monkeypatch: pytest.MonkeyPatch) -> None:
    write_store(memory.path, [("a", "1")])
    stat = os.stat(memory.path)

    def no_replace(source: object, target: object) -> None:
        raise AssertionError("a read wrote the store")

    monkeypatch.setattr(module.os, "replace", no_replace)
    for text in ("what is my a", "what is my b", "what do you remember", "forget my zzz"):
        run(memory, text)
    assert os.stat(memory.path).st_mtime_ns == stat.st_mtime_ns
