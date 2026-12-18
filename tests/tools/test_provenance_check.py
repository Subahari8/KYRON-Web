"""Self-tests for tools/provenance_check.py (Phase 0 step 0.9, plan cases P-T1 to P-T8 and P-R).

Snapshots, manifests and Git repositories are created in tmp_path only (decision M-2:
a throw-away repository with a per-command identity; no global configuration changed).
"""

import hashlib
import json
import subprocess
from pathlib import Path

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


# P-R
def test_real_repository_passes():
    findings, stats = pc.check(REPO_ROOT, REPO_ROOT / "docs" / "provenance" / "sources.json", False)
    assert findings == []
    assert stats["entries"] == 201  # M6 added 27 (S-ERN-1 BlenderBridge); M7 1 (development_engine); M8 19 (OBS); M9 11 (AI-010); M10 6 (MM-004); M11 3 (PR-003); M12 2 (EX-004); M14 2 (SY-003)
