"""File discovery service tests (M5): folders, indexing thread, search, caps, stop, privacy.

Carries the intent of KYRON ``tests/test_indexer.py``, ``test_index_manager.py``,
``test_search.py``, ``test_search_service.py``, ``test_local_provider.py`` and
``test_base_provider.py`` (7485b60), each with an isolated temporary index.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from eren.files.folders import FolderStore
from eren.files.scanner import ScanReport
from eren.files.service import CAPPED, WORKER_NAME, FileDiscovery
from shared.contracts.files import FileRecord, IndexState
from shared.storage.file_index import FileIndex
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


# -- the shutdown begins (KYRON Web M1 step 4) ----------------------------------------------------------------


def _ready(services: list[FileDiscovery], tmp_path: Path, **kwargs: object) -> FileDiscovery:
    """A running service with one indexed folder; later scans use ``kwargs['scanner']`` if given."""
    make_tree(tmp_path / "tree")
    (tmp_path / "second").mkdir()
    first, recorder = _started([], tmp_path)
    _indexed(first, recorder, tmp_path / "tree")
    first.stop()
    service, _ = _started(services, tmp_path, **kwargs)
    assert wait_for(lambda: service.status().indexed == 8)
    return service


def _saved(tmp_path: Path) -> tuple[bytes, int]:
    """The folder list on disk and the number of index entries."""
    return (tmp_path / "data" / "folders.json").read_bytes(), FileIndex(tmp_path / "data" / "index.sqlite3").count()


def test_waiting_jobs_are_dropped_when_the_shutdown_begins(services: list[FileDiscovery], tmp_path: Path) -> None:
    entered, release = threading.Event(), threading.Event()
    scans: list[str] = []

    def slow_scan(folder: str, **_kwargs: object) -> Iterator[FileRecord]:
        scans.append(folder)
        entered.set()
        release.wait(10)
        yield from ()

    service = _ready(services, tmp_path, scanner=slow_scan)
    before = _saved(tmp_path)
    service.reindex()
    assert entered.wait(5)
    assert service.add_folder(str(tmp_path / "second")) and service.remove_folder(str(tmp_path / "tree"))
    assert service.reindex()  # three jobs wait behind the running one

    service.begin_stop()
    release.set()
    service.stop()

    assert _saved(tmp_path) == before and len(scans) == 1  # the waiting re-index never began
    assert not [t for t in threading.enumerate() if t.name == WORKER_NAME and t.is_alive()]


def test_a_scan_that_ends_after_the_shutdown_began_does_not_replace_the_index(
    services: list[FileDiscovery], tmp_path: Path
) -> None:
    """The scan itself did not notice the shutdown: it delivers a complete, different result."""
    entered, release = threading.Event(), threading.Event()

    def unaware_scan(folder: str, **_kwargs: object) -> Iterator[FileRecord]:
        yield FileRecord("invented.txt", folder + "\\invented.txt", folder, ".txt", 1, 1.0, False)
        entered.set()
        release.wait(10)

    service = _ready(services, tmp_path, scanner=unaware_scan)
    before = _saved(tmp_path)
    service.reindex()
    assert entered.wait(5)
    service.begin_stop()
    release.set()
    service.stop()

    assert _saved(tmp_path) == before
    assert service.search(1, "report").total == 2 and service.search(2, "invented").total == 0


def test_a_running_scan_ends_at_once_when_the_shutdown_begins(services: list[FileDiscovery], tmp_path: Path) -> None:
    entered = threading.Event()

    def endless_scan(folder: str, *, should_stop: Callable[[], bool], report: ScanReport,
                     **_kwargs: object) -> Iterator[FileRecord]:
        entered.set()
        while not should_stop():
            threading.Event().wait(0.005)
        report.stopped = True
        yield from ()

    service = _ready(services, tmp_path, scanner=endless_scan)
    before = _saved(tmp_path)
    service.reindex()
    assert entered.wait(5)

    service.begin_stop()  # without stop()

    assert wait_for(lambda: not [t for t in threading.enumerate() if t.name == WORKER_NAME and t.is_alive()])
    assert _saved(tmp_path) == before


def test_a_folder_being_checked_is_not_saved_after_the_shutdown_began(
    services: list[FileDiscovery], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered, release = threading.Event(), threading.Event()

    def slow_check(folder: str) -> str:
        entered.set()
        release.wait(10)
        return folder

    service = _ready(services, tmp_path)
    before = _saved(tmp_path)
    monkeypatch.setattr("eren.files.service.validate_folder", slow_check)
    service.add_folder(str(tmp_path / "second"))
    assert entered.wait(5)
    service.begin_stop()
    release.set()
    service.stop()

    assert _saved(tmp_path) == before and service.status().folders == (str(tmp_path / "tree"),)


def test_a_removal_already_being_saved_is_finished_completely(
    services: list[FileDiscovery], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stopping between its two writes would leave index entries of a folder that is no longer listed."""
    entered, release, real = threading.Event(), threading.Event(), FolderStore.save

    def slow_save(self: FolderStore, folders: tuple[str, ...]) -> None:
        entered.set()
        release.wait(10)
        real(self, folders)

    service = _ready(services, tmp_path)
    monkeypatch.setattr(FolderStore, "save", slow_save)
    service.remove_folder(str(tmp_path / "tree"))
    assert entered.wait(5)
    service.begin_stop()
    release.set()
    service.stop()

    folders, entries = _saved(tmp_path)
    assert json.loads(folders)["folders"] == [] and entries == 0


def test_an_index_write_in_progress_is_finished_and_waited_for(
    services: list[FileDiscovery], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered, release, real = threading.Event(), threading.Event(), FileIndex.replace_all

    def slow_write(self: FileIndex, records: list[FileRecord]) -> int:
        entered.set()
        release.wait(10)
        return real(self, records)

    service = _ready(services, tmp_path)
    (tmp_path / "tree" / "invented new.txt").write_text("invented")
    monkeypatch.setattr(FileIndex, "replace_all", slow_write)
    service.reindex()
    assert entered.wait(5)
    stopping = threading.Thread(target=service.stop)
    stopping.start()
    stopping.join(0.3)
    assert stopping.is_alive()  # it waits for the write
    release.set()
    stopping.join(5)

    assert not stopping.is_alive() and _saved(tmp_path)[1] == 9


def test_a_program_that_dies_inside_the_index_write_keeps_the_previous_index(
    services: list[FileDiscovery], tmp_path: Path
) -> None:
    """Why no write is cut off by force, and what happens if Windows does it: SQLite undoes the half write."""
    service = _ready(services, tmp_path)
    service.stop()
    script = """
import os, sqlite3, sys
from pathlib import Path
from shared.contracts.files import FileRecord
from shared.storage import file_index
real, steps = sqlite3.connect, []
def connect(*args, **kwargs):
    connection = real(*args, **kwargs)
    connection.execute("PRAGMA cache_size = 5")  # so that the half write really reaches the file
    def step():
        steps.append(1)
        if len(steps) == 60000:
            print("DIED INSIDE", connection.in_transaction, flush=True)
            os._exit(9)
    connection.set_progress_handler(step, 1)
    return connection
file_index.sqlite3.connect = connect
records = [FileRecord(f"invented {n}", f"C:/invented/{n}", "C:/invented", "", 0, 0.0, False) for n in range(20000)]
file_index.FileIndex(Path(sys.argv[1])).replace_all(records)
"""
    result = subprocess.run([sys.executable, "-B", "-c", script, str(tmp_path / "data" / "index.sqlite3")],
                            cwd=Path(__file__).resolve().parents[3], capture_output=True, text=True, timeout=60)

    assert result.returncode == 9 and "DIED INSIDE True" in result.stdout, result.stdout + result.stderr
    assert (tmp_path / "data" / "index.sqlite3-journal").exists()
    assert _saved(tmp_path)[1] == 8 and discovery(tmp_path).search(1, "report").total == 2


def test_nothing_is_accepted_after_the_shutdown_began_and_repeating_it_is_harmless(
    services: list[FileDiscovery], tmp_path: Path
) -> None:
    service = _ready(services, tmp_path)
    before = _saved(tmp_path)
    for _ in range(3):
        service.begin_stop()
    assert service.add_folder(str(tmp_path / "second")) is False
    assert service.remove_folder(str(tmp_path / "tree")) is False and service.reindex() is False
    callers = [threading.Thread(target=service.stop) for _ in range(5)]
    for caller in callers:
        caller.start()
    for caller in callers:
        caller.join(5)

    assert service.status().state is IndexState.STOPPED and _saved(tmp_path) == before


def test_an_unusable_index_does_not_hide_the_folder_list(services: list[FileDiscovery], tmp_path: Path) -> None:
    """Otherwise the next added folder would replace the whole list."""
    for name in ("first", "second"):
        (tmp_path / name).mkdir()
    (tmp_path / "data").mkdir()
    FolderStore(tmp_path / "data" / "folders.json").save((str(tmp_path / "first"),))
    (tmp_path / "data" / "index.sqlite3").write_bytes(b"invented damage" * 100)
    service = discovery(tmp_path)
    services.append(service)
    service.start()
    assert wait_for(lambda: service.status().message is not None)

    service.add_folder(str(tmp_path / "second"))

    assert wait_for(lambda: len(service.status().folders) == 2)
    assert FolderStore(tmp_path / "data" / "folders.json").load() == (str(tmp_path / "first"), str(tmp_path / "second"))
