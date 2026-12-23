"""KYRON Web V1, M1 step 5: take forgotten data out of old, possibly damaged recovery files."""

from __future__ import annotations

import json

import pytest

from eren.core.web_purge import clean_folders, clean_memory

FACTS = [{"key": "hidden pet", "value": "zebrafinch"}, {"key": "other word", "value": "kept"},
         {"key": "favourite food", "value": "invented soup"}]
FORGET = [{"key": "hidden pet", "value": "zebrafinch"}]


def store(facts: list[dict[str, str]] = FACTS) -> bytes:
    return (json.dumps({"format": "kyron-user-memory", "format_version": 1, "facts": facts}, indent=2) + "\n").encode()


def test_a_readable_file_loses_only_the_forgotten_fact():
    assert json.loads(clean_memory(store(), FORGET) or b"")["facts"] == FACTS[1:]


def test_a_file_without_the_fact_is_returned_as_it_is():
    for content in (store(FACTS[1:]), store(FACTS[1:])[:-9], b"\xff\x00 unrelated remains"):
        assert clean_memory(content, FORGET) == content


def test_the_same_value_of_another_fact_stays():
    facts = [*FACTS, {"key": "my bird book", "value": "zebrafinch"}]
    assert json.loads(clean_memory(store(facts), FORGET) or b"")["facts"] == facts[1:]


@pytest.mark.parametrize("damage", [
    lambda c: c[:-9], lambda c: b"\xff\xfe" + c, lambda c: c.replace(b'"facts"', b'"fa\x00ts"'),
    lambda c: c.replace(b'"hidden pet"', b'"hidd\xffn pet"'), lambda c: c.replace(b'"zebrafinch"', b'"zebraf\xffnch"'),
    lambda c: c.replace(b'"zebrafinch"', b'zebrafinch"'), lambda c: c.replace(b'"hidden pet",', b'"hidden pet"'),
    lambda c: c.replace(b'"hidden pet"', b'"hidden pot"')[:-9], lambda c: c + c[:120], lambda c: c[95:],
], ids=["cut end", "bytes before", "word broken", "key broken", "value broken", "quote lost", "comma lost", "letter changed",
        "twice", "cut start"])
def test_a_damaged_file_keeps_its_other_facts_and_nothing_of_the_forgotten_one(damage):
    cleaned = clean_memory(damage(store()), FORGET)
    assert cleaned is not None
    for trace in (b"zebra", b"finch", b"hidden", b"nch"):
        assert trace not in cleaned, cleaned
    assert b'"kept"' in cleaned and b'"invented soup"' in cleaned


def test_a_fact_with_changed_letters_in_key_and_value_is_recognised_in_a_damaged_file():
    changed = store().replace(b"hidden pet", b"hiddxn pet").replace(b"zebrafinch", b"zebrxfinch")[:-9]
    cleaned = clean_memory(changed, FORGET) or b""
    assert b"finch" not in cleaned and b'"kept"' in cleaned
    others = [{"key": "my bird book", "value": "zebrafinch"}, {"key": "hidden path", "value": "door"}, *FACTS[1:]]
    other = store(others)[:-9]
    assert clean_memory(other, FORGET) == other  # the same value or a similar key alone is another fact


def test_unfinished_parts_of_another_fact_can_be_lost_with_a_trace():
    """The limit of the purge: the cut-off fact below only looks like the forgotten one, but nobody can tell."""
    cut = store([*FACTS[1:], {"key": "hidden path", "value": "door"}])[:-9]
    assert json.loads(clean_memory(cut, FORGET) or b"")["facts"] == FACTS[1:]


@pytest.mark.parametrize("length", range(1, 140, 3))
def test_a_file_cut_off_anywhere_keeps_no_readable_part(length):
    cleaned = clean_memory(store()[:length + 60], FORGET) or b""
    assert b"zebr" not in cleaned and b"hidden pet" not in cleaned


def test_other_encodings_are_noticed():
    assert clean_memory(store().decode().encode("utf-16"), FORGET) is None  # no fact can be read: nothing is kept
    escaped = json.dumps({"key": "geheimes t\u00e4schchen", "value": "gr\u00fcner stoff"}).encode()
    assert clean_memory(b"[" + escaped, [{"key": "geheimes t\u00e4schchen", "value": "gr\u00fcner stoff"}]) == b"["


def test_a_file_with_nothing_else_is_not_kept():
    assert clean_memory(store(FACTS[:1]), FORGET) is None


def test_folder_lists():
    gone, kept = "C:\\Invented\\Secret place", "C:\\Invented\\Other"
    content = json.dumps({"format": "kyron-file-folders", "folders": [gone, kept]}, indent=1).encode()
    item = [{"folder": gone}]
    assert json.loads(clean_folders(content, item) or b"")["folders"] == [kept]
    for damaged in (content[:-3], b"\xff" + content, content.replace(b'Secret place"', b'Secret pl')):
        cleaned = clean_folders(damaged, item)
        assert cleaned is not None and b"Secret" not in cleaned and b"Other" in cleaned, cleaned
    unrelated = json.dumps({"format": "kyron-file-folders", "folders": [kept]}).encode()
    assert clean_folders(unrelated, item) == unrelated and clean_folders(unrelated[:-2], item) == unrelated[:-2]
