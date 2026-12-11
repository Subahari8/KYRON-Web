"""Facade + file discovery (M5): searches on the request worker, requests return immediately, stop order."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.core.contracts import ErenUnavailableError, IndexState, InvalidRequestError
from eren.core.facade import WORKER_NAME, ErenFacade, create_default_facade
from eren.files.scanner import ScanReport
from eren.files.service import WORKER_NAME as INDEX_WORKER
from shared.contracts.files import FileRecord
from tests.eren.execution.support import wait_for
from tests.eren.files.support import Recorder, discovery, make_tree


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def _facade(facades: list[ErenFacade], tmp_path: Path, **kwargs: object) -> tuple[ErenFacade, Recorder]:
    facade = ErenFacade(lambda: None, files=discovery(tmp_path, **kwargs))  # type: ignore[arg-type]
    recorder = Recorder()
    facade.add_file_observer(recorder)
    facades.append(facade)
    facade.start()
    assert wait_for(lambda: recorder.idle_with())
    return facade, recorder


def test_search_runs_on_the_request_worker_and_reaches_observers(facades: list[ErenFacade], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    facade, recorder = _facade(facades, tmp_path)
    facade.add_index_folder(str(tmp_path / "tree"))
    assert wait_for(lambda: bool(facade.file_status().folders))
    facade.reindex_files()
    assert wait_for(lambda: facade.file_status().indexed == 8)
    recorder.threads.clear()

    search_id = facade.search_files("holiday")

    assert recorder.result_event.wait(5)
    result = recorder.results[0]
    assert result.search_id == search_id and result.total == 1
    assert result.records[0].name == "Holiday Photo.jpg"
    assert recorder.threads == {WORKER_NAME}


def test_search_is_answered_while_a_reindex_is_blocked(facades: list[ErenFacade], tmp_path: Path) -> None:
    entered, release = threading.Event(), threading.Event()

    def blocked_scan(folder: str, *, limit: int, report: ScanReport, should_stop: object) -> Iterator[FileRecord]:
        entered.set()
        release.wait(30)
        yield from ()

    (tmp_path / "tree").mkdir()
    facade, recorder = _facade(facades, tmp_path, scanner=blocked_scan)
    facade.add_index_folder(str(tmp_path / "tree"))
    assert wait_for(lambda: bool(facade.file_status().folders))
    facade.reindex_files()
    assert entered.wait(5)

    facade.search_files("anything")

    assert recorder.result_event.wait(2)
    assert facade.file_status().state is IndexState.INDEXING
    release.set()


@pytest.mark.parametrize("query", ["", "   ", "x" * 2001])
def test_invalid_search_text_is_refused(facades: list[ErenFacade], tmp_path: Path, query: str) -> None:
    facade, _ = _facade(facades, tmp_path)

    with pytest.raises(InvalidRequestError):
        facade.search_files(query)


def test_search_needs_a_running_facade_with_file_discovery(tmp_path: Path) -> None:
    with pytest.raises(ErenUnavailableError):
        ErenFacade(lambda: None, files=discovery(tmp_path)).search_files("x")  # type: ignore[arg-type]
    plain = ErenFacade(lambda: None)  # type: ignore[arg-type]
    assert plain.file_status().state is IndexState.NOT_STARTED
    assert plain.add_index_folder("x") is False and plain.reindex_files() is False
    assert plain.remove_index_folder("x") is False


def test_default_facade_keeps_file_data_in_the_per_user_folder(isolated_local_app_data: Path, tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    facade = create_default_facade()
    facade.start()
    try:
        facade.add_index_folder(str(tmp_path / "tree"))
        assert wait_for(lambda: bool(facade.file_status().folders))
        facade.reindex_files()
        assert wait_for(lambda: facade.file_status().indexed == 8)
    finally:
        facade.stop()

    files = isolated_local_app_data / "KYRON" / "files"
    assert (files / "folders.json").exists() and (files / "index.sqlite3").exists()


def test_stop_ends_the_indexing_thread(tmp_path: Path) -> None:
    facade = create_default_facade(files_root=tmp_path / "files")
    facade.start()
    assert any(t.name == INDEX_WORKER and t.is_alive() for t in threading.enumerate())

    facade.stop()

    assert not any(t.name == INDEX_WORKER and t.is_alive() for t in threading.enumerate())
    assert facade.file_status().state is IndexState.STOPPED
