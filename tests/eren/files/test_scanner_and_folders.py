"""Scanner and folder-list tests (M5): metadata only, links never followed, read-only.

Scanner intent carried from KYRON ``tests/test_scanner.py`` (7485b60).
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest

from eren.files.folders import FolderError, FolderStore, default_files_root, validate_folder
from eren.files.scanner import ScanReport, _is_link, scan
from tests.eren.files.support import make_tree, snapshot

REPO_ROOT = Path(__file__).resolve().parents[3]


def _names(root: Path, **kwargs: object) -> tuple[list[str], ScanReport]:
    report = ScanReport()
    names = [r.name for r in scan(str(root), limit=kwargs.pop("limit", 1000), report=report, **kwargs)]  # type: ignore[arg-type]
    return names, report


def test_scan_yields_metadata_for_files_and_folders(tmp_path: Path) -> None:
    files = make_tree(tmp_path)
    report = ScanReport()

    records = {r.name: r for r in scan(str(tmp_path), limit=1000, report=report)}

    assert set(records) == {"Docs", "Pictures", "Archive", "2025", "Quarterly Report.pdf", "notes.txt",
                            "Holiday Photo.jpg", "old report.docx"}
    pdf = records["Quarterly Report.pdf"]
    assert pdf.path == str(files["report"]) and pdf.parent == str(files["report"].parent)
    assert pdf.extension == ".pdf" and pdf.size == files["report"].stat().st_size
    assert pdf.is_directory is False
    assert records["Docs"].is_directory is True and records["Docs"].size == 0
    assert report.scanned == 8 and not report.capped


def test_directories_come_before_their_contents(tmp_path: Path) -> None:
    make_tree(tmp_path)

    names, _ = _names(tmp_path)

    assert names.index("Docs") < names.index("notes.txt")
    assert names.index("Archive") < names.index("old report.docx")


def test_scanning_changes_nothing(tmp_path: Path) -> None:
    make_tree(tmp_path)
    before = snapshot(tmp_path)

    list(scan(str(tmp_path), limit=1000, report=ScanReport()))

    assert snapshot(tmp_path) == before


def test_junctions_are_never_followed(tmp_path: Path) -> None:
    import _winapi

    target = tmp_path / "outside"
    (target / "secret").mkdir(parents=True)
    (target / "secret" / "hidden.txt").write_text("x", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    (root / "visible.txt").write_text("x", encoding="utf-8")
    _winapi.CreateJunction(str(target), str(root / "link"))

    names, report = _names(root)

    assert names == ["visible.txt"]
    assert report.skipped_links == 1


def test_symbolic_links_are_never_followed() -> None:
    class Entry:
        def is_symlink(self) -> bool:
            return True

        def is_junction(self) -> bool:
            return False

    class Broken:
        def is_symlink(self) -> bool:
            raise OSError("unreadable")

        def is_junction(self) -> bool:
            return False

    assert _is_link(Entry()) is True  # type: ignore[arg-type]
    assert _is_link(Broken()) is True  # type: ignore[arg-type]


def test_cap_and_stop_request(tmp_path: Path) -> None:
    make_tree(tmp_path)

    capped, report = _names(tmp_path, limit=3)
    assert len(capped) == 3 and report.capped is True

    stopped, report = _names(tmp_path, should_stop=lambda: True)
    assert stopped == [] and report.stopped is True


def test_system_folders_and_missing_folders(tmp_path: Path) -> None:
    (tmp_path / "$Recycle.Bin" / "x").mkdir(parents=True)
    (tmp_path / "System Volume Information").mkdir()
    (tmp_path / "kept.txt").write_text("x", encoding="utf-8")

    names, _ = _names(tmp_path)
    assert names == ["kept.txt"]

    missing, report = _names(tmp_path / "missing")
    assert missing == [] and report.unreadable == 1


def test_overlapping_folders_are_not_listed_twice(tmp_path: Path) -> None:
    make_tree(tmp_path)
    report = ScanReport()

    names = [r.path for folder in (str(tmp_path), str(tmp_path / "Docs"))
             for r in scan(folder, limit=1000, report=report)]

    assert len(names) == len(set(names))


def test_scanner_source_has_no_modifying_or_opening_calls() -> None:
    # Path/shutil-style method names; "remove" and "replace" are checked on os.* below because
    # list.remove and dataclasses.replace are legitimate.
    forbidden = {"open", "unlink", "rmdir", "rmtree", "rename", "move", "copy", "copy2",
                 "startfile", "system", "utime", "chmod", "write_text", "write_bytes", "touch", "mkdir"}
    os_forbidden = {"remove", "unlink", "rmdir", "removedirs", "rename", "replace", "startfile", "system", "utime",
                    "chmod", "truncate"}
    for name in ("scanner.py", "service.py"):
        tree = ast.parse((REPO_ROOT / "eren" / "files" / name).read_text(encoding="utf-8"))
        calls = {
            getattr(node.func, "attr", None) or getattr(node.func, "id", None)
            for node in ast.walk(tree) if isinstance(node, ast.Call)
        }
        os_replace = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in os_forbidden
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "os"
        ]
        assert os_replace == [], name
        imports = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imports |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert forbidden.isdisjoint(calls), (name, forbidden & calls)
        assert {"shutil", "subprocess", "ctypes"}.isdisjoint(imports), name


# -- folders -----------------------------------------------------------------


def test_validate_folder(tmp_path: Path) -> None:
    assert validate_folder(str(tmp_path)) == os.path.normpath(str(tmp_path))
    for bad, message in (("", "No folder"), ("relative\\path", "full path"), (str(tmp_path / "nope"), "does not exist"),
                         ("C:\\", "Whole drives")):
        with pytest.raises(FolderError, match=message):
            validate_folder(bad)


def test_linked_folders_are_refused(tmp_path: Path) -> None:
    import _winapi

    target = tmp_path / "target"
    target.mkdir()
    _winapi.CreateJunction(str(target), str(tmp_path / "junction"))

    with pytest.raises(FolderError, match="Linked"):
        validate_folder(str(tmp_path / "junction"))


def test_folder_errors_never_contain_the_path(tmp_path: Path) -> None:
    secret = tmp_path / "PrivateFolderName"
    with pytest.raises(FolderError) as raised:
        validate_folder(str(secret))
    assert "PrivateFolderName" not in str(raised.value)


def test_folder_store_round_trip_default_empty_and_corrupt(tmp_path: Path) -> None:
    store = FolderStore(tmp_path / "folders.json")
    assert store.load() == ()

    store.save(("C:\\a", "C:\\b"))
    assert store.load() == ("C:\\a", "C:\\b")

    (tmp_path / "folders.json").write_text("{ broken", encoding="utf-8")
    assert store.load() == ()
    assert (tmp_path / "folders.corrupt").exists() and not (tmp_path / "folders.json").exists()


def test_default_location_is_the_per_user_data_folder(isolated_local_app_data: Path) -> None:
    assert default_files_root() == isolated_local_app_data / "KYRON" / "files"
