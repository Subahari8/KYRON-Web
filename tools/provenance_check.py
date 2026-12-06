"""KYRON_UNIFIED provenance checker (Phase 0 step 0.8).

Verifies docs/provenance/provenance_manifest.json against the source snapshots and
commits described in docs/provenance/sources.json. Rules P-1 to P-6 are specified in
docs/provenance/MANIFEST_FORMAT.md. Reads only; standard library only; Git is used
read-only (cat-file). Never repairs or regenerates anything.

Exit codes: 0 no findings, 1 findings, 2 usage or internal error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
ACTIONS = frozenset({"reuse", "rewrite", "combine", "split", "exclude"})
REPOSITORIES = frozenset({"KYRON", "ErenAI"})
KINDS = frozenset({"commit", "snapshot"})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_snapshot_manifest(path: Path) -> dict[str, str]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        entries[rel] = digest
    return entries


def git_blob(worktree: str, commit: str, rel: str) -> bytes | None:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    result = subprocess.run(["git", "-C", worktree, "cat-file", "blob", f"{commit}:{rel}"],
                            capture_output=True, env=env)
    return result.stdout if result.returncode == 0 else None


def check(root: Path, sources_path: Path, verify_snapshots: bool) -> tuple[list[str], dict]:
    findings: list[str] = []
    stats = {"entries": 0, "snapshot_files_verified": 0}

    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    if sources.get("format") != "kyron-provenance-sources" or sources.get("format_version") != 1:
        findings.append(f"P-1 {sources_path.name} unexpected format or version")
        return findings, stats
    snapshots = sources.get("snapshots", {})
    repos = sources.get("commit_repositories", {})

    snapshot_manifests: dict[str, dict[str, str]] = {}
    for name in sorted(snapshots):
        spec = snapshots[name]
        manifest = Path(spec["manifest"])
        if not manifest.is_file():
            findings.append(f"P-5 {name} manifest missing: {manifest}")
            continue
        actual = sha256_file(manifest)
        if actual != spec["manifest_sha256"]:
            findings.append(f"P-5 {name} manifest hash {actual} != recorded {spec['manifest_sha256']}")
            continue
        snapshot_manifests[name] = load_snapshot_manifest(manifest)

    manifest_path = root / "docs" / "provenance" / "provenance_manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data.get("format") != "kyron-provenance-manifest" or data.get("format_version") != 1:
        findings.append("P-1 provenance_manifest.json unexpected format or version")
        return findings, stats
    entries = data.get("entries")
    if not isinstance(entries, list):
        findings.append("P-1 provenance_manifest.json 'entries' is not a list")
        return findings, stats

    for index, entry in enumerate(entries):
        stats["entries"] += 1
        where = f"entry[{index}]"
        problems = []
        if entry.get("repository") not in REPOSITORIES:
            problems.append("repository must be KYRON or ErenAI")
        if entry.get("source_kind") not in KINDS:
            problems.append("source_kind must be commit or snapshot")
        if entry.get("action") not in ACTIONS:
            problems.append("action not allowed")
        if not HEX64.match(str(entry.get("source_sha256", ""))):
            problems.append("source_sha256 must be 64 lowercase hex")
        if not isinstance(entry.get("source_path"), str) or not entry["source_path"] or "\\" in entry["source_path"]:
            problems.append("source_path must be a non-empty forward-slash path")
        destinations = entry.get("destinations")
        if not isinstance(destinations, list):
            problems.append("destinations must be a list")
            destinations = []
        elif entry.get("action") == "exclude" and destinations:
            problems.append("exclude must have no destinations")
        elif entry.get("action") != "exclude" and not destinations:
            problems.append("destinations required unless action is exclude")
        if not isinstance(entry.get("record"), str) or not entry["record"]:
            problems.append("record required")
        if entry.get("source_kind") == "commit":
            repo = repos.get(entry.get("repository"), {})
            if entry.get("commit") not in repo.get("allowed_commits", []):
                problems.append("commit is not an allowed commit for this repository")
        elif entry.get("source_kind") == "snapshot":
            spec = snapshots.get(entry.get("snapshot"))
            if spec is None:
                problems.append("unknown snapshot")
            elif spec.get("repository") != entry.get("repository"):
                problems.append("snapshot does not belong to this repository")
        if problems:
            findings.extend(f"P-1 {where} {p}" for p in problems)
            continue

        rel = entry["source_path"]
        if entry["source_kind"] == "snapshot":
            name = entry["snapshot"]
            listed = snapshot_manifests.get(name, {}).get(rel)
            path = Path(snapshots[name]["root"]) / rel
            if not path.is_file():
                findings.append(f"P-2 {where} {name}:{rel} not found in snapshot")
            else:
                actual = sha256_file(path)
                if actual != entry["source_sha256"]:
                    findings.append(f"P-2 {where} {name}:{rel} hash {actual} != recorded")
                if listed != entry["source_sha256"]:
                    findings.append(f"P-2 {where} {name}:{rel} snapshot manifest lists {listed}")
        else:
            blob = git_blob(repos[entry["repository"]]["git_worktree"], entry["commit"], rel)
            if blob is None:
                findings.append(f"P-3 {where} {entry['commit'][:7]}:{rel} not found")
            elif sha256_bytes(blob) != entry["source_sha256"]:
                findings.append(f"P-3 {where} {entry['commit'][:7]}:{rel} hash {sha256_bytes(blob)} != recorded")

        for destination in destinations:
            if not (root / destination).is_file():
                findings.append(f"P-4 {where} destination missing: {destination}")
        if not (root / entry["record"]).is_file():
            findings.append(f"P-4 {where} record missing: {entry['record']}")

    if verify_snapshots:
        for name in sorted(snapshot_manifests):
            listed = snapshot_manifests[name]
            snap_root = Path(snapshots[name]["root"])
            present = {p.relative_to(snap_root).as_posix() for p in snap_root.rglob("*") if p.is_file()}
            for rel in sorted(set(listed) - present):
                findings.append(f"P-6 {name} missing file: {rel}")
            for rel in sorted(present - set(listed)):
                findings.append(f"P-6 {name} file not in manifest: {rel}")
            for rel in sorted(set(listed) & present):
                if sha256_file(snap_root / rel) != listed[rel]:
                    findings.append(f"P-6 {name} hash mismatch: {rel}")
                stats["snapshot_files_verified"] += 1

    return sorted(findings), stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KYRON_UNIFIED provenance checker")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="repository root (default: the repository containing this script)")
    parser.add_argument("--sources", type=Path, default=None,
                        help="sources file (default: <root>/docs/provenance/sources.json)")
    parser.add_argument("--verify-snapshots", action="store_true",
                        help="re-hash every snapshot file against its manifest (P-6)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    sources_path = args.sources or root / "docs" / "provenance" / "sources.json"
    if not root.is_dir() or not sources_path.is_file():
        print(f"error: root or sources file not found: {root}, {sources_path}", file=sys.stderr)
        return 2
    try:
        findings, stats = check(root, sources_path, args.verify_snapshots)
    except Exception as exc:  # internal error: report, never pass silently
        print(f"error: provenance check failed: {exc!r}", file=sys.stderr)
        return 2
    for finding in findings:
        print(finding)
    print(f"summary: {len(findings)} finding(s); {stats['entries']} manifest entr(y/ies); "
          f"{stats['snapshot_files_verified']} snapshot file(s) verified")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
