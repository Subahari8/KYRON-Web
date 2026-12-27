"""The trial of a new program (Web V3), in the real lock: buttons are pressed, and what goes wrong is told."""

from __future__ import annotations

import pytest

from integrations.code.lock import PYTHON, Lock
from integrations.code.runner import Runner

pytestmark = pytest.mark.skipif(not (PYTHON / "python.exe").is_file(), reason="KYRON's own Python is not on this computer")
WINDOW = "import tkinter as tk\nfrom tkinter import ttk, messagebox\nr = tk.Tk()\n"


class Open(Lock):
    def start(self, folder, arguments, environment=None):
        return self.really_start(folder, arguments, environment)


@pytest.fixture(scope="module")
def runner() -> Runner:
    return Runner(lock=Open())


def tried(runner, tmp_path, text: str) -> tuple[int | None, str]:
    folder = tmp_path / "programs" / ".try"
    folder.mkdir(parents=True)
    (folder / "main.py").write_text(text, encoding="utf-8")
    program = runner.tried(folder, lambda: None)
    if not program.wait(15):
        program.stop()
        return None, program.output()
    return program.code, program.output()


@pytest.mark.parametrize("text, code, part", [
    ("print('hello')", 0, "hello"), ("print(undefined)", 1, "NameError"), ("import sys\nsys.exit('no file')", 1, "no file"),
    (WINDOW + "r.mainloop()", 0, "KYRON-WINDOW"), (WINDOW + "r.title(undefined)\nr.mainloop()", 1, "NameError"),
    (WINDOW + "ttk.Button(r, text='Add', command=lambda: int('')).pack()\nr.mainloop()", 1, "ValueError"),
    (WINDOW + "e = tk.Entry(r); e.pack()\ntk.Button(r, text='Go', command=lambda: e.get() and [][int(e.get())]).pack()\nr.mainloop()", 1, "IndexError"),  # only when something is typed
    (WINDOW + "tk.Button(r, text='Exit', command=lambda: 1 / 0).pack()\nr.mainloop()", 0, "KYRON-WINDOW"),
    (WINDOW + "tk.Button(r, text='Ask', command=lambda: messagebox.showinfo('a', 'b')).pack()\nr.mainloop()", 0, "KYRON-WINDOW"),  # no message box holds it up
    (WINDOW + "tk.Button(r, text='End it', command=r.destroy).pack()\ntk.mainloop()", 0, "KYRON-WINDOW"),
    (WINDOW + "r.geometry('200x60')\nfor n in range(6): tk.Label(r, text=n).pack()\nr.mainloop()", 1, "too small"),
    (WINDOW + "r.geometry('400x400')\ntk.Canvas(r, width=400, height=400).pack()\nr.mainloop()", 0, "KYRON-WINDOW"),
    (WINDOW + "r.after(200, lambda: 1 / 0)\nr.mainloop()", 1, "ZeroDivisionError")],
    ids=["words", "error", "ends", "window", "bad window", "empty field", "typed", "exit", "message", "closes itself", "too small", "canvas", "later"])
def test_a_trial_finds_what_goes_wrong(runner, tmp_path, text, code, part):
    ended, told = tried(runner, tmp_path, text)
    assert ended == code and part in told, told
