"""KYRON Web V1, M1 step 1: with the guard on, file search never reaches the original KYRON's folders."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from eren.files import folders as folders_module
from eren.files.folders import FORMAT, FolderError, validate_folder
from eren.files.service import FileDiscovery
from tests.eren.execution.support import wait_for
from tests.eren.files.support import Recorder, discovery, make_tree


@pytest.fixture
def original() -> Path:
    folder = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    make_tree(folder)
    return folder


@pytest.fixture
def guarded(monkeypatch: pytest.MonkeyPatch) -> None:
    """File search as if the guard were on; the real one could not be turned off again."""
    monkeypatch.setattr(folders_module, "guard_is_active", lambda: True)


def started(tmp_path: Path, **kwargs: object) -> tuple[FileDiscovery, Recorder]:
    service, recorder = discovery(tmp_path, **kwargs), Recorder()
    service.add_observer(recorder)
    service.start()
    assert wait_for(lambda: recorder.idle_with())
    return service, recorder


def test_original_folders_and_folders_around_them_cannot_be_added(guarded, original):
    for folder in (original, original / "Docs", original.parent, r"C:\Dev\KYRON_UNIFIED", r"C:\Dev"):
        with pytest.raises(FolderError) as caught:
            validate_folder(str(folder))
        assert "original KYRON" in str(caught.value) and str(folder) not in str(caught.value)


def test_a_folder_that_cannot_be_verified_cannot_be_added(guarded):
    with pytest.raises(FolderError):
        validate_folder(r"\\server\share\folder")


def test_other_folders_still_work(guarded, tmp_path):
    make_tree(tmp_path / "mine")
    assert validate_folder(str(tmp_path / "mine")) == str(tmp_path / "mine")


def test_the_user_is_told_and_nothing_is_saved(guarded, original, tmp_path):
    service, _ = started(tmp_path)
    try:
        service.add_folder(str(original))
        assert wait_for(lambda: "original KYRON" in (service.status().message or ""))
        assert service.status().folders == () and not (tmp_path / "data" / "folders.json").exists()
    finally:
        service.stop()


def test_a_saved_list_with_an_original_folder_is_never_scanned(guarded, original, tmp_path):
    make_tree(tmp_path / "mine")
    (tmp_path / "data").mkdir()
    saved = {"format": FORMAT, "folders": [str(tmp_path / "mine"), str(original)]}
    (tmp_path / "data" / "folders.json").write_text(json.dumps(saved), encoding="utf-8")
    scanned: list[str] = []

    def scanner(folder: str, **kwargs: object) -> list[object]:
        scanned.append(folder)
        return []

    service, _ = started(tmp_path, scanner=scanner)
    try:
        service.reindex()
        assert wait_for(lambda: "original KYRON" in (service.status().message or ""))
        assert scanned == []
    finally:
        service.stop()


def test_without_the_guard_nothing_changes(original):
    assert validate_folder(str(original)) == str(original)
