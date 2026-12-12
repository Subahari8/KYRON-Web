"""Unit tests for the Brain pieces: knowledge loading, text, extraction and validation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import pytest

from eren.brain.brain import Brain
from eren.brain.extraction import all_matches, extract_quantity, first_match
from eren.brain.knowledge import CATEGORY_TABLES, KNOWLEDGE_DIRECTORY, KnowledgeBase, KnowledgeError
from eren.brain.text import normalize, tokenize
from eren.brain.thought import Thought
from eren.brain.validation import MISSING_ACTION, VALID, validate_thought

# SHA-256 of the ErenAI 3509a41 Knowledge files (byte-identical copies).
# M7 (Owner decision M7-D2) changed brain_commands: "run" moved from OPEN to a new RUN action with "play".
SOURCE_BRAIN_COMMANDS = "955a775ee0fb8ad0ff409003129694ff505214645068ce336ca604a4b6e73b59"
M7_BRAIN_COMMANDS = "0bae2ab1e6e340f118b018fae80e7a579b98b670b92b1b1c9d064b91a86d25de"
M11_BRAIN_COMMANDS = "05660d93c81e149db7174c95ac4c2a9f1952df56703d3e134b2598927bf873a5"  # PR-003: target PREMIERE
SOURCE_HASHES = {
    "language": "bccb382a342f4f7ad6898cc639ae890e7ddc12aea8838f0d1ca6d690cb2b0058",
    "engines": "59f7658cb91d8fa2b4774c43f8446b0d802d99f6c3dd46ab291a5687f37208ba",
    "objects": "2b0374eac6d15124b1541cd630b7d05fdcf5dfd8246d7020f09b990eb116ca63",
    "colors": "9c80cb4e7008d715254b38ebfc1f9831faf0db2c3a3ba77085e726c0a67ba9f7",
    "materials": "7580bc87904abefcc7da5e775a27743b78b31e327a2ac37ab063e0770395cbab",
    "modifiers": "3ccbf106d8173b747733e73cc865a4e0b36e5d2a68cf85220cdff1d0e2c3955e",
    "directions": "0dfb106fd290b88e728604e7f0727115ea0b84bf602883cd1426b4117f0d5e7f",
    "units": "d6fad30486dfd93964aa6c7d3e20afbb26a47edb618a777aa347ded4d8a37044",
    "file_types": "c84697ad0a4d146d6c7115613b49e77e30df32e909d1bc18bdf46c29f0da91a7",
    "project_types": "2b819898d25e6c48491d49568ad2dbaffdce40ff2c71510446c6bd0932970667",
    "numbers": "b5e1585075e53dd7c62721d8c0f5e37e01b3aefe0f2bdf38e5c284db3e266653",
}


@pytest.mark.parametrize(("name", "digest"), sorted(SOURCE_HASHES.items()))
def test_knowledge_files_are_the_source_files(name: str, digest: str) -> None:
    assert hashlib.sha256((KNOWLEDGE_DIRECTORY / f"{name}.json").read_bytes()).hexdigest() == digest


def test_brain_commands_is_the_source_with_only_the_m7_run_action() -> None:
    path = KNOWLEDGE_DIRECTORY / "brain_commands.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == M11_BRAIN_COMMANDS not in (M7_BRAIN_COMMANDS, SOURCE_BRAIN_COMMANDS)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["actions"]["OPEN"] == ["open", "launch", "start"]  # source: also "run"
    assert data["actions"]["RUN"] == ["run", "play"]  # new in M7
    assert data["actions"]["CLOSE"] == ["close", "exit", "quit", "stop"]
    assert data["targets"]["PREMIERE"] == ["premiere", "premiere pro", "adobe premiere"]  # M11 (PR-003, M11-D4)


def test_knowledge_loads_read_only_tables_in_source_order() -> None:
    knowledge = KnowledgeBase()

    assert tuple(knowledge.actions) == ("OPEN", "RUN", "CLOSE", "UPDATE", "SEARCH", "CREATE")  # RUN: M7-D2
    assert tuple(knowledge.targets) == ("FILES", "BLENDER", "GODOT", "PREMIERE", "OBS", "YOUTUBE", "GOOGLE")  # PREMIERE: M11
    assert "please" in knowledge.ignore_words and "eren" in knowledge.ignore_words
    assert set(knowledge.categories) == set(CATEGORY_TABLES)
    assert isinstance(knowledge.actions, MappingProxyType)
    with pytest.raises(TypeError):
        knowledge.actions["NEW"] = ("x",)  # type: ignore[index]


def _copy_knowledge(tmp_path: Path) -> Path:
    for path in KNOWLEDGE_DIRECTORY.glob("*.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    return tmp_path


def test_missing_knowledge_file_raises(tmp_path: Path) -> None:
    directory = _copy_knowledge(tmp_path)
    (directory / "colors.json").unlink()

    with pytest.raises(KnowledgeError, match="colors.json could not be read"):
        KnowledgeBase(directory)


def test_invalid_json_raises(tmp_path: Path) -> None:
    directory = _copy_knowledge(tmp_path)
    (directory / "brain_commands.json").write_text("{ broken", encoding="utf-8")

    with pytest.raises(KnowledgeError, match="not valid JSON"):
        KnowledgeBase(directory)


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("brain_commands", []),
        ("brain_commands", {"actions": {"OPEN": "open"}, "targets": {}}),
        ("language", {"ignore_words": "please"}),
        ("numbers", {"1": [1]}),
    ],
)
def test_malformed_knowledge_raises(tmp_path: Path, name: str, content: object) -> None:
    directory = _copy_knowledge(tmp_path)
    (directory / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")

    with pytest.raises(KnowledgeError):
        KnowledgeBase(directory)


def test_tokenize_and_normalize() -> None:
    tokens = tokenize("Could you please Launch Blender, for me?")

    assert tokens == ("could", "you", "please", "launch", "blender", "for", "me")
    assert normalize(tokens, frozenset({"could", "you", "please", "for", "me"})) == ("launch", "blender")
    assert tokenize("") == ()


def test_first_match_uses_category_order() -> None:
    table = MappingProxyType({"A": ("x",), "B": ("y",)})

    assert first_match(table, ("y", "x")) == "A"
    assert first_match(table, ("z",)) is None
    assert all_matches(table, ("y", "x", "y")) == ("A", "B")
    assert extract_quantity(MappingProxyType({"10": ("ten",)}), ("ten",)) == 10


def test_validation_rules() -> None:
    assert validate_thought(Thought()).reason == MISSING_ACTION
    assert validate_thought(Thought(action="OPEN")).missing == "target"
    assert validate_thought(Thought(action="CREATE", target="BLENDER")).reason == "Missing object."
    assert validate_thought(Thought(action="CREATE", target="BLENDER", obj="CUBE")).reason == VALID
    assert validate_thought(Thought(action="UNKNOWN")).valid is True  # source: no rule means valid


def test_brain_reports_every_matching_action_and_target() -> None:
    result = Brain(KnowledgeBase()).think("search google and youtube, then close obs")

    assert result.actions_found == ("CLOSE", "SEARCH")
    assert result.targets_found == ("OBS", "YOUTUBE", "GOOGLE")


def test_thought_is_immutable() -> None:
    with pytest.raises(AttributeError):
        Thought().action = "OPEN"  # type: ignore[misc]
