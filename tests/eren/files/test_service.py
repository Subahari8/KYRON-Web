"""File discovery service tests (M5): folders, indexing thread, search, caps, stop, privacy.

Carries the intent of KYRON ``tests/test_indexer.py``, ``test_index_manager.py``,
``test_search.py``, ``test_search_service.py``, ``test_local_provider.py`` and
``test_base_provider.py`` (7485b60), each with an isolated temporary index.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.files.scanner import ScanReport
from eren.files.service import CAPPED, WORKER_NAME, FileDiscovery
from shared.contracts.files import FileRecord, IndexState
from tests.eren.execution.support import wait_for
from tests.eren.files.support import Recorder, discovery, make_tree, snapshot


@pytest.fixture
def services() -> Iterator[list[FileDiscovery]]:
    created: list[FileDiscovery] = []
    yield created
    for service in created:
        service.stop()


def _started(services: list[FileDiscovery], tmp_path: Path, **kwargs: object) -> tuple[FileDiscovery, Recorder]:
    service = discovery(tmp_path, **kwargs)
    recorder = Recorder()
    service.add_observer(recorder)
    services.append(service)
    service.start()
    assert wait_for(lambda: recorder.idle_with())
    return service, recorder


def _indexed(service: FileDiscovery, recorder: Recorder, folder: Path) -> None:
    service.add_folder(str(folder))
    assert wait_for(lambda: str(folder) in service.status().folders)
    recorder.statuses.clear()
    service.reindex()
    assert wait_for(lambda: recorder.idle_with() and service.status().indexed > 0)


def test_nothing_is_indexed_by_default(services: list[FileDiscovery], tmp_path: Path) -> None:
    service, recorder = _started(services, tmp_path)

    assert service.status().folders == () and service.status().indexed == 0
    service.reindex()
    assert wait_for(lambda: service.status().message == "Add a folder first.")
    assert not (tmp_path / "data" / "index.sqlite3").exists()


def test_add_folder_is_saved_and_reindex_builds_the_index(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    service, recorder = _started(services, tmp_path)

    _indexed(service, recorder, tmp_path / "tree")

    assert service.status().indexed == 8
    saved = json.loads((tmp_path / "data" / "folders.json").read_text(encoding="utf-8"))
    assert saved["folders"] == [str(tmp_path / "tree")]
    assert IndexState.INDEXING in [s.state for s in recorder.statuses]
    assert recorder.threads == {WORKER_NAME}


def test_folders_and_index_survive_a_restart(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    first, recorder = _started(services, tmp_path)
    _indexed(first, recorder, tmp_path / "tree")
    first.stop()

    second, _ = _started(services, tmp_path)

    assert wait_for(lambda: second.status().indexed == 8)
    assert second.status().folders == (str(tmp_path / "tree"),)


def test_refused_folders_give_a_message(services: list[FileDiscovery], tmp_path: Path) -> None:
    (tmp_path / "tree").mkdir()
    service, _ = _started(services, tmp_path)

    service.add_folder("C:\\")
    assert wait_for(lambda: (service.status().message or "").startswith("Whole drives"))
    service.add_folder(str(tmp_path / "tree"))
    assert wait_for(lambda: len(service.status().folders) == 1)
    service.add_folder(str(tmp_path / "tree"))
    assert wait_for(lambda: service.status().message == "That folder is already in the list.")
    assert len(service.status().folders) == 1


def test_remove_folder_removes_its_entries(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "a")
    make_tree(tmp_path / "b")
    service, recorder = _started(services, tmp_path)
    service.add_folder(str(tmp_path / "a"))
    _indexed(service, recorder, tmp_path / "b")
    assert service.status().indexed == 16

    service.remove_folder(str(tmp_path / "a"))

    assert wait_for(lambda: service.status().indexed == 8)
    assert service.status().folders == (str(tmp_path / "b"),)
    assert all(str(tmp_path / "b") in r.path for r in service.search(1, "report").records)


def test_search_caps_results_and_reports_the_total(services: list[FileDiscovery], tmp_path: Path) -> None:
    folder = tmp_path / "many"
    folder.mkdir()
    for i in range(30):
        (folder / f"report {i:02}.txt").write_text("x", encoding="utf-8")
    service, recorder = _started(services, tmp_path, result_cap=10)
    _indexed(service, recorder, folder)

    result = service.search(7, "  REPORT ")

    assert result.search_id == 7 and result.total == 30 and len(result.records) == 10
    assert result.truncated is True
    assert all(isinstance(r, FileRecord) for r in result.records)
    assert service.search(8, "zzz").total == 0


def test_index_cap_stops_indexing_and_says_so(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    service, recorder = _started(services, tmp_path, index_cap=3)

    _indexed(service, recorder, tmp_path / "tree")

    status = service.status()
    assert status.indexed == 3 and status.capped is True and status.message == CAPPED


def test_indexing_changes_no_user_file(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    before = snapshot(tmp_path / "tree")
    service, recorder = _started(services, tmp_path)

    _indexed(service, recorder, tmp_path / "tree")
    service.search(1, "report")

    assert snapshot(tmp_path / "tree") == before


def test_stop_during_a_scan_keeps_the_previous_index(services: list[FileDiscovery], tmp_path: Path) -> None:
    make_tree(tmp_path / "tree")
    entered = threading.Event()

    def slow_scan(folder: str, *, limit: int, report: ScanReport, should_stop: object) -> Iterator[FileRecord]:
        entered.set()
        while not should_stop():  # type: ignore[operator]
            threading.Event().wait(0.01)
        report.stopped = True
        yield from ()

    service, recorder = _started(services, tmp_path)
    _indexed(service, recorder, tmp_path / "tree")
    stopped = discovery(tmp_path, scanner=slow_scan)
    services.append(stopped)
    stopped.start()
    assert wait_for(lambda: stopped.status().indexed == 8)
    service.stop()

    stopped.reindex()
    assert entered.wait(5)
    stopped.stop()

    assert stopped.status().state is IndexState.STOPPED
    assert discovery(tmp_path).search(1, "report").total == 2  # previous index intact


def test_stop_returns_within_the_bound_even_if_a_scan_ignores_it(tmp_path: Path) -> None:
    release = threading.Event()
    entered = threading.Event()

    def stuck_scan(folder: str, **_kwargs: object) -> Iterator[FileRecord]:
        entered.set()
        release.wait(30)
        yield from ()

    (tmp_path / "tree").mkdir()
    service = discovery(tmp_path, scanner=stuck_scan, stop_timeout=0.2)
    service.start()
    service.add_folder(str(tmp_path / "tree"))
    assert wait_for(lambda: bool(service.status().folders))
    service.reindex()
    assert entered.wait(5)

    service.stop()

    assert service.status().state is IndexState.STOPPED
    release.set()


def test_requests_need_a_running_service(tmp_path: Path) -> None:
    service = discovery(tmp_path)

    assert service.add_folder("x") is False and service.reindex() is False
    service.start()
    service.stop()
    assert service.remove_folder("x") is False
    with pytest.raises(RuntimeError):
        service.start()
    with pytest.raises(ValueError):
        discovery(tmp_path, index_cap=0)


def test_a_raising_observer_does_not_stop_the_thread(services: list[FileDiscovery], tmp_path: Path) -> None:
    class Raising:
        def on_index_status(self, status: object) -> None:
            raise ValueError("listener bug")

        def on_search_result(self, result: object) -> None:
            raise ValueError("listener bug")

    make_tree(tmp_path / "tree")
    service = discovery(tmp_path)
    service.add_observer(Raising())
    services.append(service)
    service.start()
    service.add_folder(str(tmp_path / "tree"))
    service.reindex()

    assert wait_for(lambda: service.status().indexed == 8)
    service.notify_search(service.search(1, "report"))


def test_logs_never_contain_names_paths_or_search_text(
    services: list[FileDiscovery],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    make_tree(tmp_path / "SecretTreeName")
    with caplog.at_level(logging.DEBUG):
        service, recorder = _started(services, tmp_path)
        service.add_folder(str(tmp_path / "nope-PrivateMissing"))
        _indexed(service, recorder, tmp_path / "SecretTreeName")
        service.search(1, "Quarterly")

    text = caplog.text
    for secret in ("SecretTreeName", "PrivateMissing", "Quarterly", "Holiday", str(tmp_path)):
        assert secret not in text
