"""Web V3: EREN writes, repairs, changes and brings back programs, in the real composition and the real lock; only the AI is a stand-in."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator

import pytest

from eren.ai.web import Asked
from eren.core import web_composition
from eren.core import web_programs as w
from eren.core.contracts import ErenRequest, ResultStatus
from eren.engines.code import CodeProjects
from eren.engines import code_runs
from eren.engines.code_runs import RUN, TEST, TRY, CodeRuns
from eren.execution.registry import refused as web_refused
from eren.planning.plan import Action
from integrations.code.lock import PYTHON, Lock
from integrations.code.runner import Runner
from shared.storage.projects import ProjectStore
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_guess import Talking

pytestmark = pytest.mark.skipif(not (PYTHON / "python.exe").is_file(), reason="KYRON's own Python is not on this computer")
JOKE = "print('Why? Because.')"
WISH = "write a program that shows a joke"


class Open(Lock):
    """The real lock, which automated tests otherwise do not open."""

    def start(self, folder, arguments, environment=None):
        return self.really_start(folder, arguments, environment)


class Model:
    """Plans and writes what the test wants."""

    def __init__(self) -> None:
        self.plan = {"name": "joke box", "does": ["It shows a joke.", "You see it at once."], "needs": "nothing", "size": "small"}
        self.codes, self.told, self.how, self.asked, self.gate, self.stopped = [JOKE], [], Asked.ANSWERED, [], None, 0

    def think(self, question, form, coding, may_ask, limit):
        self.asked.append(question)
        return self.how, json.dumps(self.plan)

    def write(self, messages, may_ask):
        self.told.append(messages)
        if self.gate is not None:
            self.gate.wait(10)
        code = self.codes.pop(0) if len(self.codes) > 1 else self.codes[0]
        return self.how, f"```python\n{code}\n```" if self.how is Asked.ANSWERED else ""


class Writing(Talking):
    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        (folder / "C").mkdir(parents=True)
        self.place = folder / "C" / "Development" / "EREN programs"
        monkeypatch.setattr(web_composition, "create_code", lambda file, _: CodeProjects(ProjectStore(file), lambda *_: True, new_projects=folder / "C" / "Development", refused=lambda: ()))
        monkeypatch.setattr(web_composition, "create_code_runs", lambda projects: CodeRuns(projects, Runner(lock=Open())))
        super().__init__(monkeypatch, held, folder)
        monkeypatch.setattr(code_runs, "LOOK_SECONDS", 1.5)
        self.ai = self.eren._writer._ai = Model()
        self.shown = []
        self.eren._writer._explorer = lambda path: self.shown.append(path) or True

    def say(self, text: str):
        """As the other tests, but a trial in the real lock may take longer while many tests run."""
        results = Results()
        self.eren.add_observer(results)
        number = self.eren.submit(ErenRequest(text))
        assert wait_for(lambda: any(one.request_id == number for one in results.results), 60)
        return next(one for one in results.results if one.request_id == number)

    def view(self) -> dict:
        return self.eren.code("results")["program"]

    def text(self, name: str = "joke box") -> str:
        return (self.place / name / "main.py").read_text(encoding="utf-8")

    def written(self, *codes: str):
        self.ai.codes = list(codes) or [JOKE]
        self.say(WISH)
        return self.say("yes")


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Writing]:  # noqa: F811
    one = Writing(monkeypatch, paths, tmp_path / "stand-ins")
    yield one
    stop_all([one.eren, one.ollama])


def test_from_a_wish_to_a_program(made):
    plan = made.say(WISH)
    assert "• It shows a joke." in plan.message and plan.message.endswith("tell me what should be different.") and "answer yes or no" in plan.message
    assert made.ai.told == [] and not made.place.exists()  # nothing is written before the yes
    done = made.say("yes")
    assert done.status is ResultStatus.COMPLETED and "Why? Because." in done.message and "only you can see" in done.message and "it works" not in done.message.lower()
    assert made.text() == JOKE + "\n" and [path.name for path in made.place.iterdir()] == [".earlier", "joke box"]
    view = made.view()
    assert (view["name"], view["version"], view["does"], view["working"], view["step"]) == ("joke box", 1, ["It shows a joke.", "You see it at once."], False, "")
    assert "Why? Because." in made.say("run it").message or made.eren.code("results")["run"]["output"].startswith("Why?")
    assert "yes" not in made.say("run it").message  # it is locked in, so it needs no yes


@pytest.mark.parametrize("reply", ["no", "what a nice day", "mute"])
def test_without_a_yes_nothing_is_written(made, reply):
    made.say(WISH)
    said = made.say(reply)
    assert reply != "no" or said.message == w.DECLINED
    made.say("yes")
    assert made.ai.told == [] and not made.place.exists()


def test_a_plan_can_be_told_to_be_different(made):
    made.say(WISH)
    again = made.say("yes but with two jokes")
    assert again.reason == "question: plan" and "two jokes" in made.ai.asked[-1] and made.ai.told == []
    made.say("yes")
    assert "two jokes" in made.ai.told[0][1].content


@pytest.mark.parametrize("needs, wish, words", [("internet", "write a program that shows the weather", w.NOT_POSSIBLE["internet"]), ("other programs", "write a tool that opens excel", w.NOT_POSSIBLE["other programs"])])
def test_what_the_lock_forbids_is_said_before(made, needs, wish, words):
    made.ai.plan["needs"] = needs
    answer = made.say(wish)
    assert answer.status is ResultStatus.UNSUPPORTED and answer.message.startswith(words)
    made.say("yes")
    assert made.ai.told == []


def test_a_doubtful_need_and_a_large_wish(made):
    made.ai.plan["needs"] = "internet"
    assert w.LOCKED.strip() in made.say(WISH).message
    made.ai.plan.update(needs="nothing", size="large")
    assert made.say(WISH).message == w.TOO_LARGE and made.say("yes").kind == "chat"


def test_mistakes_are_repaired_and_the_reason_goes_to_the_ai(made):
    done = made.written("import requests\nprint(1)", "print(undefined)", "import tkinter\nr = tkinter.Tk()\ntkinter.Button(r, text='Add', command=lambda: 1 / 0).pack()\nr.mainloop()", JOKE)
    assert "after 4 tries" in done.message and made.text() == JOKE + "\n"
    reasons = [messages[-1].content for messages in made.ai.told[1:]]
    assert "no module requests" in reasons[0] and "NameError" in reasons[1] and "ZeroDivisionError" in reasons[2]  # also a button that nobody has pressed yet


def test_after_four_tries_it_ends_honestly(made):
    failed = made.written("print(undefined)")
    assert failed.status is ResultStatus.ERROR and "4 times" in failed.message and "NameError" in failed.message and len(made.ai.told) == 4
    assert [path.name for path in made.place.iterdir()] == [] and made.eren.code("show")["recent"] == []


def test_a_change_keeps_the_version_before_and_go_back_brings_it_back(made):
    made.written()
    made.ai.codes = ["print('two jokes')"]
    changed = made.say("change it: show two jokes")
    assert "two jokes" in changed.message and made.text() == "print('two jokes')\n" and made.view()["version"] == 2
    asked = made.ai.told[-1][1].content
    assert JOKE in asked and "show two jokes" in asked and WISH in asked
    back = made.say("go back")
    assert "show two jokes" in back.message and made.text() == JOKE + "\n" and made.view()["version"] == 1
    assert made.say("go back").message == w.FIRST_VERSION.format(name="joke box")


def test_a_change_that_fails_leaves_everything_as_it_was(made):
    made.written()
    made.ai.codes = ["print(undefined)"]
    failed = made.say("change it: show two jokes")
    assert "is as it was before" in failed.message and made.text() == JOKE + "\n" and made.view()["versions"] == 1


def test_a_complaint_in_own_words_is_asked_first(made):
    assert "Shall I change" not in made.say("the button does not work").message
    made.written()
    made.ai.codes = ["print('better')"]
    asked = made.say("the joke is too short, make the text longer")
    before = made.text()
    if "Shall I change" not in asked.message:
        asked = made.say("make the text longer")
    assert asked.message.startswith("Shall I change \"joke box\"") and made.text() == before == JOKE + "\n"
    assert made.say("yes").reason == "ready" and made.text() == "print('better')\n"


def test_a_trial_harms_nothing_that_the_program_has_kept(made):
    made.written("open('kept.txt', 'a').write('x')\nprint('ok')")
    assert (made.place / "joke box" / "kept.txt").read_text() == "x"  # once, from the real start only
    made.ai.codes = ["import os\nos.remove('kept.txt')\nprint(undefined)"]
    made.say("change it: delete everything")
    assert (made.place / "joke box" / "kept.txt").read_text() == "x"


def test_commands_go_on_while_a_program_is_written(made):
    made.say(WISH)
    made.ai.gate = threading.Event()
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("yes"))
    assert wait_for(lambda: made.ai.told) and made.view()["step"] == "Writing it (1 of 4)" and made.view()["name"] == "joke box" and made.eren.progress() == "Writing it (1 of 4)"
    assert made.say("mute").kind == "sound" and made.say("make a quiz with a window").message == w.BUSY
    assert not any(one.request_id == number for one in results.results)
    made.ai.gate.set()
    assert wait_for(lambda: any(one.request_id == number and one.reason == "ready" for one in results.results), 20)


@pytest.mark.parametrize("when", ["writing", "trying"])
def test_stop_ends_it_and_keeps_nothing(made, when):
    if when == "trying":
        made.ai.codes = ["import time\nprint('on')\ntime.sleep(60)"]
    else:
        made.ai.gate = threading.Event()
    made.say(WISH)
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("yes"))
    assert wait_for(lambda: made.view()["step"].startswith("Trying" if when == "trying" else "Writing"), 10)
    made.eren.submit(ErenRequest("stop"))
    if made.ai.gate is not None:
        made.ai.gate.set()
    assert wait_for(lambda: any(one.request_id == number for one in results.results), 8)
    assert next(one for one in results.results if one.request_id == number).message == w.STOPPED and made.eren._writer._store.names() == () and not made.view()["working"]


def test_not_in_gaming_mode_and_not_without_the_ai(made):
    made.ai.how = Asked.NOT_ASKED
    assert made.say(WISH).message == w.NO_AI
    made.say("gaming mode")
    made.say("no")
    assert made.say(WISH).message == w.GAMING


def test_the_newest_question_has_the_yes(made):
    made.desk.add("brave", "Mail - Brave")
    made.say(WISH)
    made.say("close brave")
    assert made.say("yes").kind == "window" and made.ai.told == []
    made.say("close brave")
    made.say(WISH)
    made.say("yes")
    made.say("yes")
    assert len(made.ai.told) == 1 and made.done()["window"] == 1


def test_programs_are_listed_and_started_by_their_name(made):
    assert made.say("show my programs").message == w.NONE_YET
    made.written()
    made.ai.plan["name"] = "second one"
    made.written("print('second')")
    assert made.say("show my programs").message.splitlines()[1:3] == ["second one", "joke box"]
    assert made.say("start the program joke box").status is ResultStatus.COMPLETED and made.view()["name"] == "joke box"
    assert "no program with the name" in made.say("start the program zebrafinch").message


def test_the_executor_tries_only_programs_of_eren_and_tests_none_of_them(made, tmp_path):
    made.written()
    projects, runs = made.eren._code._projects, made.eren._code._runs
    own = projects.program_key("joke box")
    assert runs.execute(Action("CODE", TEST, (("item", own),))).outcome.value == "refused"
    (tmp_path / "game").mkdir()
    (tmp_path / "game" / "main.py").write_text("print(1)")
    foreign = projects.find(projects.add(str(tmp_path / "game")), "main.py")[0]
    assert runs.execute(Action("CODE", TRY, (("item", foreign),))).outcome.value == "refused"
    assert "clear yes" in runs.execute(Action("CODE", RUN, (("item", foreign),))).message


def test_files_and_buttons_of_the_page(made):
    made.written()
    key = made.view()["key"]
    assert made.eren.give_file(key, "photo.jpg", b"x") == {"name": "photo.jpg"} and made.view()["files"] == 1
    assert "problem" in made.eren.give_file(key + 1, "photo.jpg", b"x") and "problem" in made.eren.give_file(key, "../x", b"x")
    assert made.eren.code("program folder") == {} and made.shown == [made.place / "joke box"]
    assert made.eren.code("program back") == {"told": w.FIRST_VERSION.format(name="joke box")}
    with pytest.raises(ValueError):
        made.eren.code("program delete")


def test_the_user_is_told_to_give_files(made):
    made.ai.plan["needs"] = "nothing"
    assert "Give it files" in made.say("write a program that lists my photos").message
    made.ai.codes = ["from tkinter import filedialog\nprint(filedialog.askdirectory())", "import os\nprint(len(os.listdir('files')), 'files')"]
    done = made.say("yes")
    assert "after 2 tries" in done.message and "0 files" in done.message and w.GIVE.strip() in done.message and "locked in" in made.ai.told[1][-1].content
    made.eren.give_file(made.view()["key"], "a.jpg", b"x")
    assert "1 files" in made.eren.code("results")["run"]["output"] or made.say("run it").status is ResultStatus.COMPLETED and "1 files" in made.eren.code("results")["run"]["output"]


def test_nothing_of_it_is_logged_or_in_a_mission(made, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    made.ai.plan["name"] = "zebrafinch"
    made.ai.codes = ["print('zebrafinch')"]
    made.say("write a program about a zebrafinch")
    made.say("yes")
    made.say("change it: more zebrafinch")
    assert "zebrafinch" in made.text("zebrafinch") and "zebrafinch" not in caplog.text and "zebrafinch" not in json.dumps(made.eren.mission_list())
    kept = [path.name for path in paths.runtime.rglob("*") if path.is_file() and path.name != "instance.lock" and b"zebrafinch" in path.read_bytes()]
    assert set(kept) <= {"projects.json"}


WINDOW = "import tkinter as tk\nr = tk.Tk()\nr.title('{0}')\ntk.Label(r, text='{0}').pack()\nr.mainloop()"


def test_a_program_with_a_window_is_open_after_the_first_time_and_after_a_change(made):
    assert w.WINDOW in made.written(WINDOW.format("one")).message
    runs = made.eren._code._runs
    assert wait_for(lambda: runs.running)
    made.ai.codes = [WINDOW.format("two")]
    changed = made.say("change it: call it two")
    assert w.WINDOW in changed.message, changed.message
    assert wait_for(lambda: runs.running) and "two" in made.text()
    assert made.say("stop the program").reason == "stopped" and wait_for(lambda: not runs.running)


def test_a_trial_that_could_not_begin_is_never_taken_for_the_one_before(made, monkeypatch):
    made.written()
    runs = made.eren._code._runs
    real = runs.execute
    monkeypatch.setattr(runs, "execute", lambda action: web_refused("not now") if action.action == TRY else real(action))
    made.ai.codes = ["print('never tried')"]
    answer = made.say("change it: show two jokes")
    assert answer.status is ResultStatus.ERROR and answer.message == "not now" and made.text() == JOKE + "\n"


def test_a_change_right_after_the_start_still_tries_the_new_version(made, monkeypatch):
    monkeypatch.setattr(code_runs, "TRY_SECONDS", 2.0)
    made.written("import time\nprint('on', flush=True)\ntime.sleep(60)")
    made.ai.codes = ["print(undefined)", "print('good')"]
    assert "after 2 tries" in made.say("change it: end at once").message and made.text() == "print('good')\n"


def test_the_owners_sentence_changes_the_program_that_is_there(made):
    """2026-12-27: "make a New Game button in snake game" had made a second game."""
    made.ai.plan["name"] = "snake game"
    made.written()
    made.ai.codes = ["print('with a button')"]
    changed = made.say("make a New Game button in snake game")
    assert changed.reason == "ready" and "I have changed \"snake game\"" in changed.message and made.text("snake game") == "print('with a button')\n"
    assert made.eren._writer._store.names() == ("snake game",) and "New Game button" in made.ai.told[-1][1].content and JOKE in made.ai.told[-1][1].content


def test_the_program_that_is_open_in_develop_is_meant_also_after_a_restart(made):
    made.written()
    made.eren._writer._last = None  # as after a restart
    asked = "Shall I change \"joke box\""
    assert asked not in made.say("add a new game button").message
    made.eren.code(f"now {made.view()['key']}")  # the user opens it in Develop
    made.ai.codes = ["print('with a button')"]
    assert asked in made.say("add a pause button").message and made.say("yes").reason == "ready" and made.text() == "print('with a button')\n"
    assert made.say("add a second button to this program").reason == "ready"


def test_a_second_program_with_the_same_name_is_told_before(made):
    made.written()
    plan = made.say(WISH)
    assert "You have \"joke box\" already" in plan.message
    made.say("no")


def test_a_file_of_the_users_own_project_is_not_changed_and_that_is_said(made, tmp_path):
    (tmp_path / "game").mkdir()
    (tmp_path / "game" / "main.py").write_text("print(1)")
    projects = made.eren._code._projects
    projects.shown(projects.find(projects.add(str(tmp_path / "game")), "main.py")[0])
    assert made.say("add a button to main.py").message == w.NOT_MINE == made.say("change it: add a button").message
    assert (tmp_path / "game" / "main.py").read_text() == "print(1)" and made.ai.told == []


def test_an_older_single_file_of_eren_gets_a_folder_and_can_be_changed(made):
    projects = made.eren._code._projects
    place = projects.programs_place(make=True)
    (place / "shows_random_joke.py").write_text(JOKE + "\n")
    projects.shown(projects.find(projects.present()[0], "shows_random_joke.py")[0])
    made.ai.codes = ["print('two')"]
    assert made.say("change it: show two jokes").reason == "ready" and made.text("shows random joke") == "print('two')\n" and (place / "shows_random_joke.py").read_text() == JOKE + "\n"
    made.say("go back")
    assert made.text("shows random joke") == JOKE + "\n"


DOUBTFUL = "import tkinter as tk\nr = tk.Tk()\ndef tick():\n    r.after(100, tick)\ndef start():\n    tick()\ntk.Button(r, text='Start', command=start).pack()\nr.mainloop()\n# {0}"


def test_a_doubtful_version_is_improved_once_and_otherwise_kept(made):
    done = made.written(DOUBTFUL.format("one"), DOUBTFUL.format("two"), JOKE)
    assert "after 2 tries" in done.message and "two" in made.text() and "twice as fast" in made.ai.told[1][-1].content and len(made.ai.told) == 2
    made.ai.codes = [DOUBTFUL.format("three"), "print(undefined)"]
    kept = made.say("change it: make it better")
    assert kept.reason == "ready" and w.WINDOW in kept.message and "three" in made.text()  # it runs, and nothing better came


@pytest.mark.parametrize("text", ["open main.py at line 1 and then check my code", "mute and show my windows"])
def test_known_commands_come_first(made, text):
    made.written()
    told = len(made.ai.told)
    assert made.say(text).kind == "steps" and len(made.ai.told) == told
