"""Runs the tests of one project, in a Python of its own (Web V2). KYRON starts this file; it is never imported.

With pytest in the project's Python, pytest does it. Without, this file runs unittest classes and plain ``test_`` functions itself, so
that nothing has to be installed. The result is one line of JSON in the file that KYRON names.
"""

import importlib.util
import inspect
import json
import os
import sys
import traceback
import unittest

MOST = 50  # failures that are told
SKIPPED = {".git", ".venv", "venv", "node_modules", "__pycache__"}


def place_of(error, root):
    """Return file and line where ``error`` came from, the last one inside the project."""
    found = ("", 0)
    for frame in traceback.extract_tb(error.__traceback__):
        if os.path.normcase(os.path.abspath(frame.filename)).startswith(os.path.normcase(root) + os.sep):
            found = (os.path.relpath(frame.filename, root), frame.lineno or 0)
    if isinstance(error, SyntaxError) and error.filename:
        found = (os.path.relpath(error.filename, root), error.lineno or 0) if os.path.splitdrive(error.filename)[0] == os.path.splitdrive(root)[0] else found
    return found


def words_of(error):
    if isinstance(error, AssertionError) and not str(error):
        lines = [frame.line for frame in traceback.extract_tb(error.__traceback__) if frame.filename != __file__]
        return f"This is not true: {lines[-1].removeprefix('assert ')}" if lines and lines[-1] else "AssertionError"
    return "".join(traceback.format_exception_only(type(error), error)).strip()[-600:]


def show(title, error):
    """Write what happened in the user's own files; this file is of no interest to them."""
    print(f"FAILED {title}")
    own = [frame for frame in traceback.extract_tb(error.__traceback__) if frame.filename != __file__ and not frame.filename.startswith("<frozen")]
    print("".join(traceback.format_list(own)) + words_of(error) + "\n")


class Counted:
    """What has happened so far."""

    def __init__(self, tool):
        self.tool, self.passed, self.failed, self.skipped, self.failures = tool, 0, 0, 0, []

    def fail(self, name, file, line, words):
        self.failed += 1
        if len(self.failures) < MOST:
            self.failures.append({"name": name[:200], "file": file, "line": line, "text": words[:600]})


def with_pytest(pytest, root):
    counted = Counted("pytest")

    class Plugin:
        def pytest_runtest_logreport(self, report):
            if report.skipped:
                counted.skipped += 1
            elif report.failed:
                self.told(report, report.nodeid)
            elif report.when == "call":
                counted.passed += 1

        def pytest_collectreport(self, report):
            if report.failed:
                self.told(report, report.nodeid)

        def told(self, report, name):
            crash = getattr(report.longrepr, "reprcrash", None)
            file = os.path.relpath(crash.path, root) if crash and os.path.splitdrive(str(crash.path))[0] == os.path.splitdrive(root)[0] else ""
            counted.fail(name, "" if file.startswith("..") else file, crash.lineno if crash else 0, crash.message if crash else str(report.longrepr)[-600:])

    pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", root], plugins=[Plugin()])
    return counted


def by_itself(root):
    counted = Counted("KYRON")
    for folder, inner, files in os.walk(root):
        inner[:] = sorted(one for one in inner if one.lower() not in SKIPPED)
        for file in sorted(files):
            if file.startswith("test_") and file.endswith(".py") or file.endswith("_test.py"):
                one_file(counted, os.path.join(folder, file), root)
    return counted


def one_file(counted, path, root):
    name = os.path.relpath(path, root)
    sys.path.insert(0, os.path.dirname(path))
    try:
        spec = importlib.util.spec_from_file_location("kyron_" + os.path.splitext(name)[0].replace(os.sep, "_"), path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    except BaseException as error:  # noqa: BLE001 - the user's code may raise anything
        show(name, error)
        counted.fail(name, *(place_of(error, root) if place_of(error, root)[0] else (name, 0)), words_of(error))
        return
    finally:
        sys.path.pop(0)
    for test, function in list(vars(module).items()):
        if not test.startswith("test") or not inspect.isfunction(function) or function.__module__ != module.__name__:
            continue
        if any(one.default is one.empty and one.kind in (one.POSITIONAL_ONLY, one.POSITIONAL_OR_KEYWORD, one.KEYWORD_ONLY)
               for one in inspect.signature(function).parameters.values()):
            counted.skipped += 1
            print(f"{name}: {test} needs pytest, so it was left out.")
            continue
        run(counted, f"{name}: {test}", function, name, root)
    for case in unittest.defaultTestLoader.loadTestsFromModule(module):
        for test in case:
            result = unittest.TestResult()
            test.run(result)
            counted.skipped += len(result.skipped)
            for _, words in result.failures + result.errors:
                counted.fail(f"{name}: {test.id().rpartition('.')[2]}", name, 0, words.strip().rpartition("\n")[2])
                print(f"FAILED {name}: {test.id().rpartition('.')[2]}\n{words}")
            if result.wasSuccessful() and not result.skipped:
                counted.passed += 1
                print(f"passed {name}: {test.id().rpartition('.')[2]}")


def run(counted, title, function, file, root):
    try:
        if inspect.iscoroutinefunction(function):
            import asyncio
            asyncio.run(function())
        else:
            function()
    except unittest.SkipTest:
        counted.skipped += 1
    except BaseException as error:  # noqa: BLE001 - as above
        show(title, error)
        found = place_of(error, root)
        counted.fail(title, *(found if found[0] else (file, 0)), words_of(error))
    else:
        counted.passed += 1
        print(f"passed {title}")


def main():
    target, root = sys.argv[1], os.path.abspath(sys.argv[2])
    sys.argv = [sys.argv[0]]
    sys.path[0] = root
    if importlib.util.find_spec("pytest") is None:
        counted = by_itself(root)
    else:
        import pytest
        counted = with_pytest(pytest, root)
    with open(target, "w", encoding="utf-8") as file:
        json.dump(vars(counted), file)
    sys.stdout.flush()
    os._exit(1 if counted.failed else 0)  # threads that the user's code has left behind must not hold this up


if __name__ == "__main__":
    main()
