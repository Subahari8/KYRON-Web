"""SQLite file index tests (M5). Every test uses its own temporary database.

Rewritten from the intent of KYRON ``tests/test_sqlite_database.py`` (7485b60), whose
shared default database inside the repository made 4 source tests fail in clean checkouts.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shared.contracts.files import FileRecord, SearchResult
from shared.storage.file_index import FileIndex, FileIndexError

REPO_ROOT = Path(__file__).resolve().parents[3]


def _record(path: str, *, directory: bool = False, size: int = 10) -> FileRecord:
    name = path.rsplit("\\", 1)[-1]
    return FileRecord(
        name=name,
        path=path,
        parent=path.rsplit("\\", 1)[0],
        extension="" if directory else Path(name).suffix,
        size=size,
        modified_time=1_700_000_000.0,
        is_directory=directory,
    )


def test_missing_database_counts_zero_and_creates_nothing(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "sub" / "index.sqlite3")

    assert index.count() == 0
    assert index.search("x", 10) == ((), 0)
    assert not (tmp_path / "sub").exists()


def test_replace_all_round_trip_and_replaces_previous_contents(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "index.sqlite3")
    first = [_record(r"C:\a\Report.pdf"), _record(r"C:\a\Notes.txt")]

    assert index.replace_all(first) == 2
    assert index.search("report", 10) == ((first[0],), 1)
    assert index.replace_all([_record(r"C:\b\other.txt")]) == 1
    assert index.count() == 1
    assert index.search("report", 10) == ((), 0)


def test_search_is_case_insensitive_including_unicode(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "index.sqlite3")
    index.replace_all([_record(r"C:\a\Résumé FINAL.docx"), _record(r"C:\a\STRASSE.txt")])

    assert index.search("résumé", 10)[1] == 1
    assert index.search("RÉSUMÉ final", 10)[1] == 1
    assert index.search("straße".upper().casefold(), 10)[1] == 1


def test_search_limit_total_and_order(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "index.sqlite3")
    index.replace_all(
        [_record(rf"C:\a\report {i:02}.txt") for i in range(30)] + [_record(r"C:\a\reports", directory=True)],
    )

    records, total = index.search("report", 5)

    assert total == 31 and len(records) == 5
    assert all(not r.is_directory for r in records)  # files before folders
    assert [r.name for r in records] == [f"report {i:02}.txt" for i in range(5)]
    assert SearchResult(1, records, total).truncated is True


def test_blank_search_returns_nothing(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "index.sqlite3")
    index.replace_all([_record(r"C:\a\x.txt")])

    assert index.search("", 10) == ((), 0)


def test_remove_under_removes_only_that_folder(tmp_path: Path) -> None:
    index = FileIndex(tmp_path / "index.sqlite3")
    index.replace_all([
        _record(r"C:\a\b", directory=True),
        _record(r"C:\a\b\one.txt"),
        _record(r"C:\a\b\deep\two.txt"),
        _record(r"C:\a\bc\keep.txt"),
        _record(r"C:\a\keep.txt"),
    ])

    assert index.remove_under("C:\\a\\b\\") == 3
    assert sorted(r.name for r in index.search(".txt", 10)[0]) == ["keep.txt", "keep.txt"]


def test_unusable_path_raises_an_index_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(FileIndexError):
        FileIndex(blocker / "index.sqlite3").replace_all([])


def test_no_database_file_exists_inside_the_repository() -> None:
    found = [
        p for p in REPO_ROOT.rglob("*.sqlite3")
        if ".venv" not in p.parts and ".git" not in p.parts
    ]
    assert found == []
