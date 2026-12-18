"""SY-003 (M14): one KYRON per user (FR-ST-10, -10a, -10b; T-08, T-08a, T-08b, T-15).

Lock and channel live under the test's temporary per-user folder, so a running KYRON is never reached.
"""

from __future__ import annotations

import ctypes
import getpass
import logging
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from ctypes import wintypes
from pathlib import Path

import pytest
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

import main as main_module
from desktop.system import single_instance as module
from desktop.system.single_instance import ANSWER, MESSAGE, SingleInstance
from tests.desktop.system.test_application_bootstrap import _patch_main
from tests.qt_app import APPLICATION

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def instances() -> Iterator[list[SingleInstance]]:
    made: list[SingleInstance] = []
    yield made
    for instance in made:
        instance.release()


def new(instances: list[SingleInstance]) -> SingleInstance:
    instances.append(SingleInstance())
    return instances[-1]


def pump(condition: Callable[[], bool], seconds: float = 3.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end and not condition():
        APPLICATION.processEvents()
        time.sleep(0.005)
    return condition()


def child(code: str, *, wait: bool = True) -> subprocess.Popen:
    script = ("import sys; from PyQt6.QtCore import QCoreApplication; app = QCoreApplication([])\n"
              "from desktop.system.single_instance import SingleInstance\n" + code)
    process = subprocess.Popen([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True)
    if wait:
        process.wait(30)
    return process


# -- T-08 the lock decides ------------------------------------------------------------------------


def test_t08_eight_starts_at_once_give_exactly_one_kyron() -> None:
    code = "i = SingleInstance(); print(i.acquire(), flush=True); sys.stdin.read()"
    starts = [child(code, wait=False) for _ in range(8)]
    try:
        assert sorted(p.stdout.readline().strip() for p in starts) == ["False"] * 7 + ["True"]
    finally:
        for process in starts:
            process.kill()
            process.wait(10)


def test_t08_a_crashed_kyron_does_not_block_the_next_start(instances) -> None:
    crashed = child("i = SingleInstance(); print(i.acquire(), flush=True); sys.stdin.read()", wait=False)
    assert crashed.stdout.readline().strip() == "True"
    first = new(instances)
    assert not first.acquire()
    crashed.kill()
    crashed.wait(10)
    assert first.acquire() and first.serve(lambda: None)


def test_t08_a_long_running_kyron_is_never_taken_over_by_age(instances) -> None:
    first, second = new(instances), new(instances)
    assert first.acquire()
    time.sleep(0.05)  # the lock goes stale only when its process is gone, never by age
    assert not second.acquire()


def test_t08_release_frees_lock_and_channel(instances) -> None:
    first, second = new(instances), new(instances)
    assert first.acquire() and first.serve(lambda: None) and not second.acquire()
    first.release()
    first.release()  # harmless
    assert second.acquire() and second.serve(lambda: None)


def test_t08_a_foreign_program_on_the_channel_name_does_not_matter(instances) -> None:
    first = new(instances)
    foreign = QLocalServer()
    assert foreign.listen(first.channel_name)
    try:
        assert first.acquire() and first.serve(lambda: None)
    finally:
        foreign.close()


def test_t08_second_start_shows_the_first(instances) -> None:
    first, shown = new(instances), []
    assert first.acquire() and first.serve(lambda: shown.append(1))
    process = child("i = SingleInstance(); assert not i.acquire(); print(i.ask_running_to_show())", wait=False)
    assert pump(lambda: process.poll() is not None, 20)
    assert process.stdout.read().strip() == "True" and shown == [1]


def test_t08_silent_first_instance_is_reported_within_the_limit(instances) -> None:
    first, second = new(instances), new(instances)
    assert first.acquire()  # holds the lock but never answers
    started = time.monotonic()
    assert not second.acquire() and not second.ask_running_to_show()
    assert 1.5 < time.monotonic() - started < 3.5


def test_an_unusable_folder_is_an_error_not_a_running_kyron(instances, isolated_local_app_data: Path) -> None:
    (isolated_local_app_data / "KYRON").write_bytes(b"a file, not a folder")
    with pytest.raises(OSError):
        new(instances).acquire()


# -- T-08a same user only -------------------------------------------------------------------------


def _access_list(channel: str) -> str:
    kernel, security = ctypes.WinDLL("kernel32"), ctypes.WinDLL("advapi32")
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    security.GetSecurityInfo.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.DWORD, *[ctypes.c_void_p] * 5]
    convert = security.ConvertSecurityDescriptorToStringSecurityDescriptorW
    convert.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR), ctypes.c_void_p]
    handle = kernel.CreateFileW("\\\\.\\pipe\\" + channel, 0x80000000 | 0x00020000, 0, None, 3, 0, None)
    descriptor, text = ctypes.c_void_p(), wintypes.LPWSTR()
    assert security.GetSecurityInfo(handle, 6, 4, None, None, None, None, ctypes.byref(descriptor)) == 0
    assert convert(descriptor, 1, 4, ctypes.byref(text), None)
    kernel.CloseHandle(handle)
    return str(text.value)


def test_t08a_the_real_access_list_holds_only_the_current_user(instances) -> None:
    first = new(instances)
    assert first.acquire() and first.serve(lambda: None)
    assert re.fullmatch(r"D:P?(?:AI)?\(A;;FA;;;S-1-5-21-[\d-]+\)", _access_list(first.channel_name))


def test_t08a_no_restriction_means_no_channel(instances, monkeypatch: pytest.MonkeyPatch) -> None:
    first = new(instances)
    assert first.acquire()
    monkeypatch.setattr(module.QLocalServer, "setSocketOptions", lambda self, options: None)
    assert not first.serve(lambda: None)
    probe = QLocalSocket()
    probe.connectToServer(first.channel_name)
    assert not probe.waitForConnected(200)


def test_t08a_the_name_is_a_fingerprint(instances) -> None:
    name = new(instances).channel_name
    assert re.fullmatch(r"KYRON-[0-9a-f]{32}", name) and getpass.getuser().lower() not in name.lower()


# -- T-08b one exact message ----------------------------------------------------------------------


def send(channel: str, data: bytes, done: Callable[[], bool], seconds: float = 2.0) -> bytes:
    client = QLocalSocket()
    client.connectToServer(channel)
    assert client.waitForConnected(1000)
    if data:
        client.write(data)
    client.flush()
    pump(done, seconds)
    received = bytes(client.readAll())
    client.abort()
    return received


def test_t08b_only_the_exact_message_is_accepted(instances, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    first, shown = new(instances), []
    assert MESSAGE == b"KYRON/1 SHOW\n" and len(MESSAGE) == 13
    assert first.acquire() and first.serve(lambda: shown.append(1))
    for count, bad in enumerate([b"show", b"KYRON/1 EXIT\n", MESSAGE + b"x", MESSAGE * 2, b"secretword" * 10_000, b"\xff\x00",
                                 b"", b"KYRON/1 SHOW"], start=1):
        answer = send(first.channel_name, bad, lambda: caplog.text.count("refused") >= count)
        assert answer == b"" and shown == [] and caplog.text.count("refused") == count, bad[:20]
    assert send(first.channel_name, MESSAGE, lambda: bool(shown)) in (b"", ANSWER) and shown == [1]
    assert "secretword" not in caplog.text and "EXIT" not in caplog.text and first.channel_name not in caplog.text


def test_t08b_a_split_message_still_works(instances) -> None:
    first, shown = new(instances), []
    assert first.acquire() and first.serve(lambda: shown.append(1))
    client = QLocalSocket()
    client.connectToServer(first.channel_name)
    assert client.waitForConnected(1000)
    client.write(MESSAGE[:5])
    client.flush()
    pump(lambda: False, 0.1)
    client.write(MESSAGE[5:])
    client.flush()
    assert pump(lambda: bool(shown))


# -- T-15 MP-1 clarification ----------------------------------------------------------------------


def test_t15_a_second_start_composes_nothing_and_returns_zero(monkeypatch, tmp_path, instances) -> None:
    first = new(instances)
    assert first.acquire()
    monkeypatch.setattr(SingleInstance, "ask_running_to_show", lambda self: True)
    recorded, app = _patch_main(monkeypatch, tmp_path)
    assert main_module.main([]) == 0
    assert recorded.order == ["QApplication"] and app.exec_calls == 0 and recorded.shutdown_calls == 0


def test_t15_a_silent_kyron_is_explained_and_returns_one(monkeypatch, tmp_path, instances) -> None:
    first, told = new(instances), []
    assert first.acquire()
    monkeypatch.setattr(SingleInstance, "ask_running_to_show", lambda self: False)
    monkeypatch.setattr(main_module, "tell_user", told.append)
    recorded, _ = _patch_main(monkeypatch, tmp_path)
    assert main_module.main([]) == 1 and recorded.order == ["QApplication"]
    assert told == [main_module.NO_ANSWER]


@pytest.mark.parametrize("failure", [{}, {"fail_startup": True}, {"fail_construction": True}])
def test_t15_main_releases_the_lock_on_every_path(monkeypatch, tmp_path, instances, failure: dict) -> None:
    _patch_main(monkeypatch, tmp_path, **failure)
    try:
        main_module.main([])
    except ValueError:
        assert "fail_construction" in failure
    assert new(instances).acquire()


def test_t15_second_start_touches_no_kyron_file(monkeypatch, tmp_path, instances, isolated_local_app_data: Path) -> None:
    first = new(instances)
    assert first.acquire()
    monkeypatch.setattr(SingleInstance, "ask_running_to_show", lambda self: True)
    main_module_app = _patch_main(monkeypatch, tmp_path)
    assert main_module.main([]) == 0 and main_module_app
    assert os.listdir(isolated_local_app_data / "KYRON") == ["kyron.lock"]
