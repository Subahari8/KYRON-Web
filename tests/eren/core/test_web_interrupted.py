"""Web M5-H: what was interrupted is explained and never repeated; KYRON's own process is really ended by force."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.conversation.control import interrupted_wanted
from eren.core import web_interrupted
from eren.execution.history import MissionStore
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

ROOT = Path(__file__).resolve().parents[3]
CRASH = """
import os, sys, threading, time
from pathlib import Path
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorMetadata, ExecutorRegistry
from eren.planning.plan import Action, Plan, Step
begun = threading.Event()
class Dies:
    metadata = ExecutorMetadata(engine="DOWNLOADS", name="Invented", contract_version="1", action_timeout=60.0)
    capabilities = frozenset({"ORGANISE"})
    def execute(self, action):
        begun.set()
        time.sleep(60)
    def shutdown(self): pass
registry = ExecutorRegistry(); registry.add(Dies())
manager = MissionManager(registry, MissionStore(Path(sys.argv[1]))); manager.start()
for number in (1, 2):
    action = Action("DOWNLOADS", "ORGANISE", (("plan", number),))
    manager.submit(Plan("Sort downloads", (Step("Sort downloads", (action,)),)))
assert begun.wait(10)
os._exit(9)
"""


def started(monkeypatch, held, folder) -> Everything:  # noqa: F811
    one = Everything(monkeypatch, held, folder)
    one.eren.start()
    return one


def recovery(one: Everything) -> list[str]:
    return [note["text"] for note in one.eren.notifications().view()["notes"] if note["source"] == "Recovery"]


def test_a_real_crash_is_explained_and_nothing_is_repeated(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    ended = subprocess.run([sys.executable, "-B", "-c", CRASH, str(paths.missions)], cwd=ROOT, env=dict(os.environ), timeout=60)
    assert ended.returncode == 9
    one = started(monkeypatch, paths, tmp_path / "1")
    one.arrivals.add("a.png")
    one.arrivals.wait()
    assert len(recovery(one)) == 1 and "what was interrupted" in recovery(one)[0]
    lines = one.say("What was interrupted?").message.splitlines()
    assert sorted(line.split(": ", 1)[1] for line in lines[:2]) == [
        "Sorting or moving back downloads had begun, and I do not know how it ended. Please look at E:\\Downloads and at your E workspace. "
        "No file is lost or half moved.", "Sorting or moving back downloads had not begun, so nothing was changed."]
    assert lines[2:] == [web_interrupted.STEPS] and one.arrivals.tree() == ["Downloads/a.png"]
    stop_all([one.eren])
    second = started(monkeypatch, paths, tmp_path / "2")
    assert len(recovery(second)) == 1 and not second.eren._interrupted.found()  # not told again, but still known
    assert "had begun" in second.say("what was interrupted").message
    stop_all([second.eren])


def test_without_a_crash_there_is_nothing(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    one = started(monkeypatch, paths, tmp_path / "1")
    one.say("mute")
    assert one.say("was anything interrupted?").message == web_interrupted.NOTHING and recovery(one) == []
    stop_all([one.eren])


@pytest.mark.parametrize("engine", ["WINDOWS", "DESK", "SOUND", "FILES", "TYPING", "POWER", "DOWNLOADS", "WALRUS"])
def test_every_kind_of_work_has_words_without_a_name(engine):
    def told(state: ActionStatus) -> str:
        return web_interrupted.told(MissionSnapshot("1", "zebrafinch", MissionStatus.FAILED, datetime.now(timezone.utc), (
            ActionRecord(Action(engine, "X", (("name", "zebrafinch"),)), state, "zebrafinch"),), interrupted=True))
    assert "had begun" in told(ActionStatus.FAILED) and "had not begun" in told(ActionStatus.PENDING) and "was done" in told(ActionStatus.COMPLETED)
    assert "zebrafinch" not in told(ActionStatus.FAILED) + told(ActionStatus.PENDING)
    assert ("Other work" in told(ActionStatus.FAILED)) == (engine == "WALRUS")


def test_every_part_that_does_something_has_its_words(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "1")
    assert set(one.eren._missions._registry._executors) == set(web_interrupted._KINDS)


def test_only_a_few_are_told(tmp_path, guarded, paths, monkeypatch):  # noqa: F811
    when = datetime(2026, 1, 1, tzinfo=timezone.utc)
    MissionStore(paths.missions).save([MissionSnapshot(str(number), "Invented", MissionStatus.QUEUED, when, (
        ActionRecord(Action("SOUND", "MUTE")),)) for number in range(8)], [])
    one = started(monkeypatch, paths, tmp_path / "1")
    message = one.say("what was interrupted").message
    assert message.count("had not begun") == 5 and "and 3 older ones." in message and one.done()["sound"] == 0
    stop_all([one.eren])


@pytest.mark.parametrize("text, wanted", [("What was interrupted?", True), ("EREN, what got interrupted", True), ("what happened during the crash?", True),
                                          ("what was interrupted yesterday in the news", False), ("I was interrupted", False)])
def test_the_question(text, wanted):
    assert interrupted_wanted(text) is wanted
