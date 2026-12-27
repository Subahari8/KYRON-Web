"""Web CR-26: the one key for recording. No test takes a real key."""

from __future__ import annotations

import ast
from pathlib import Path

from integrations.windows import hotkey as module
from integrations.windows.hotkey import HotKey


def test_in_tests_no_real_key_is_taken():
    key = HotKey()
    key.begin()
    assert key._thread is None and not key.turn(True) and not key.turn(False)
    key.close()


def test_kyron_can_see_no_other_key():
    text = Path(module.__file__).read_text(encoding="utf-8")
    calls = [node.func.attr for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
    assert calls.count("RegisterHotKey") == 1 and "RegisterHotKey(None, _NUMBER, _ONCE, _F7)" in text and (module._F7, module.NAME) == (0x76, "F7")
    for word in ("SetWindowsHookEx", "GetAsyncKeyState", "GetKeyState", "GetKeyboardState", "RawInput", "SendInput", "keybd_event"):
        assert word not in text, word
