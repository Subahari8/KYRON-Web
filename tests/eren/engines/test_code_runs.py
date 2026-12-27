"""Running, testing and checking the user's code (Web V2): executor, conversation and page. Invented projects only."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import pytest

from eren.conversation.code import CodeWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_code import CodeControl
from eren.engines import code_runs
from eren.engines.code import CodeProjects
from eren.engines.code_runs import ERRORS, OTHER, RUN, CodeRuns
from eren.execution.mission_manager import MissionManager
from eren.execution.history import MissionStore
from eren.execution.registry import ExecutorRegistry
from eren.learning.extract import Learner
from eren.learning.memory import Memory
from eren.learning.monitor import Monitor
from eren.planning.plan import Action
from integrations.code import runner
from integrations.code.runner import Runner
from shared.storage.experience import ExperienceStore
from shared.storage.projects import ProjectStore


class World:
    def __init__(self, tmp_path: Path) -> None:
        self.folder = tmp_path / "game"
        (self.folder / "tools").mkdir(parents=True)
        self.write("main.py", "print('hello')\n")
        self.started: list[list[str]] = []

        def launch(arguments, folder, environment, asleep):
            self.started.append(arguments)
            return runner.really_launch(arguments, folder, environment, asleep)
        self.store = ProjectStore(tmp_path / "projects.json")
        self.projects = CodeProjects(self.store, lambda *_: True, refused=lambda: ())
        self.runs = CodeRuns(self.projects, Runner(launch))
        registry = ExecutorRegistry()
        registry.add(self.runs)
        self.missions = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
        self.missions.start()
        self.now = 0.0
        self.control = CodeControl(self.projects, self.runs, self.missions)
        self.key = self.projects.add(str(self.folder))

    def write(self, name: str, text: str) -> None:
        (self.folder / name).write_text(text, encoding="utf-8")

    def agreed(self) -> World:
        self.projects.agree(self.key)
        return self

    def say(self, text: str):
        return self.control.answer(text)

    def wait(self, true, seconds: float = 15) -> None:
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(0.02)
        assert true()


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    yield made
    made.control.close()
    made.missions.stop()


def test_the_first_time_needs_a_yes_and_it_is_kept(world):
    asked = world.say("run it")
    assert "not been allowed to run" in asked.message and world.started == []
    assert world.say("no").reason == "declined" and world.started == [] and world.say("yes") is None
    world.say("run it")
    done = world.say("yes please")
    assert done.status is ResultStatus.COMPLETED and "ended well" in done.message and len(world.started) == 1
    assert world.runs.state().output == "hello\n" and world.store.load()[0].runs
    assert "ended well" in world.say("run main.py").message


def test_the_executor_is_the_last_gate(world):
    file = world.projects.find(world.key, "main.py")[0]
    assert "clear yes" in world.runs.execute(Action("CODE", RUN, (("item", file),))).message
    world.agreed()
    world.write("notes.txt", "x")
    notes = world.projects.find(world.key, "notes.txt")[0]
    for details in ((("item", notes),), (("item", world.key),), (("item", 5),), (("item", "main.py"),), (("path", "C:\\x.py"),), (("item", file), ("more", 1))):
        assert world.runs.execute(Action("CODE", RUN, details)).outcome.value == "refused"
    assert world.runs.execute(Action("CODE", "INSTALL", (("item", file),))).outcome.value == "refused" and world.started == []


def test_an_agreement_ends_when_the_project_leaves_the_list(world):
    world.agreed()
    world.projects.forget(world.key)
    world.projects.add(str(world.folder))
    assert "not been allowed" in world.say("run it").message


def test_an_error_is_told_with_its_place_and_a_fixed_name_for_learning(world):
    world.agreed()
    world.write("tools/helper.py", "def go():\n    return {}['secret words']\n")
    world.write("main.py", "from tools.helper import go\n\ngo()\n")
    done = world.say("run it")
    assert done.status is ResultStatus.ERROR and "KeyError" in done.message and "tools\\helper.py, line 2" in done.message
    problem = world.runs.state().problems[0]
    assert (problem.name, problem.line, problem.text) == ("tools\\helper.py", 2, "KeyError: 'secret words'")
    kept = world.missions.view().history[0].actions[0]
    assert "secret" not in str(kept) and "helper" not in str(kept) and str(world.folder) not in str(kept)
    about = world.runs.operation(Action("CODE", RUN, (("item", 1),)))
    assert set(about.problems) == ERRORS | {OTHER} and not about.steps


@pytest.mark.parametrize("text, name", [
    ("class Mine(Exception): pass\nraise Mine('x')", OTHER), ("def broken(:\n", "SyntaxError"), ("import nothing_there", "ModuleNotFoundError"),
    ("raise SystemExit(4)", ""), ("print('Traceback is a word')\nraise SystemExit(4)", "")])
def test_every_kind_of_end_has_its_name(world, text, name):
    world.agreed().write("main.py", text)
    result = world.runs.execute(Action("CODE", RUN, (("item", world.projects.find(world.key, "main.py")[0]),)))
    assert result.outcome.value == "failed" and result.problem == name and result.is_allowed()


def test_a_long_program_does_not_hold_up_eren_and_can_be_stopped(world, monkeypatch):
    monkeypatch.setattr(code_runs, "LOOK_SECONDS", 0.5)
    world.agreed().write("main.py", "import time\nprint('begun', flush=True)\ntime.sleep(60)")
    assert "is running" in world.say("run it").message and world.runs.running
    assert "still running" in world.say("run the tests").message
    world.wait(lambda: world.runs.state().output == "begun\n")
    assert world.say("stop").message == "I stopped your program."
    world.wait(lambda: world.runs.state().ended == "stopped")
    assert not world.runs.running and world.say("stop") is None and world.say("stop the program") is None


def test_the_end_of_kyron_ends_the_program(world, monkeypatch):
    monkeypatch.setattr(code_runs, "LOOK_SECONDS", 0.3)
    world.agreed().write("main.py", "import time\ntime.sleep(60)")
    world.say("run it")
    world.control.close()
    world.wait(lambda: not world.runs.running)


def test_tests_are_run_and_told(world):
    world.agreed()
    assert "found no tests" in world.say("run the tests").message
    world.write("test_it.py", "def test_good():\n    pass\n\ndef test_bad():\n    assert 1 == 2\n")
    done = world.say("test it")
    assert "1 passed, 1 failed" in done.message and "test_it.py, line 5: test_bad: This is not true: 1 == 2" in done.message and done.status is ResultStatus.ERROR
    assert world.runs.state().tests == {"passed": 1, "failed": 1, "skipped": 0, "tool": "KYRON"}
    world.write("test_it.py", "def test_good():\n    pass\n")
    assert "are good: 1 passed" in world.say("run the tests").message


def test_checking_finds_mistakes_in_the_writing_and_carries_out_nothing(world):
    world.write("bad.py", "x = 1\nif x\n    pass\n")
    world.write("ran.py", f"open(r'{world.folder / 'made.txt'}', 'w')")
    told = world.say("what is wrong here?")
    assert "bad.py, line 2" in told.message and world.started == [] and not (world.folder / "made.txt").exists()
    world.write("bad.py", "x = 1\n")
    assert "no mistake in the writing" in world.say("check my code").message


def test_what_is_wrong_remembers_the_last_run(world):
    world.agreed().write("main.py", "1 / 0\n")
    world.say("run it")
    told = world.say("what is wrong with my code")
    assert "writing of your Python files is right" in told.message and "ZeroDivisionError" in told.message
    assert world.runs.state().problems[0].text.startswith("ZeroDivisionError")


def test_opening_goes_to_the_editor(world):
    world.write("tools/main.py", "x")
    before = world.control.news
    assert "several files" in world.say("open main.py at line 3").message and world.control.news == before
    assert "tools\\main.py, line 3" in world.say("open tools/main.py at line 3").message
    shown = world.control.do("results")["show"]
    assert shown["line"] == 3 and world.projects.way(shown["key"]) == "tools\\main.py" and world.control.news > before
    assert "line 9" in world.say("go to line 9").message and "no file" in world.say("open nothing.py in the editor").message


def test_the_git_state(world):
    assert "no Git repository" in world.say("what have I changed?").message
    git = lambda *what: subprocess.run([runner._GIT[0], "-C", str(world.folder), "-c", "user.name=Invented", "-c", "user.email=a@b.c", *what],  # noqa: E731
                                       check=True, capture_output=True)
    git("init", "-b", "main")
    git("add", "main.py")
    git("commit", "-m", "First words")
    assert "Nothing has changed" in world.say("git status").message
    world.write("main.py", "changed")
    world.write("வணக்கம்.py", "new")
    told = world.say("what have I changed?").message
    assert "branch main" in told and "main.py (changed)" in told and "வணக்கம்.py (new)" in told
    state = world.control.do("results")["git"]
    assert state["commits"] == ["First words"] and state["count"] == 2 and state["branch"] == "main"


def test_the_page_starts_only_after_a_yes(world):
    file = world.projects.find(world.key, "main.py")[0]
    assert "Shall I" in world.control.do(f"run {file}")["ask"] and world.started == []
    assert world.control.do(f"run {file} yes") == {}
    world.wait(lambda: world.runs.state().ended == "well")
    results = world.control.do("results")
    assert results["run"]["output"] == "hello\n" and results["run"]["running"] is False and world.control.do("stop") == {"stopped": False}
    assert world.control.do(f"check {world.key}") == {} and world.control.do(f"now {file}")["projects"][0]["key"] == world.key
    for wrong in ("run", "run x", "run 1 now", "test 5 yes yes", "results all", "stop 1"):
        with pytest.raises(ValueError):
            world.control.do(wrong)


def test_without_a_project_nothing_is_done(world):
    world.projects.forget(world.key)
    assert "No code project" in world.say("run it").message and world.say("hello") is None


@pytest.mark.parametrize("text, wish", [
    ("Run it", CodeWish("run")), ("please run main.py", CodeWish("run", "main.py")), ("run the tests again", CodeWish("test")), ("stop the program", CodeWish("stop")),
    ("open main.py at line 20", CodeWish("open", "main.py", 20)), ("open main.py in the editor", CodeWish("open", "main.py")), ("go to line 5", CodeWish("open", "", 5)),
    ("What's wrong with my code?", CodeWish("check")), ("what have I changed?", CodeWish("changes")),
    ("open main.py", None), ("run notepad", None), ("stop", None), ("what is wrong with kyron", None), ("write a program", None), ("how do I run the tests in pytest?", None),
    ("run it and delete everything", None), ("pip install pygame", None), ("push my code", None)])
def test_what_is_understood(text, wish):
    assert understand(text) == wish


def test_a_failed_run_becomes_a_problem_card_without_any_text_of_the_user(world, tmp_path):
    """Through EREN's real loop: the card knows the kind of error, never the code, the file or the words."""
    memory = Memory(ExperienceStore(tmp_path / "experience.sqlite3"))
    assert memory.begin(lambda: None)
    learner = Learner(memory)
    registry = ExecutorRegistry(watch=Monitor(learner).watch)
    registry.add(world.runs)
    world.missions, first = MissionManager(registry, MissionStore(tmp_path / "other.json")), world.missions
    world.control._missions = world.missions
    world.missions.start()
    world.agreed().write("main.py", "import secret_module_name\n")
    told = world.say("run it")
    assert "ModuleNotFoundError" in told.message
    number = learner.take_unsolved()
    card = memory.find(lambda card: card.number == number)
    assert number and card is not None and "ModuleNotFoundError" in str(card) and "secret_module_name" not in str(card) and "main.py" not in str(card)
    world.write("main.py", "assert_nothing = 1\n")
    assert "ended well" in world.say("run it").message
    first.stop()
