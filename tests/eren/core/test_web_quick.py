"""Web QM-1 and QM-4: every workspace has its own message buttons; what the user has changed is kept in one small file."""

from __future__ import annotations

import json

import pytest

from eren.conversation import experience, flashcards, home, notes, programs
from eren.core.web_quick import NOT_SAVED, UNREADABLE, QuickMessages
from eren.core.web_steps import judge
from shared.storage.quick import FIRST, LONGEST, PLACES, QuickStore, filled

NEW = ["Open  Brave", "", "Zebrafinch\ttime", "Mute", "", "", "", "", "Normal mode"]
KEPT = ("Open Brave", "", "Zebrafinch time", "Mute", "", "", "", "", "Normal mode")
ALL = {place: filled(first) for place, first in FIRST.items()}


def saved(place: str, messages: object) -> str:
    return json.dumps({"place": place, "messages": messages})


def test_the_first_ones_are_commands_and_nothing_is_written_yet(tmp_path):
    one = QuickMessages(QuickStore(tmp_path / "quick.json"))
    assert one.do("show") == {"places": ALL, "told": ""} and list(tmp_path.iterdir()) == []
    assert set(FIRST) == {"home", "create", "develop", "record", "learn", "projects", "system"} and all(3 < len(first) <= PLACES for first in FIRST.values())
    for words in {words for first in FIRST.values() for words in first}:
        assert judge(words) in ("yes", "last") or experience.understand(words) or programs.understand(words) or home.plan_wish(words) or notes.understand(words) or flashcards.understand(words), words


def test_only_the_changed_workspace_is_kept_and_nothing_is_logged(tmp_path, caplog):
    caplog.set_level("DEBUG")
    path = tmp_path / "quick.json"
    assert QuickMessages(QuickStore(path)).do(saved("develop", NEW)) == {"places": {**ALL, "develop": KEPT}, "told": ""}
    assert QuickMessages(QuickStore(path)).do("show")["places"] == {**ALL, "develop": KEPT} and list(json.loads(path.read_text(encoding="utf-8"))["places"]) == ["develop"]
    assert QuickMessages(QuickStore(path)).do(saved("develop", None))["places"] == ALL and "ebrafinch" not in caplog.text


def test_the_six_of_before_become_those_of_home(tmp_path):
    (tmp_path / "quick.json").write_text(json.dumps({"format": 1, "messages": ["Check your health", "Open Brave", "", "", "", "Mute"]}))
    places = QuickMessages(QuickStore(tmp_path / "quick.json")).do("show")["places"]
    assert places["home"][:6] == ("Check your health", "Open Brave", "", "", "", "Mute") and places["develop"] == ALL["develop"]


@pytest.mark.parametrize("wrong", ["", "save", "[]", "{}", "null", json.dumps(["x"] * 9), saved("kitchen", NEW), saved("home", NEW[:8]), saved("home", [*NEW[:8], 1]),
                                   saved("home", ["x" * (LONGEST + 1), *NEW[1:]]), json.dumps({"place": "home"}), json.dumps({"place": "home", "messages": NEW, "x": 1})])
def test_anything_else_is_refused(tmp_path, wrong):
    with pytest.raises(ValueError):
        QuickMessages(QuickStore(tmp_path / "quick.json")).do(wrong)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("content", [b"", b"{", b"\xff", b'{"format": 3, "places": {}}', b'{"format": 2}', b'{"format": 2, "places": {"home": [1]}}', b'{"format": 2, "places": {"kitchen": []}}', b'{"format": 1}'])
def test_an_unusable_file_is_kept(tmp_path, content):
    (tmp_path / "quick.json").write_bytes(content)
    assert QuickMessages(QuickStore(tmp_path / "quick.json")).do("show")["places"] == ALL
    assert (tmp_path / "quick.unusable-1.json").read_bytes() == content


def test_a_file_that_cannot_be_read_or_written_stays(tmp_path, monkeypatch):
    one = QuickMessages(QuickStore(tmp_path / "quick.json"))

    def full(*_: object) -> None:
        raise OSError("full")
    with monkeypatch.context() as broken:
        broken.setattr("shared.storage.quick.write_safely", full)
        assert one.do(saved("home", NEW)) == {"places": ALL, "told": NOT_SAVED}
    (tmp_path / "quick.json").mkdir()
    assert one.do(saved("home", NEW)) == {"places": ALL, "told": UNREADABLE}
