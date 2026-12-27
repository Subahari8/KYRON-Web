"""Web QM-1: the user's own quick messages are kept in one small file."""

from __future__ import annotations

import json

import pytest

from eren.core.web_quick import NOT_SAVED, UNREADABLE, QuickMessages
from eren.core.web_steps import judge
from shared.storage.quick import FIRST, LONGEST, PLACES, QuickStore

NEW = ["Open  Brave", "", "Zebrafinch\ttime", "Mute", "", "Normal mode"]


def test_the_first_ones_are_commands_and_nothing_is_written_yet(tmp_path):
    one = QuickMessages(QuickStore(tmp_path / "quick.json"))
    assert one.do("show") == {"messages": FIRST, "told": ""} and len(FIRST) == PLACES and all(judge(words) == "yes" for words in FIRST)
    assert list(tmp_path.iterdir()) == []


def test_they_are_kept_and_not_logged(tmp_path, caplog):
    caplog.set_level("DEBUG")
    kept = ("Open Brave", "", "Zebrafinch time", "Mute", "", "Normal mode")
    assert QuickMessages(QuickStore(tmp_path / "quick.json")).do(json.dumps(NEW)) == {"messages": kept, "told": ""}
    assert QuickMessages(QuickStore(tmp_path / "quick.json")).do("show")["messages"] == kept and "ebrafinch" not in caplog.text


@pytest.mark.parametrize("wrong", ["", "save", "[]", "{}", "null", json.dumps(["x"] * 5), json.dumps(["x"] * 7), json.dumps(["x"] * 5 + [1]), json.dumps(["x" * (LONGEST + 1)] + [""] * 5)])
def test_anything_else_is_refused(tmp_path, wrong):
    with pytest.raises(ValueError):
        QuickMessages(QuickStore(tmp_path / "quick.json")).do(wrong)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("content", [b"", b"{", b"\xff", b'{"format": 2, "messages": ["", "", "", "", "", ""]}', b'{"format": 1}', b'{"format": 1, "messages": [1]}'])
def test_an_unusable_file_is_kept(tmp_path, content):
    (tmp_path / "quick.json").write_bytes(content)
    assert QuickMessages(QuickStore(tmp_path / "quick.json")).do("show")["messages"] == FIRST
    assert (tmp_path / "quick.unusable-1.json").read_bytes() == content


def test_a_file_that_cannot_be_read_or_written_stays(tmp_path, monkeypatch):
    one = QuickMessages(QuickStore(tmp_path / "quick.json"))

    def full(*_: object) -> None:
        raise OSError("full")
    with monkeypatch.context() as broken:
        broken.setattr("shared.storage.quick.write_safely", full)
        assert one.do(json.dumps(NEW)) == {"messages": FIRST, "told": NOT_SAVED}
    (tmp_path / "quick.json").mkdir()
    assert one.do(json.dumps(NEW)) == {"messages": FIRST, "told": UNREADABLE}
