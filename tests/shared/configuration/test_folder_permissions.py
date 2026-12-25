"""KYRON Web V1, M3: who can use a folder, read from Windows, and whether it is still the same folder.

Every folder is a temporary one; the foreign rules are for Users, Authenticated Users and Guests.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from shared.configuration import folder_permissions as fp
from shared.configuration import sealed
from shared.configuration.original_guard import PathIsolationError

USERS, SIGNED_IN, OTHER = "*S-1-5-32-545", "*S-1-5-11", "*S-1-5-32-546"


def icacls(path: Path, *arguments: str) -> None:
    subprocess.run(["icacls", str(path), *arguments], check=True, capture_output=True)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    root = tmp_path / "invented"
    fp.make_private_folder(root)
    (root / "sub").mkdir()
    (root / "sub" / "one.txt").write_text("invented")
    return root


def test_a_new_private_folder_and_what_is_made_in_it_are_accepted(folder):
    fp.check_private(folder)
    assert fp.rules(folder / "sub" / "one.txt") == {"S-1-5-18", "S-1-5-32-544", fp.current_account()}


@pytest.mark.parametrize("account", [USERS, SIGNED_IN, OTHER])
@pytest.mark.parametrize("right", ["(R)", "(M)", "(RD)"])
@pytest.mark.parametrize("place", ["", "sub", "sub/one.txt"])
def test_any_right_of_any_other_account_anywhere_is_refused(folder, account, right, place):
    icacls(folder / place, "/grant", f"{account}:{right}")
    with pytest.raises(PathIsolationError, match="Other accounts") as problem:
        fp.check_private(folder)
    assert str(folder) not in str(problem.value)


def test_a_rule_only_for_new_items_is_refused_too(folder):
    icacls(folder, "/grant", f"{USERS}:(OI)(CI)(IO)(R)")
    with pytest.raises(PathIsolationError, match="Other accounts"):
        fp.check_private(folder)


def test_a_folder_that_inherits_open_rules_is_refused(tmp_path):
    parent = tmp_path / "open"
    parent.mkdir()
    icacls(parent, "/grant", f"{SIGNED_IN}:(OI)(CI)(M)")
    (parent / "child").mkdir()
    with pytest.raises(PathIsolationError, match="Other accounts"):
        fp.check_private(parent / "child")


def test_a_folder_the_user_cannot_fully_use_is_refused(folder):
    icacls(folder / "sub" / "one.txt", "/inheritance:r", "/grant", f"*{fp.current_account()}:(R)")
    with pytest.raises(PathIsolationError, match="Full Control"):
        fp.check_private(folder)


def test_an_unexpected_kind_of_rule_is_refused(folder):
    icacls(folder / "sub", "/deny", f"{OTHER}:(R)")
    with pytest.raises(PathIsolationError, match="unexpected"):
        fp.check_private(folder)


def test_a_missing_list_which_means_everybody_is_refused():
    revision_and_flags = b"\x01\x00\x04\x80"  # an access list is present, but it is a null one
    owner = b"\x01\x01\x00\x00\x00\x00\x00\x05\x12\x00\x00\x00"
    descriptor = revision_and_flags + (20).to_bytes(4, "little") + bytes(12) + owner
    assert "everybody" in str(fp.judge(descriptor, "S-1-5-21-1"))


def test_another_owner_is_refused():
    owner = b"\x01\x02\x00\x00\x00\x00\x00\x05\x20\x00\x00\x00\x21\x02\x00\x00"  # Users
    descriptor = b"\x01\x00\x04\x80" + (20).to_bytes(4, "little") + bytes(12) + owner
    assert "belongs to another account" in str(fp.judge(descriptor, "S-1-5-21-1"))


def test_only_the_folder_itself_can_be_checked(folder):
    icacls(folder / "sub", "/grant", f"{USERS}:(R)")
    fp.check_private(folder, everything=False)


def test_a_link_and_a_missing_folder_are_refused(folder, tmp_path):
    with pytest.raises(PathIsolationError):
        fp.check_private(tmp_path / "missing")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(folder / "link"), str(tmp_path)], check=True, capture_output=True)
    with pytest.raises(PathIsolationError, match="link"):
        fp.check_private(folder)


def test_the_check_changes_nothing(folder):
    before = {p: (p.stat().st_mtime_ns, fp.rules(p)) for p in [folder, *folder.rglob("*")]}
    icacls(folder / "sub", "/grant", f"{USERS}:(R)")
    with pytest.raises(PathIsolationError):
        fp.check_private(folder)
    assert "S-1-5-32-545" in fp.rules(folder / "sub")  # never repaired or weakened by the check
    assert (folder / "sub" / "one.txt").stat().st_mtime_ns == before[folder / "sub" / "one.txt"][0]


def test_a_private_folder_replaces_nothing(folder):
    with pytest.raises(OSError):
        fp.make_private_folder(folder)


# -- the same folder as last time ----------------------------------------------------------------------


def record(runtime: Path) -> Path:
    return runtime.parent / "protection" / fp.RECORD_NAME


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    root = tmp_path / "runtime"
    for name in ("config", "data", "backups"):
        (root / name).mkdir(parents=True)
    fp.remember_folders(root)
    return root


def test_the_same_folder_is_recognised_also_after_a_rename(runtime):
    fp.check_folders(runtime)
    runtime.rename(runtime.with_name("moved")).rename(runtime)
    (runtime / "data" / "new.json").write_text("invented")
    fp.check_folders(runtime)


def test_a_missing_record_is_refused_and_none_is_made(runtime):
    record(runtime).unlink()
    for _ in range(2):
        with pytest.raises(PathIsolationError, match="have not been accepted"):
            fp.check_folders(runtime)
    assert list(record(runtime).parent.iterdir()) == []


@pytest.mark.parametrize("name", ["", "config", "data", "backups"])
@pytest.mark.parametrize("how", ["missing", "replaced"])
def test_a_missing_or_replaced_folder_is_refused_and_not_made_again(runtime, name, how):
    (runtime / name).rename(runtime.parent / "aside")
    if how == "replaced":
        (runtime / name).mkdir()
    before = sorted(p.name for p in runtime.parent.rglob("*"))
    with pytest.raises(PathIsolationError, match="not the one|missing") as problem:
        fp.check_folders(runtime)
    assert str(runtime) not in str(problem.value) and sorted(p.name for p in runtime.parent.rglob("*")) == before


def test_a_damaged_record_is_refused(runtime):
    record(runtime).write_text("{damaged")
    with pytest.raises(PathIsolationError, match="record"):
        fp.check_folders(runtime)


def test_the_record_holds_numbers_only_and_is_sealed_for_one_purpose(runtime):
    assert b"config" not in record(runtime).read_bytes()
    with pytest.raises(sealed.SealBroken):
        sealed.read_sealed(record(runtime), "something else")
    data = json.loads(sealed.read_sealed(record(runtime), "data folders"))
    assert set(data) == {"", "config", "data", "backups"} and "Users" not in json.dumps(data)
    assert data["data"] == [os.stat(runtime / "data").st_dev, os.stat(runtime / "data").st_ino]
