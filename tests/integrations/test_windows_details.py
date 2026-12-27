"""Web SY-6 to SY-10: what is read about this computer. No test reads or changes the real one."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from integrations.windows import details as module
from integrations.windows.details import PAGES, TOOLS, Details, Power, WindowsDetails


def test_in_tests_the_real_computer_is_locked():
    locked = WindowsDetails()
    assert locked.read() == Details() and locked.power() == Power() and not locked.use_plan("381b4222-f694-41f0-9685-ff5bb260df2e") and not locked.open_tool("terminal") and not locked.open_tool("settings")
    with pytest.raises(KeyError):
        locked.open_tool("cmd")


def test_nothing_is_written_and_only_fixed_windows_are_opened():
    text = Path(module.__file__).read_text(encoding="utf-8")
    calls = [node.func.attr for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
    assert calls.count("startfile") == 1 and calls.count("PowerSetActiveScheme") == 1 and "os.startfile(target)" in text  # without arguments and without "run as"
    for word in ("CreateKey", "SetValue", "DeleteKey", "DeleteValue", "KEY_WRITE", "KEY_SET_VALUE", "subprocess", "runas", "PowerWrite", "SHEmptyRecycleBin", "unlink", "socket", "urllib"):
        assert word not in text, word
    assert set(TOOLS) & set(PAGES) == set() and all(path.startswith("System32\\") and " " not in path and ".." not in path for path in TOOLS.values())


def test_a_plan_that_is_not_there_is_never_used(monkeypatch):
    windows = WindowsDetails()
    windows._locked = False
    monkeypatch.setattr(windows, "power", lambda: Power((module.PowerPlan("a", "A", True),)))
    monkeypatch.setattr(module.ctypes, "WinDLL", lambda *_: (_ for _ in ()).throw(AssertionError("Windows was called")))
    assert not windows.use_plan("b")


def test_the_registry_is_read_as_it_is(monkeypatch):
    known = {module._VERSION: {"currentbuild": "26300", "productname": "Windows 10 Pro", "displayversion": "26H2"},
             rf"{module._CLASSES}\{module._KINDS['Network']}\0001": {"driverdesc": "Virtual", "driverversion": "9", "driverdate": "1-1-2027", "providername": "X", "characteristics": 1},
             rf"{module._CLASSES}\{module._KINDS['Network']}\0002": {"driverdesc": " Real  Card ", "driverversion": "1.2", "driverdate": "4-7-2026", "providername": "X", "characteristics": 0x84},
             rf"{module._CLASSES}\{module._KINDS['Network']}\0003": {"driverdesc": "Basic", "driverversion": "3", "driverdate": "1-1-2027", "providername": "Microsoft", "characteristics": 4},
             rf"{module._PACKAGES}\Packages\Package_for_KB1": {"currentstate": 112, "installtimehigh": 31290000, "installtimelow": 0},
             rf"{module._PACKAGES}\Packages\Package_for_KB2": {"currentstate": 80, "installtimehigh": 31299999, "installtimelow": 0}}
    monkeypatch.setattr(module, "_values", lambda path: known.get(path, {}))
    monkeypatch.setattr(module, "_keys", lambda path: [name.rpartition("\\")[2] for name in known if name.rpartition("\\")[0] == path])
    assert module._windows() == "Windows 11 Pro 26H2 (build 26300)"
    driver = module._driver("Network")
    assert driver is not None and (driver.name, driver.version, driver.made) == ("Real Card", "1.2", "2026-04-07") and module._driver("Audio") is None
    assert len(module._updated()) == 10 and module._updated() < "2027"
    known.pop(rf"{module._PACKAGES}\Packages\Package_for_KB1")
    assert module._updated() == ""
