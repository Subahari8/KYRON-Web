"""Tries a new program of EREN in its throw-away folder (Web V3). KYRON puts this file there and starts it in the lock; it is never imported.

A program without a window simply runs. One with a window is not left to itself: every button is pressed once, first with empty fields and
then with a 3 in them, and what goes wrong meanwhile is told, because Python itself would only write it and go on.
"""

import os
import runpy
import sys
import time
import traceback

MOST_BUTTONS, SECONDS = 40, 5.0
ENDS = ("exit", "quit", "close", "beenden")
wrong = []


def watch_windows():
    import tkinter
    import tkinter.filedialog
    import tkinter.messagebox
    import tkinter.simpledialog

    for name in dir(tkinter.messagebox):
        if name.startswith(("show", "ask")):
            setattr(tkinter.messagebox, name, lambda *_, **__: True)
    for name in ("askstring", "askinteger", "askfloat"):
        setattr(tkinter.simpledialog, name, lambda *_, n=name, **__: "3" if n == "askstring" else 3)
    for name in dir(tkinter.filedialog):
        if name.startswith("ask"):
            setattr(tkinter.filedialog, name, lambda *_, **__: "")
    tkinter.Tk.report_callback_exception = lambda self, *error: wrong.append("".join(traceback.format_exception(*error)))

    def parts(one):
        found = [one]
        for child in one.winfo_children():
            found += parts(child)
        return found

    def wait(root, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not wrong:
            root.update()
            time.sleep(0.01)

    def press(root, end):
        for button in [one for one in parts(root) if one.winfo_class() in ("Button", "TButton")][:MOST_BUTTONS]:
            if wrong or time.monotonic() > end:
                return
            if button.winfo_exists() and not any(word in str(button.cget("text")).lower() for word in ENDS):
                button.invoke()
                wait(root, 0.03)

    def look_at_size(root):
        """What does not fit into the window cannot be seen; Python itself says nothing about it."""
        needs, has = (root.winfo_reqwidth(), root.winfo_reqheight()), (root.winfo_width(), root.winfo_height())
        if not wrong and root.winfo_ismapped() and (needs[0] > has[0] + 8 or needs[1] > has[1] + 8):
            wrong.append(f"The window is too small, so a part of it cannot be seen: it needs {needs[0]}x{needs[1]}, but it has {has[0]}x{has[1]}. Leave out geometry(), or make it larger.")

    def instead(*_):
        root = tkinter._default_root
        try:
            if root is not None:
                end = time.monotonic() + SECONDS
                wait(root, 0.6)
                look_at_size(root)
                press(root, end)
                for field in [one for one in parts(root) if one.winfo_class() in ("Entry", "TEntry")]:
                    field.delete(0, "end")
                    field.insert(0, "3")
                press(root, end)
                wait(root, 0.6)
                look_at_size(root)
        except tkinter.TclError as error:  # the program has closed its window, which it may
            if "destroyed" not in str(error) and "invalid command name" not in str(error):
                wrong.append(traceback.format_exc())
        end_now()
    tkinter.Misc.mainloop = tkinter.mainloop = instead


def end_now():
    print("KYRON-WINDOW")
    if wrong:
        print(wrong[0], file=sys.stderr)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1 if wrong else 0)


def uses_windows():
    """Whether any file of the program shows a window."""
    for here, _, names in os.walk("."):
        for name in names:
            if name.endswith((".py", ".pyw")) and name != os.path.basename(__file__):
                with open(os.path.join(here, name), encoding="utf-8", errors="replace") as text:
                    if "tkinter" in (words := text.read()) or "turtle" in words:
                        return True
    return False


if __name__ == "__main__":
    start = sys.argv[1] if len(sys.argv) > 1 else "main.py"
    sys.argv = [start]
    sys.path[0] = os.path.dirname(os.path.abspath(start))
    if uses_windows():
        watch_windows()
    runpy.run_path(start, run_name="__main__")
