# Provenance Manifest Format and Checker Rules

Phase 0 step 0.8 (decisions L-1 to L-3). Machine-readable counterpart of the Markdown records in `docs/provenance/` (Blueprint Revision 2.2 §0.2).

## Files

- `provenance_manifest.json` — one entry per source file.
- `sources.json` — snapshot roots, the expected SHA-256 of each snapshot manifest, and the read-only Git locations with their allowed commits. The locations are machine-specific; override them with `--sources`.

## Manifest

```
{
  "format": "kyron-provenance-manifest",
  "format_version": 1,
  "entries": [
    {
      "record": "docs/provenance/<group>.md",
      "repository": "KYRON" | "ErenAI",
      "source_kind": "commit" | "snapshot",
      "commit": "<full 40-hex commit>",
      "snapshot": "S-ERN-1" | "S-KYR-1",
      "source_path": "<path relative to the repository or snapshot root, forward slashes>",
      "source_sha256": "<64 hex>",
      "destinations": ["<repository-relative path>"],
      "action": "reuse" | "rewrite" | "combine" | "split" | "exclude"
    }
  ]
}
```

- `commit` is used with `source_kind = "commit"`, and `snapshot` with `source_kind = "snapshot"`.
- `destinations` is empty for `exclude`, and non-empty otherwise.
- A combined module has several entries with the same destination and record.

## Checker — `tools/provenance_check.py [--root PATH] [--sources FILE] [--verify-snapshots]`

| ID | Check |
|---|---|
| P-1 | Manifest and `sources.json` are well-formed: required fields, allowed values, 64-hex hashes, an allowed commit, a known snapshot |
| P-2 | Snapshot sources: the file exists in the snapshot; its SHA-256 equals `source_sha256`; the snapshot manifest lists the same path with the same hash |
| P-3 | Commit sources: the blob `<commit>:<source_path>`, read with `git cat-file`, has SHA-256 `source_sha256` |
| P-4 | Every destination and the `record` file exist in the repository |
| P-5 | Each snapshot manifest's own SHA-256 equals `manifest_sha256` (always checked) |
| P-6 | `--verify-snapshots`: every snapshot file is re-hashed against its manifest; missing and unlisted files are reported (Blueprint §0.3: end of Phase 0, before Phase 1) |

**Exit codes:** 0 no findings, 1 findings, 2 usage or internal error. The checker reads only. It never repairs, rewrites or regenerates a snapshot, a manifest or a record (Blueprint §0.3 item 6).

**Source locations:** ErenAI commit sources are read from the snapshot copy of ErenAI's `.git` (S-ERN-1), never from the original repository.
