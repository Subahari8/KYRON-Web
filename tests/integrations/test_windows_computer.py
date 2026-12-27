"""Web SY-1 to SY-4: startup entries in an invented registry. No test reads or changes the real one."""

from __future__ import annotations

import ast
import winreg as real
from pathlib import Path

import pytest

from integrations.windows import computer as module
from integrations.windows.computer import Entry, Network, WindowsComputer

USER, ALL = real.HKEY_CURRENT_USER, real.HKEY_LOCAL_MACHINE


class Key:
    def __init__(self, registry, root, path, may_write) -> None:
        self.registry, self.where, self.may_write = registry, (root, path.casefold()), may_write

    def __enter__(self):
        return self

    def __exit__(self, *_: object) -> None: ...


class Registry:
    """The few functions of ``winreg`` that are used, over a dictionary."""

    HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, KEY_READ, KEY_WOW64_64KEY, KEY_SET_VALUE, REG_BINARY = USER, ALL, real.KEY_READ, real.KEY_WOW64_64KEY, real.KEY_SET_VALUE, real.REG_BINARY

    def __init__(self) -> None:
        self.values: dict[tuple[int, str], dict[str, object]] = {}
        self.written: list[tuple[int, str, str, bytes]] = []
        self.refuses = False

    def put(self, root: int, path: str, **values: object) -> None:
        self.values.setdefault((root, path.casefold()), {}).update(values)

    def OpenKey(self, root, path, _, access):
        if (root, path.casefold()) not in self.values and not self._below(root, path):
            raise FileNotFoundError
        return Key(self, root, path, False)

    def CreateKeyEx(self, root, path, _, access):
        if self.refuses:
            raise PermissionError
        self.values.setdefault((root, path.casefold()), {})
        return Key(self, root, path, True)

    def _below(self, root, path):
        start = path.casefold() + "\\"
        return sorted({name[len(start):].partition("\\")[0] for one, name in self.values if one == root and name.startswith(start)})

    def QueryInfoKey(self, key):
        return len(self._below(*key.where)), len(self.values.get(key.where, {})), 0

    def EnumValue(self, key, number):
        name, value = list(self.values[key.where].items())[number]
        return name, value, 0

    def EnumKey(self, key, number):
        return self._below(*key.where)[number]

    def SetValueEx(self, key, name, _, kind, value):
        assert key.may_write and kind == real.REG_BINARY
        self.values[key.where][name] = value
        self.written.append((*key.where, name, value))


@pytest.fixture
def made(monkeypatch, tmp_path):
    registry = Registry()
    monkeypatch.setattr(module, "winreg", registry)
    monkeypatch.setenv("APPDATA", str(tmp_path / "user"))
    monkeypatch.setenv("ProgramData", str(tmp_path / "all"))
    folder = tmp_path / "user" / module._STARTUP
    folder.mkdir(parents=True)
    (folder / "Radio.lnk").write_bytes(b"x")
    (folder / "desktop.ini").write_bytes(b"x")
    registry.put(USER, module._RUN, Zebra="C:\\secret\\zebra.exe --token 5", Quiet="q.exe")
    registry.put(ALL, module._RUN, Driver="d.exe")
    registry.put(USER, rf"{module._APPROVED}\Run", Quiet=bytes((3, *[0] * 11)))
    registry.put(USER, rf"{module._STORE}\Invented.Notes_123\NotesTask", State=2)
    registry.put(USER, rf"{module._STORE}\Invented.Mail_123\Task", State=1, Other=5)
    windows = WindowsComputer()
    windows._locked = False
    windows.registry, windows.folder = registry, folder
    return windows


def entries(made) -> dict[str, Entry]:
    return {one.shown.capitalize(): one for one in made.entries()}


def test_everything_that_starts_is_listed_without_its_command(made):
    found = entries(made)
    assert {name: (one.place, one.on, one.own) for name, one in found.items()} == {
        "Zebra": ("run", True, True), "Quiet": ("run", False, True), "Radio": ("folder", True, True), "Driver": ("all", True, False), "Notes": ("store", True, False), "Mail": ("store", False, False)}
    assert "secret" not in repr(found) and "token" not in repr(found)


def test_an_own_entry_is_switched_like_task_manager_does_it_and_back(made):
    assert made.switch(entries(made)["Zebra"], False)
    root, path, name, value = made.registry.written[-1]
    assert (root, path, name, len(value), value[0]) == (USER, rf"{module._APPROVED}\Run".casefold(), "Zebra", 12, 3) and any(value[4:])
    assert not entries(made)["Zebra"].on and made.switch(entries(made)["Zebra"], True) and entries(made)["Zebra"].on
    assert made.switch(entries(made)["Radio"], False) and made.registry.written[-1][1].endswith("startupfolder") and made.registry.written[-1][2] == "Radio.lnk"
    assert made.registry.values[USER, module._RUN.casefold()] == {"Zebra": "C:\\secret\\zebra.exe --token 5", "Quiet": "q.exe"} and (made.folder / "Radio.lnk").exists()


@pytest.mark.parametrize("name", ["Driver", "Notes"])
def test_what_is_not_the_users_is_never_switched(made, name):
    assert not made.switch(entries(made)[name], False) and made.registry.written == []


def test_an_entry_that_has_changed_or_gone_is_not_switched(made):
    before = entries(made)["Zebra"]
    made.registry.put(USER, module._RUN, Zebra="another.exe")
    assert not made.switch(before, False)
    made.registry.values[USER, module._RUN.casefold()].pop("Zebra")
    assert not made.switch(before, False) and made.registry.written == []
    made.registry.refuses = True
    assert not made.switch(entries(made)["Radio"], False)


def test_in_tests_the_real_computer_is_locked():
    locked = WindowsComputer()
    assert locked.drives() == () and locked.entries() == () and locked.network() == Network() and not locked.show("storage")
    with pytest.raises(KeyError):
        locked.show("ms-settings:privacy")


def test_only_one_place_is_ever_written_and_nothing_is_removed():
    text = Path(module.__file__).read_text(encoding="utf-8")
    calls = [node.func.attr for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
    assert calls.count("SetValueEx") == 1 and calls.count("CreateKeyEx") == 1 and calls.count("startfile") == 1
    for word in ("DeleteValue", "DeleteKey", "subprocess", "os.remove", "unlink", "os.system", "socket", "urllib"):
        assert word not in text, word
