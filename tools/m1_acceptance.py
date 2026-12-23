"""Acceptance driver for KYRON Web M1 step 6. It uses invented data only and is no part of the application.

    python -m tools.m1_acceptance a|b|c|d|recorded|normal EVIDENCE_FOLDER

It starts the real core through ``webui.startup`` or the real command ``python -m webui``. The guard, the
lock, the search for the original KYRON and the recovery run as in production: nothing here replaces or
redirects them, and there is no option for another data folder. Runs a to d and ``recorded`` need a
disposable runtime folder: the driver refuses one that holds anything it did not make, and it never moves
or deletes a runtime folder. Moving the user's own folder away and back is done outside, with checks.

The exit code is 0 if every check passed, 1 if one failed and 2 if the run was refused.
"""

from __future__ import annotations

import ctypes
import hashlib
import ipaddress
import itertools
import json
import os
import queue
import re
import runpy
import socket
import struct
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path
from typing import Any

from shared.configuration import experimental_paths
from shared.configuration.original_guard import ORIGINAL_REPOSITORY
from webui.gate import ADDRESS, HOST  # M2: the command itself has one local server; the core alone has none

APP = Path(__file__).resolve().parents[1]
ASIDE = "runtime.before-step6"  # where the user's own runtime folder waits during runs a to d
MARKER = "kyron m1 step6 invented"
KEPT = {"acceptance marker": MARKER, "invented drink": "green tea"}
OLD_VALUE, FORGOTTEN = "blue tea", "zebrafinch"
FOLDER_NAME = "invented files"
CHECK_SECONDS = 30.0


class Refused(RuntimeError):
    """The run must not take place here."""


class CheckFailed(AssertionError):
    """An acceptance check failed; the run ends."""


# -- network: what Python does -------------------------------------------------------------------------


class NetworkRecorder:
    """Record what this Python process does with sockets; it changes and prevents nothing.

    Not seen: native libraries that do not use Python's socket functions, and other processes.
    """

    WATCHED = ("socket.__new__", "socket.bind", "socket.connect", "socket.sendto", "socket.sendmsg",
               "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo")

    def __init__(self) -> None:
        """Nothing is recorded yet."""
        self.events: list[dict[str, str]] = []

    def install(self) -> None:
        """Record from now on; an audit hook cannot be removed again."""
        sys.addaudithook(self.note)
        real = socket.socket.listen  # Python reports no event for listening

        def listen(sock: socket.socket, *backlog: int) -> None:
            self.events.append({"event": "socket.listen", "target": "", "scope": "listening"})
            real(sock, *backlog)
        socket.socket.listen = listen  # type: ignore[method-assign]

    def note(self, event: str, arguments: tuple[Any, ...]) -> None:
        """Keep a watched event and its target."""
        if event not in self.WATCHED:
            return
        target = ""
        if event != "socket.__new__" and arguments:
            place = arguments[0] if event.startswith("socket.get") else arguments[-1]
            target = str(place[0] if isinstance(place, tuple) and place else place)
        self.events.append({"event": event, "target": target, "scope": scope(target) if target else ""})


def scope(host: str) -> str:
    """Return ``local``, ``every address`` or ``external`` for a host name or address."""
    name = host.strip("[]").split("%")[0].lower()
    if name == "localhost":
        return "local"
    try:
        address = ipaddress.ip_address(name)
    except ValueError:
        return "external"  # a name that would have to be looked up
    if address.is_unspecified:
        return "every address"
    return "local" if address.is_loopback else "external"


# -- network: what Windows lists -----------------------------------------------------------------------

_TCP_STATES = {2: "listening", 5: "established"}


def windows_endpoints(numbers: set[int]) -> list[dict[str, str]]:
    """Return the TCP connections, listening ports and UDP endpoints of the processes ``numbers`` now."""
    found = []
    for family, size in ((2, 4), (23, 16)):
        for kind, table in (("tcp", 5), ("udp", 1)):
            for local, remote, state, number in _rows(kind, table, family, size):
                if number in numbers:
                    name = "udp endpoint" if kind == "udp" else _TCP_STATES.get(state, f"tcp state {state}")
                    partner = remote if state == 5 else local
                    found.append({"kind": name, "local": local, "remote": remote,
                                  "scope": scope(partner.rsplit(":", 1)[0]), "process": str(number)})
    return found


def _rows(kind: str, table: int, family: int, size: int) -> Iterator[tuple[str, str, int, int]]:
    read = _iphlpapi.GetExtendedTcpTable if kind == "tcp" else _iphlpapi.GetExtendedUdpTable
    length = wintypes.DWORD(0)
    buffer = ctypes.create_string_buffer(0)
    for _ in range(10):  # the list can grow between the two calls
        result = read(buffer, ctypes.byref(length), False, family, table, 0)
        if result == 0:
            break
        if result != 122:  # ERROR_INSUFFICIENT_BUFFER
            raise ctypes.WinError(result)
        buffer = ctypes.create_string_buffer(length.value + 1024)
        length = wintypes.DWORD(length.value + 1024)
    else:
        raise OSError("Windows does not give its connection list.")
    if family == 2:
        layout = struct.Struct("<I4sI4sII" if kind == "tcp" else "<4sII")
    else:
        layout = struct.Struct("<16sII16sIIII" if kind == "tcp" else "<16sIII")
    for index in range(struct.unpack_from("<I", buffer.raw)[0]):
        row = layout.unpack_from(buffer.raw, 4 + index * layout.size)
        if kind == "udp":
            yield _place(row[0], row[-2]), "", 0, row[-1]
        elif family == 2:
            yield _place(row[1], row[2]), _place(row[3], row[4]), row[0], row[5]
        else:
            yield _place(row[0], row[2]), _place(row[3], row[5]), row[6], row[7]


def _place(address: bytes, port: int) -> str:
    return f"{ipaddress.ip_address(address)}:{socket.ntohs(port & 0xFFFF)}"


class WindowsMonitor:
    """Read Windows' lists for chosen processes again and again; a short connection can fall between two readings."""

    def __init__(self) -> None:
        """Start reading."""
        self.numbers: set[int] = set()
        self.seen: dict[str, dict[str, str]] = {}
        self.readings = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(0.05):
            for entry in windows_endpoints(self.numbers) if self.numbers else ():
                self.seen[json.dumps(entry)] = entry
            self.readings += bool(self.numbers)

    def close(self) -> dict[str, object]:
        """Stop and return what was seen."""
        self._stop.set()
        self._thread.join(5)
        return {"readings": self.readings, "processes": sorted(self.numbers), "seen": list(self.seen.values())}


# -- one exact process ---------------------------------------------------------------------------------


class ExactProcess:
    """One process, held open: while it is held, Windows gives its number to no other process."""

    def __init__(self, number: int) -> None:
        """Open process ``number``.

        Raises:
            OSError: If it cannot be opened.
        """
        self.number = number
        self._handle = _kernel32.OpenProcess(0x00100000 | 0x1000 | 0x0001, False, number)  # wait, query, terminate
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def identity(self) -> dict[str, object]:
        """Return the program path, command line and parent, as Windows gives them, and the start time."""
        text = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"Get-CimInstance Win32_Process -Filter 'ProcessId={self.number}' | "
             "Select-Object ProcessId,ParentProcessId,ExecutablePath,CommandLine | ConvertTo-Json"],
            capture_output=True, text=True, timeout=CHECK_SECONDS).stdout
        data = json.loads(text) if text.strip() else {}
        made, *others = (wintypes.FILETIME() for _ in range(4))
        if not _kernel32.GetProcessTimes(self._handle, ctypes.byref(made), *(ctypes.byref(o) for o in others)):
            raise ctypes.WinError(ctypes.get_last_error())
        started = ((made.dwHighDateTime << 32) + made.dwLowDateTime) / 1e7 - 11644473600
        return {"number": data.get("ProcessId"), "parent": data.get("ParentProcessId"), "started": started,
                "program": data.get("ExecutablePath") or "", "command": data.get("CommandLine") or ""}

    def terminate(self) -> None:
        """End this process, and no other, at once."""
        if not _kernel32.TerminateProcess(self._handle, 9):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self) -> None:
        """Let go of the process."""
        if self._handle:
            _kernel32.CloseHandle(self._handle)
            self._handle = None


def identity_problems(found: dict[str, object], *, number: int, run_code: str, starter: int, since: float,
                      runtime: Path) -> list[str]:
    """Return every reason why the process must **not** be ended; empty if it is certainly the driver's own."""
    program, command = str(found["program"]), str(found["command"])
    original = str(ORIGINAL_REPOSITORY).lower()
    problems = []
    if found["number"] != number:
        problems.append("Windows does not know this process")
    if os.path.normcase(program) != os.path.normcase(str(Path(sys._base_executable))):  # type: ignore[attr-defined]
        problems.append("another program")
    if "m1_acceptance" not in command or not run_code or run_code not in command:
        problems.append("another command line")
    if found["parent"] != starter:
        problems.append("not started by this driver")
    if not since - 1 <= float(str(found["started"])) <= time.time() + 1:
        problems.append("started at another time")
    if original in command.lower() or original in program.lower():
        problems.append("it may be the original KYRON")
    if MARKER.encode() not in _content(runtime / "data" / "user_memory.json"):
        problems.append("the runtime folder is not the disposable one")
    return problems


# -- the core in a process of its own ------------------------------------------------------------------


def session(run_code: str) -> int:
    """Run the real core and do what the driver asks over standard input; ``run_code`` marks the command line."""
    recorder = NetworkRecorder()
    recorder.install()
    _reply({"process": os.getpid(), "run_code": run_code})
    from eren.core.contracts import ErenRequest, ErenResult
    from shared.contracts.files import SearchResult
    from webui.startup import StartupError, start

    try:
        core = start()
    except StartupError as error:
        _reply({"refused": int(error.code), "message": str(error)})
        return int(error.code)
    answers: queue.Queue[ErenResult] = queue.Queue()
    found: queue.Queue[SearchResult] = queue.Queue()

    class Observer:
        def on_status(self, status: object) -> None: ...
        def on_index_status(self, status: object) -> None: ...

        def on_result(self, result: ErenResult) -> None:
            answers.put(result)

        def on_search_result(self, result: SearchResult) -> None:
            found.put(result)

    core.eren.add_observer(Observer())
    core.eren.add_file_observer(Observer())

    def ask(text: str) -> ErenResult:
        core.eren.submit(ErenRequest(text))
        return answers.get(timeout=CHECK_SECONDS)

    orders: queue.Queue[str | None] = queue.Queue()

    def listen_to_driver() -> None:
        for line in sys.stdin:
            orders.put(line)
        orders.put(None)  # the driver has closed the input: stop normally

    threading.Thread(target=listen_to_driver, daemon=True).start()
    try:
        _reply({"started": True, "recovery": list(core.recovery)})
        while (line := orders.get()) is not None:
            order = json.loads(line)
            if "ask" in order:
                result = ask(order["ask"])
                _reply({"message": result.message, "status": result.status.value, "kind": result.kind})
            elif "index" in order:
                accepted = core.eren.add_index_folder(order["index"]) and core.eren.reindex_files()
                _wait(lambda: core.eren.file_status().indexed > 0)
                _reply({"accepted": accepted, "indexed": core.eren.file_status().indexed})
            elif "search" in order:
                core.eren.search_files(order["search"])
                _reply({"names": [record.name for record in found.get(timeout=CHECK_SECONDS).records]})
            elif "missions" in order:
                _wait(lambda: core.eren.missions().active is None and not core.eren.missions().queued)
                _reply({"missions": [[m.title, m.status.value, m.failure] for m in core.eren.missions().history]})
            elif "work" in order:  # until the driver ends this process, or asks for something else
                for number in itertools.takewhile(lambda _: orders.empty(), itertools.count()):
                    if "counter" in ask(f"remember my invented counter is {number}").message:
                        _reply({"confirmed": number})
            else:
                break
    finally:
        report = core.stop()
        _reply({"stopped": report.eren_finished, "failures": list(report.failures), "network": recorder.events})
    return 0 if report.eren_finished and not report.failures else 1


def recorded(record: str) -> int:
    """Run the normal command ``python -m webui`` with the network recorder, and write its events to ``record``."""
    recorder = NetworkRecorder()
    recorder.install()
    try:
        runpy.run_module("webui", run_name="__main__", alter_sys=True)
    except SystemExit as end:
        return int(end.code or 0)
    finally:
        Path(record).write_text(json.dumps(recorder.events), encoding="utf-8")
    return 0


def press_ctrl_c(number: str) -> int:
    """Send one real Ctrl+C to the hidden console of process ``number``; it reaches nothing outside that console."""
    _kernel32.FreeConsole()
    if not _kernel32.AttachConsole(int(number)):
        raise ctypes.WinError(ctypes.get_last_error())
    _kernel32.SetConsoleCtrlHandler(None, True)  # not to this helper itself
    if not _kernel32.GenerateConsoleCtrlEvent(0, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return 0


def _reply(data: dict[str, object]) -> None:
    print(json.dumps(data), flush=True)


def _wait(condition: Callable[[], bool]) -> None:
    until = time.monotonic() + CHECK_SECONDS
    while not condition():
        if time.monotonic() > until:
            raise TimeoutError
        time.sleep(0.01)


# -- the driver's side ---------------------------------------------------------------------------------


def command_line(name: str, *arguments: str) -> list[str]:
    """Return the command that starts ``webui`` or one of this module's own processes."""
    module = ["webui"] if name == "webui" else ["tools.m1_acceptance", name]
    return [sys.executable, "-B", "-m", *module, *arguments]


class Program:
    """A started process with its lines, its errors in the evidence folder and its own hidden console."""

    def __init__(self, evidence: Path, name: str, *arguments: str) -> None:
        """Start it."""
        self.since = time.time()
        self._errors = open(evidence / f"{name}-{uuid.uuid4().hex[:8]}.txt", "w", encoding="utf-8")
        self.starter = subprocess.Popen(command_line(name, *arguments), cwd=APP, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self._errors, text=True, encoding="utf-8",
                                        errors="replace",  # the long dash comes in Windows' own character set
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        self.lines: list[str] = []
        self._queue: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.starter.stdout is not None
        for line in self.starter.stdout:
            self._queue.put(line.rstrip("\n"))
        self._queue.put(None)

    def line(self) -> str | None:
        """Return the next line, or ``None`` at the end."""
        try:
            text = self._queue.get(timeout=CHECK_SECONDS)
        except queue.Empty:
            raise CheckFailed("the program gave no answer in time") from None
        if text is not None:
            self.lines.append(text)
        return text

    def ready(self) -> bool:
        """Read until the command reports that its core is ready (``True``) or ends (``False``)."""
        while (text := self.line()) is not None:
            if "KYRON core ready" in text:
                return True
        return False

    def answer(self) -> dict[str, Any]:
        """Return the next line of a session."""
        text = self.line()
        if text is None:
            raise CheckFailed("the program ended unexpectedly")
        return json.loads(text)

    def tell(self, **order: object) -> dict[str, Any]:
        """Give an order to a session and return its answer."""
        self.write(**order)
        return self.answer()

    def write(self, **order: object) -> None:
        """Give an order to a session."""
        assert self.starter.stdin is not None
        self.starter.stdin.write(json.dumps(order) + "\n")
        self.starter.stdin.flush()

    def end(self) -> int:
        """Close its input, wait for its end and return the exit code; a session then stops normally."""
        assert self.starter.stdin is not None
        try:
            self.starter.stdin.close()
        except OSError:
            pass
        try:
            return self.starter.wait(CHECK_SECONDS)
        except subprocess.TimeoutExpired:
            raise CheckFailed(f"process {self.starter.pid} did not end; it was left alone") from None
        finally:
            self._errors.close()


class Run:
    """The checks of one run, written to the evidence folder."""

    def __init__(self, name: str, evidence: Path) -> None:
        """Begin the run ``name``."""
        self.name, self.evidence = name, evidence
        self.checks: list[dict[str, object]] = []
        self.network: list[object] = []
        self.runtime = experimental_paths.RUNTIME_ROOT

    def check(self, what: str, passed: bool, detail: object = "") -> None:
        """Record one check; the first failure ends the run."""
        self.checks.append({"check": what, "passed": bool(passed), "detail": detail})
        text = f"ok     {self.name}: {what}" if passed else f"FAILED {self.name}: {what} | {detail}"
        print(text.encode("ascii", "backslashreplace").decode(), flush=True)  # any console can show it
        if not passed:
            raise CheckFailed(what)

    def write(self) -> None:
        """Save the evidence."""
        (self.evidence / f"run-{self.name}.json").write_text(
            json.dumps({"run": self.name, "checks": self.checks, "network": self.network}, indent=1), encoding="utf-8")

    @contextmanager
    def core(self) -> Iterator[Program]:
        """Run a session, watch it, and stop it normally at the end."""
        run_code, monitor = uuid.uuid4().hex, WindowsMonitor()
        program = Program(self.evidence, "session", run_code)
        try:
            hello = program.answer()
            self.check("the core's own process has reported its number", hello.get("run_code") == run_code)
            program.number, program.run_code = hello["process"], run_code  # type: ignore[attr-defined]
            monitor.numbers = {program.starter.pid, hello["process"]}
            started = program.answer()
            self.check("the core started", started.get("started") is True, started)
            program.recovery = started["recovery"]  # type: ignore[attr-defined]
            yield program
        except BaseException:
            self.network.append(monitor.close())
            program.end()  # closing its input asks the session to stop normally
            raise
        self.network.append(monitor.close())
        self.check("Windows showed no connection, listening port or UDP endpoint", not monitor.seen, list(monitor.seen))
        self.check("Windows was asked often enough", monitor.readings >= 3, monitor.readings)

    def stop(self, program: Program) -> None:
        """Stop a session normally and check that nothing is left."""
        last = program.tell(stop=True)
        code = program.end()
        self.network.append({"recorder": last["network"]})
        self.check("the core stopped with code 0", code == 0 and last["stopped"] and not last["failures"], [code, last])
        self.check("the recorder noted no socket and no name lookup", last["network"] == [], last["network"])
        self.nothing_left()

    def nothing_left(self) -> None:
        """Check for locks, session markers, unfinished records and temporary files."""
        left = [name for name in files(self.runtime)
                if name.startswith("locks/") or name.endswith((".unfinished", ".tmp", "-journal"))]
        self.check("no lock, marker, unfinished record or temporary file is left", not left, left)

    def facts(self, program: Program) -> None:
        """Check the kept and the forgotten facts, in EREN's answers and in every file."""
        for key, value in KEPT.items():
            answer = program.tell(ask=f"what is my {key}")["message"]
            self.check(f"EREN knows '{key}'", value in answer, answer)
        answer = program.tell(ask="what is my invented pet")["message"]
        self.check("EREN does not know the forgotten fact", "don't remember" in answer, answer)
        self.gone()

    def gone(self) -> None:
        """Check that no file holds the forgotten fact or the replaced value."""
        for text in (FORGOTTEN, "invented pet", OLD_VALUE):
            self.check(f"no file holds '{text}'", not holding(self.runtime, text), holding(self.runtime, text))


def run_a(run: Run) -> None:
    """Remember, change and forget; index and search; one application command."""
    folder = run.evidence / FOLDER_NAME
    folder.mkdir(exist_ok=True)
    (folder / "invented recipe.txt").write_text("invented", encoding="utf-8")
    with run.core() as core:
        run.check("a new core reports no recovery", core.recovery == [], core.recovery)  # type: ignore[attr-defined]
        for key, value in {"acceptance marker": MARKER, "invented drink": OLD_VALUE, "invented pet": FORGOTTEN}.items():
            answer = core.tell(ask=f"remember my {key} is {value}")["message"]
            run.check(f"EREN remembers '{key}'", answer == f"I'll remember your {key}.", answer)
        answer = core.tell(ask=f"remember my invented drink is {KEPT['invented drink']}")["message"]
        run.check("EREN changes a fact", answer == "I've updated your invented drink.", answer)
        answer = core.tell(ask="forget my invented pet")["message"]
        run.check("EREN forgets a fact", answer == "I've forgotten your invented pet.", answer)
        run.facts(core)
        answers = core.tell(index=str(folder))
        run.check("the invented folder is indexed", answers["accepted"] and answers["indexed"] == 1, answers)
        run.check("its file is found", core.tell(search="recipe")["names"] == ["invented recipe.txt"])
        core.tell(ask="open blender")
        missions = core.tell(missions=True)["missions"]
        run.check("an application command is refused and nothing is run",
                  len(missions) == 1 and missions[0][1] == "failed" and "nothing was run" in missions[0][2], missions)
        run.stop(core)
    run.gone()


def run_b(run: Run) -> None:
    """Start again: the facts are there, the forgotten one is not."""
    with run.core() as core:
        run.check("a normal end needs no recovery", core.recovery == [], core.recovery)  # type: ignore[attr-defined]
        run.facts(core)
        run.check("the index is still there", core.tell(search="recipe")["names"] == ["invented recipe.txt"])
        run.stop(core)


def run_c(run: Run) -> None:
    """A second start is refused; a core that is ended by force loses no confirmed fact."""
    monitor = WindowsMonitor()
    _kernel32.SetConsoleCtrlHandler(None, False)
    core = Program(run.evidence, "session", run_code := uuid.uuid4().hex)
    try:
        number = core.answer()["process"]
        monitor.numbers = {core.starter.pid, number}
        run.check("the core started", core.answer().get("started") is True)
        second = Program(run.evidence, "webui")
        if second.ready():  # it must not start: stop it before anything else
            press(second)
        code = second.end()
        run.check("a second start is refused with code 3", code == 3, code)
        core.write(work=True)
        confirmed = [core.answer()["confirmed"] for _ in range(20)][-1]
        end_by_force(run, core, number, run_code)
    except BaseException:
        monitor.close()
        core.end()
        raise
    while (text := core.line()) is not None:
        try:
            confirmed = json.loads(text)["confirmed"]
        except ValueError:
            pass  # the last line may be cut off, and then confirms nothing
    core.end()
    run.network.append(monitor.close())
    run.check("Windows showed no connection, listening port or UDP endpoint", not monitor.seen, list(monitor.seen))
    with run.core() as again:
        report = " ".join(again.recovery)  # type: ignore[attr-defined]
        run.check("the next start reports the abnormal end", "not closed properly" in report, report)
        answer = again.tell(ask="what is my invented counter")["message"]
        kept = int(re.findall(r"\d+", answer)[-1]) if re.search(r"\d", answer) else -1
        run.check("no confirmed fact is lost", kept >= confirmed, [kept, confirmed])
        run.facts(again)
        run.stop(again)


def end_by_force(run: Run, program: Program, number: int, run_code: str) -> None:
    """End exactly the process ``number``, after proving that it is this driver's own."""
    process = ExactProcess(number)
    try:
        found = process.identity()
        problems = identity_problems(found, number=number, run_code=run_code, starter=program.starter.pid,
                                     since=program.since, runtime=run.runtime)
        run.check("the process to end is certainly the driver's own", not problems,
                  {"found": found, "problems": problems})
        run.checks[-1]["detail"] = found
        process.terminate()
    finally:
        process.close()


def run_d(run: Run) -> None:
    """Damage the invented memory file; the next start keeps it and restores the copy."""
    path = run.runtime / "data" / "user_memory.json"
    good = path.read_bytes()
    run.check("the file to damage holds only invented data", MARKER.encode() in good)
    path.write_bytes(good[:-9])
    damage = hashlib.sha256(good[:-9]).hexdigest()
    with run.core() as core:
        report = " ".join(core.recovery)  # type: ignore[attr-defined]
        run.check("the report names the damage and the repair", "damaged" in report and "restored" in report, report)
        kept = [hashlib.sha256((run.runtime / name).read_bytes()).hexdigest() for name in files(run.runtime)
                if name.startswith("backups/damaged/")]
        run.check("the damaged file is kept byte for byte", damage in kept, kept)
        run.check("the good copy is restored", path.read_bytes() == good)
        run.facts(core)
        run.stop(core)


def run_recorded(run: Run) -> None:
    """The normal command once, with the network recorder."""
    record = run.evidence / "recorded-events.json"
    _plain(run, "record", str(record))
    events = json.loads(record.read_text(encoding="utf-8"))
    run.network.append({"recorder": events})
    run.check("the recorder noted one listening port on this computer alone and no name lookup",
              [(e["event"], e["target"]) for e in events] == [
                  ("socket.__new__", ""), ("socket.bind", ADDRESS), ("socket.listen", "")], events)


def run_normal(run: Run) -> None:
    """Three normal starts in a row, exactly as a user starts KYRON Web."""
    for number in range(1, 4):
        _plain(run, "webui")
        run.check(f"normal run {number} is complete", True)


def _plain(run: Run, name: str, *arguments: str) -> None:
    monitor = WindowsMonitor()
    _kernel32.SetConsoleCtrlHandler(None, False)  # a parent may have switched Ctrl+C off for its children
    program = Program(run.evidence, name, *arguments)
    run.check("the command reports that its core is ready", program.ready(), program.lines)
    monitor.numbers = {program.starter.pid, *_children(program.starter.pid)}
    time.sleep(1)
    run.check("Ctrl+C was sent", press(program))
    while program.line() is not None:
        pass
    code = program.end()
    run.network.append(monitor.close())
    run.check("it ends with code 0", code == 0, [code, program.lines])
    run.check("it reports no recovery", not any("Recovery" in line for line in program.lines), program.lines)
    places = {(entry["kind"], entry["local"]) for entry in monitor.seen.values()}
    run.check(f"Windows showed one listening port, {HOST}, and no connection or UDP endpoint",
              places == {("listening", HOST)} and monitor.readings >= 3 and len(monitor.numbers) >= 2,
              [monitor.readings, list(monitor.seen)])
    run.nothing_left()


def press(program: Program) -> bool:
    """Send Ctrl+C to ``program`` through a helper, because a process can use only one console at a time."""
    return subprocess.run(command_line("press", str(program.starter.pid)), cwd=APP, timeout=CHECK_SECONDS,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0


def _children(number: int) -> list[int]:
    text = subprocess.run(["powershell", "-NoProfile", "-Command",
                           f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={number}').ProcessId"],
                          capture_output=True, text=True, timeout=CHECK_SECONDS).stdout
    return [int(line) for line in text.split()]


# -- which runtime folder ------------------------------------------------------------------------------


def files(folder: Path) -> list[str]:
    """Every file below ``folder``, with ``/`` between the names."""
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())


def holding(folder: Path, text: str) -> list[str]:
    """The files that hold ``text`` in plain form, whatever they are called."""
    wanted = [text.lower().encode(), text.lower().encode("utf-16-le")]
    return [name for name in files(folder) if any(w in _content(folder / name).lower() for w in wanted)]


def _content(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        return b""  # a lock file in use, or missing


def refuse_wrong_folder(name: str, runtime: Path) -> None:
    """Allow a run only in the folder it is made for.

    Raises:
        Refused: If the runtime folder could hold data of the user, or is not the expected one.
    """
    aside = runtime.with_name(ASIDE)
    if name == "normal":
        if aside.exists() or not runtime.is_dir() or holding(runtime, MARKER):
            raise Refused("The normal runs need the user's own runtime folder back in its place.")
        return
    if not aside.is_dir():
        raise Refused(f"The user's own runtime folder must first wait as {ASIDE}.")
    if name == "a":
        if runtime.exists():
            raise Refused("Run a needs a place without a runtime folder.")
    elif MARKER.encode() not in _content(runtime / "data" / "user_memory.json"):
        raise Refused("The runtime folder is not the disposable one of run a.")


RUNS: dict[str, Callable[[Run], None]] = {"a": run_a, "b": run_b, "c": run_c, "d": run_d, "recorded": run_recorded,
                                          "normal": run_normal}


def main(arguments: list[str]) -> int:
    """Run one acceptance run, or one of the driver's own processes."""
    if len(arguments) == 2 and arguments[0] in ("session", "record", "press"):
        return {"session": session, "record": recorded, "press": press_ctrl_c}[arguments[0]](arguments[1])
    if len(arguments) != 2 or arguments[0] not in RUNS:
        print(__doc__, file=sys.stderr)
        return 2
    name, evidence = arguments[0], Path(arguments[1]).resolve()
    run = Run(name, evidence)
    try:
        if evidence.is_relative_to(run.runtime.parent) or not evidence.is_dir():
            raise Refused("The evidence folder must exist, outside KYRON Web's own folders.")
        refuse_wrong_folder(name, run.runtime)
    except Refused as reason:
        print(f"REFUSED {name}: {reason}", file=sys.stderr)
        return 2
    try:
        RUNS[name](run)
    except CheckFailed as failure:
        print(f"RUN {name} FAILED: {failure}", file=sys.stderr)
        return 1
    finally:
        run.write()
    print(f"RUN {name} PASSED: {len(run.checks)} checks")
    return 0


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
_iphlpapi = ctypes.WinDLL("iphlpapi")

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
