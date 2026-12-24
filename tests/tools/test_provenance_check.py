"""Self-tests for tools/provenance_check.py (Phase 0 step 0.9, plan cases P-T1 to P-T8 and P-R).

Snapshots, manifests and Git repositories are created in tmp_path only (decision M-2:
a throw-away repository with a per-command identity; no global configuration changed).
"""

import hashlib
import json
import os
import subprocess
import warnings
from collections.abc import Callable
from pathlib import Path, PureWindowsPath

import pytest

from tools import provenance_check as pc

REPO_ROOT = Path(__file__).resolve().parents[2]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_snapshot(base: Path, files: dict[str, bytes]) -> tuple[Path, Path]:
    root = base / "snap"
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    manifest = base / "S-ERN-1.sha256"
    manifest.write_text("".join(f"{sha(d)}  {r}\n" for r, d in sorted(files.items())), encoding="utf-8")
    return root, manifest


def make_setup(tmp_path: Path, files=None, entries=None, commit_repo=None, commit=None):
    """Return (repo_root, sources_path) for a small, self-contained configuration."""
    files = files if files is not None else {"Engines/a.py": b"print('a')\n"}
    snap_root, manifest = make_snapshot(tmp_path, files)
    repos = {"KYRON": {"git_worktree": str(commit_repo or tmp_path), "allowed_commits": [commit] if commit else []},
             "ErenAI": {"git_worktree": str(snap_root), "allowed_commits": []}}
    sources = {
        "format": "kyron-provenance-sources", "format_version": 1,
        "snapshots": {"S-ERN-1": {"repository": "ErenAI", "root": str(snap_root), "manifest": str(manifest),
                                  "manifest_sha256": sha(manifest.read_bytes())}},
        "commit_repositories": repos,
    }
    repo = tmp_path / "repo"
    (repo / "docs" / "provenance").mkdir(parents=True)
    (repo / "docs" / "provenance" / "group.md").write_text("record\n", encoding="utf-8")
    (repo / "eren" / "engines").mkdir(parents=True)
    (repo / "eren" / "engines" / "a.py").write_text("", encoding="utf-8")
    manifest_data = {"format": "kyron-provenance-manifest", "format_version": 1, "entries": entries or []}
    (repo / "docs" / "provenance" / "provenance_manifest.json").write_text(json.dumps(manifest_data), encoding="utf-8")
    sources_path = tmp_path / "sources.json"
    sources_path.write_text(json.dumps(sources), encoding="utf-8")
    return repo, sources_path


def snapshot_entry(digest: str, **overrides) -> dict:
    entry = {"record": "docs/provenance/group.md", "repository": "ErenAI", "source_kind": "snapshot",
             "snapshot": "S-ERN-1", "source_path": "Engines/a.py", "source_sha256": digest,
             "destinations": ["eren/engines/a.py"], "action": "rewrite"}
    entry.update(overrides)
    return entry


def rule_ids(findings):
    return sorted(f.split(" ")[0] for f in findings)


# P-T1
def test_valid_empty_manifest(tmp_path):
    repo, sources = make_setup(tmp_path)
    findings, stats = pc.check(repo, sources, False)
    assert findings == [] and stats["entries"] == 0


# P-T2
def test_snapshot_manifest_hash_must_match(tmp_path):
    repo, sources = make_setup(tmp_path)
    data = json.loads(sources.read_text(encoding="utf-8"))
    data["snapshots"]["S-ERN-1"]["manifest_sha256"] = "0" * 64
    sources.write_text(json.dumps(data), encoding="utf-8")
    findings, _ = pc.check(repo, sources, False)
    assert rule_ids(findings) == ["P-5"]


# P-T3
def test_malformed_entries(tmp_path):
    good = sha(b"print('a')\n")
    entries = [
        snapshot_entry(good, action="copy"),
        snapshot_entry("not-a-hash"),
        snapshot_entry(good, snapshot="S-XYZ"),
        snapshot_entry(good, source_kind="commit", repository="KYRON", commit="1" * 40),
        snapshot_entry(good, action="exclude"),
    ]
    repo, sources = make_setup(tmp_path, entries=entries)
    findings, _ = pc.check(repo, sources, False)
    assert rule_ids(findings) == ["P-1"] * 5


# P-T4
def test_snapshot_entries(tmp_path):
    data = b"print('a')\n"
    repo, sources = make_setup(tmp_path, entries=[snapshot_entry(sha(data))])
    assert pc.check(repo, sources, False)[0] == []

    repo2, sources2 = make_setup(tmp_path / "second", entries=[snapshot_entry(sha(b"other"))])
    findings, _ = pc.check(repo2, sources2, False)
    assert rule_ids(findings) == ["P-2", "P-2"]  # file hash differs; manifest lists another hash


# P-T5
def test_commit_entries_against_a_temporary_git_repository(tmp_path):
    git_repo = tmp_path / "gitrepo"
    git_repo.mkdir()
    content = b"hello\n"
    (git_repo / "mod.py").write_bytes(content)
    identity = ["-c", "user.name=kyron-test", "-c", "user.email=kyron-test@example.invalid", "-c", "core.autocrlf=false"]
    subprocess.run(["git", "-C", str(git_repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(git_repo), *identity, "add", "mod.py"], check=True)
    subprocess.run(["git", "-C", str(git_repo), *identity, "commit", "-q", "-m", "fixture"], check=True)
    commit = subprocess.run(["git", "-C", str(git_repo), "rev-parse", "HEAD"], check=True,
                            capture_output=True, text=True).stdout.strip()

    def entry(path, digest):
        return {"record": "docs/provenance/group.md", "repository": "KYRON", "source_kind": "commit",
                "commit": commit, "source_path": path, "source_sha256": digest,
                "destinations": ["eren/engines/a.py"], "action": "reuse"}

    repo, sources = make_setup(tmp_path / "ok", entries=[entry("mod.py", sha(content))], commit_repo=git_repo, commit=commit)
    assert pc.check(repo, sources, False)[0] == []
    repo, sources = make_setup(tmp_path / "bad", entries=[entry("mod.py", sha(b"x")), entry("missing.py", sha(content))],
                               commit_repo=git_repo, commit=commit)
    assert rule_ids(pc.check(repo, sources, False)[0]) == ["P-3", "P-3"]


# P-T6
def test_missing_destination_and_record(tmp_path):
    data = b"print('a')\n"
    entry = snapshot_entry(sha(data), destinations=["eren/engines/missing.py"], record="docs/provenance/none.md")
    repo, sources = make_setup(tmp_path, entries=[entry])
    assert rule_ids(pc.check(repo, sources, False)[0]) == ["P-4", "P-4"]


# P-T7
def test_verify_snapshots_reports_modified_missing_and_unlisted(tmp_path):
    files = {"a.py": b"a\n", "b.py": b"b\n", "c.py": b"c\n"}
    repo, sources = make_setup(tmp_path, files=files)
    snap = tmp_path / "snap"
    (snap / "a.py").write_bytes(b"changed\n")
    (snap / "b.py").unlink()
    (snap / "extra.py").write_bytes(b"extra\n")
    findings, stats = pc.check(repo, sources, True)
    assert rule_ids(findings) == ["P-6", "P-6", "P-6"]
    assert any("hash mismatch: a.py" in f for f in findings)
    assert any("missing file: b.py" in f for f in findings)
    assert any("file not in manifest: extra.py" in f for f in findings)
    assert stats["snapshot_files_verified"] == 2


# P-T8
def test_exit_codes(tmp_path, capsys):
    repo, sources = make_setup(tmp_path)
    assert pc.main(["--root", str(repo), "--sources", str(sources)]) == 0
    manifest = repo / "docs" / "provenance" / "provenance_manifest.json"
    manifest.write_text(json.dumps({"format": "kyron-provenance-manifest", "format_version": 1,
                                    "entries": [snapshot_entry("bad")]}), encoding="utf-8")
    assert pc.main(["--root", str(repo), "--sources", str(sources)]) == 1
    assert pc.main(["--root", str(repo), "--sources", str(tmp_path / "missing.json")]) == 2
    assert "P-1 entry[0]" in capsys.readouterr().out


def is_absent(location: str) -> bool:
    """Whether a location of ``sources.json`` is certainly not on this computer.

    Raises:
        AssertionError: If it cannot be a location at all, or nobody can say.
        OSError: If Windows does not let it be looked at.
    """
    path = Path(location)
    assert location and path.is_absolute() and path.drive.endswith(":"), f"not a full path: {location!r}"
    assert not set(location[2:]) & set('<>:"|?*'), f"not a valid path: {location!r}"
    assert Path(path.anchor).is_dir(), f"its drive is not there: {location!r}"
    for place in (path, *path.parents):
        assert os.path.exists(place) or not os.path.lexists(place), f"a broken link: {place}"
    return not path.exists()


def absent_sources(repo: Path, sources_path: Path) -> list[str]:
    """The findings that must be there because none of the original sources is on this computer.

    ``sources.json`` records where the originals were when they were taken over, on the computer used then
    (``docs/provenance/MANIFEST_FORMAT.md``). As soon as one of its locations is there, nothing is excused.
    """
    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    manifest = repo / "docs" / "provenance" / "provenance_manifest.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))["entries"]
    snapshots, repositories = sources["snapshots"], sources["commit_repositories"]
    for entry in entries:
        path = PureWindowsPath(entry["source_path"])
        assert not path.anchor and ".." not in path.parts, f"outside its source: {entry['source_path']}"
    places = [spec[key] for spec in snapshots.values() for key in ("root", "manifest")]
    places += [spec["git_worktree"] for spec in repositories.values()]
    if not all([is_absent(place) for place in places]):
        return []
    absent = [f"P-5 {name} manifest missing: {Path(spec['manifest'])}" for name, spec in snapshots.items()]
    for index, entry in enumerate(entries):
        if entry["source_kind"] == "snapshot":
            absent.append(f"P-2 entry[{index}] {entry['snapshot']}:{entry['source_path']} not found in snapshot")
        else:
            absent.append(f"P-3 entry[{index}] {entry['commit'][:7]}:{entry['source_path']} not found")
    return sorted(absent)


def result(entries: int, *, compared: bool) -> str:
    """What was checked and what was not, in words that promise nothing more."""
    done, missing = (entries, 0) if compared else (0, entries)
    return (f"Structural provenance checks: PASSED ({entries} entries)\n"
            f"Original-source hash comparison: {'COMPLETED' if compared else 'NOT COMPLETED'} "
            f"({done} of {entries} compared)\n"
            f"Original sources unavailable on this computer: {missing} of {entries} could not be hash-verified here")


# P-R
def test_real_repository_structure_and_the_sources_that_are_here():
    """This is no full provenance check where the originals are missing; the checker then reports every one of them."""
    sources = REPO_ROOT / "docs" / "provenance" / "sources.json"
    findings, stats = pc.check(REPO_ROOT, sources, False)
    absent = absent_sources(REPO_ROOT, sources)
    assert findings == absent
    assert stats["entries"] == 201  # M6 added 27 (S-ERN-1 BlenderBridge); M7 1 (development_engine); M8 19 (OBS); M9 11 (AI-010); M10 6 (MM-004); M11 3 (PR-003); M12 2 (EX-004); M14 2 (SY-003)
    if absent:
        warnings.warn("\n" + result(stats["entries"], compared=False), stacklevel=1)
    else:
        print(result(stats["entries"], compared=True))


def test_the_result_says_what_was_not_compared():
    assert result(201, compared=False).splitlines() == [
        "Structural provenance checks: PASSED (201 entries)",
        "Original-source hash comparison: NOT COMPLETED (0 of 201 compared)",
        "Original sources unavailable on this computer: 201 of 201 could not be hash-verified here"]
    assert "COMPLETED (201 of 201 compared)" in result(201, compared=True)


def gone(base: Path) -> None:
    (base / "snap").rename(base / "elsewhere")
    (base / "S-ERN-1.sha256").unlink()


def broken_link(base: Path) -> None:
    gone(base)
    (base / "target").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(base / "snap"), str(base / "target")], check=True,
                   capture_output=True)
    (base / "target").rmdir()


def recorded_as(root: str) -> Callable[[Path], None]:
    def change(base: Path) -> None:
        gone(base)
        sources = json.loads((base / "sources.json").read_text(encoding="utf-8"))
        sources["snapshots"]["S-ERN-1"]["root"] = root
        (base / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
    return change


def without(*names: str) -> Callable[[Path], None]:
    def change(base: Path) -> None:
        for name in names:
            gone(base) if name == "sources" else (base / name).unlink()
    return change


def changed(base: Path) -> None:
    (base / "snap" / "Engines" / "a.py").write_bytes(b"changed\n")


NOT_THERE = "Q:/" if not Path("Q:/").exists() else "B:/"
CASES: dict[str, tuple[Callable[[Path], None], dict[str, object], bool]] = {
    "everything is there": (without(), {}, True),
    "no original is there": (gone, {}, True),
    "one file is missing": (without("snap/Engines/a.py"), {}, False),
    "one file is changed": (changed, {}, False),
    "only the hash list is missing": (without("S-ERN-1.sha256"), {}, False),
    "only the hash list is left": (lambda base: (base / "snap").rename(base / "elsewhere"), {}, False),
    "the destination is missing": (without("sources", "repo/eren/engines/a.py"), {}, False),
    "the record is missing": (without("sources", "repo/docs/provenance/group.md"), {}, False),
    "the manifest is missing": (without("sources", "repo/docs/provenance/provenance_manifest.json"), {}, False),
    "a malformed hash": (gone, {"source_sha256": "bad"}, False),
    "an unknown snapshot": (gone, {"snapshot": "S-XYZ"}, False),
    "a source path outside its source": (gone, {"source_path": "../../secret.py"}, False),
    "an absolute source path": (gone, {"source_path": "C:/no/such.py"}, False),
    "a root with invalid signs": (recorded_as("C:/bad|<name>/x"), {}, False),
    "a relative root": (recorded_as("no/such"), {}, False),
    "an empty root": (recorded_as(""), {}, False),
    "a drive that is not there": (recorded_as(NOT_THERE + "x"), {}, False),
    "a server": (recorded_as("//localhost/no-such-share/x"), {}, False),
    "a broken link": (broken_link, {}, False),
    "a root that is a file": (lambda base: (gone(base), (base / "snap").write_text("x")), {}, False),
}


@pytest.mark.parametrize("name", list(CASES))
def test_only_originals_that_are_all_missing_are_excused(tmp_path, name):
    """Proof that the test of the real repository still fails for everything else."""
    change, entry, excused = CASES[name]
    data = {"Engines/a.py": b"print('a')\n", "Engines/b.py": b"b\n"}
    repo, sources = make_setup(tmp_path, files=data, entries=[snapshot_entry(sha(data["Engines/a.py"])) | entry],
                               commit_repo=tmp_path / "no-repository")
    settings = json.loads(sources.read_text(encoding="utf-8"))
    settings["commit_repositories"]["ErenAI"]["git_worktree"] = str(tmp_path / "no-repository")
    sources.write_text(json.dumps(settings), encoding="utf-8")
    change(tmp_path)
    assert passes(repo, sources) is excused


def passes(repo: Path, sources: Path) -> bool:
    """Whether the comparison of the test above succeeds."""
    try:
        return pc.check(repo, sources, False)[0] == absent_sources(repo, sources)
    except (AssertionError, OSError, KeyError):
        return False


def test_a_location_that_may_not_be_looked_at_is_not_absent(monkeypatch):
    def refuse(*_arguments: object, **_options: object) -> None:
        raise PermissionError("invented")
    monkeypatch.setattr(Path, "exists", refuse)
    with pytest.raises(PermissionError):
        is_absent(str(REPO_ROOT / "no-such-folder"))
