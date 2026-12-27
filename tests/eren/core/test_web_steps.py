"""Web M5-C: a typed stop, several steps and help, in the real composition over stand-ins for Windows."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator

import pytest

from eren.core import web_facade, web_steps
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from eren.conversation.control import HELP
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.ai.test_web_ai import chats
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_facade import eren as with_model, fake  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

STEP = "Step {}: "


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    one.eren.set_app("notepad", True)
    one.eren.set_app("brave", True)
    yield one
    stop_all([one.eren])


def texts(made: Everything) -> list[str]:
    return [tab.text for tabs in made.notes.tabs.values() for tab in tabs if tab.text]


# -- several steps ---------------------------------------------------------------------------------------------------


def test_the_owners_example(made):
    answer = made.say("Open Notepad and type KYRON is running")
    assert (answer.kind, answer.status) == ("steps", ResultStatus.COMPLETED)
    first, second = answer.message.split("\n")
    assert first.startswith("Step 1: Notepad") and second.startswith("Step 2: Typed into a new tab of Notepad")
    assert texts(made) == ["KYRON is running"] and len(made.programs.started) == 1


def test_notepad_that_is_open_already_needs_no_question(made):
    made.programs.open("notepad")
    made.notes.window("my diary")
    answer = made.say("open notepad and type hello")
    assert "Step 1: Notepad is open already.\nStep 2: Typed" in answer.message and made.programs.started == []
    assert texts(made) == ["my diary", "hello"]
    assert made.say("switch").kind != "app"  # the question that was not needed is gone
    assert "Shall I switch to it" in made.say("open notepad and mute").message  # here it matters


@pytest.mark.parametrize("text", ["find zebra, open 1 and then type finished in notepad", "find zebra and open 1, type finished in notepad",
                                  "find files named zebra, then open 1 and type finished in notepad"])
def test_a_name_ends_where_the_next_command_begins(made, text):
    made.space.add("c/zebra.txt")
    answer = made.say(text)
    assert answer.status is ResultStatus.COMPLETED and "Step 3: Typed" in answer.message
    assert made.done()["file"] == 1 and texts(made) == ["finished"]


def test_a_name_may_hold_and_and_a_comma(made):
    for name in ("salt and pepper.txt", "rock and play.txt", "one, two.txt"):
        made.space.add(f"c/{name}")
        assert f"1. {name} (" in made.say(f"find {name}").message
        assert f"\"{name}\" is open" in made.say(f"open {name}").message
    assert "\"salt and pepper.txt\" is open" in made.say("open salt and pepper.txt and mute").message
    assert made.done()["sound"] == 1


def test_five_steps_in_their_order_and_every_one_is_its_own_mission(made):
    made.space.add("c/plan.txt")
    answer = made.say("mute, set volume to 30, show recent files, open 1 and then type done in notepad")
    assert answer.status is ResultStatus.COMPLETED and [f"Step {n}: " in answer.message for n in range(1, 7)] == [True] * 5 + [False]
    assert made.done() == {"app": 0, "file": 1, "window": 0, "sound": 2, "typing": 1, "power": 0}
    assert len(made.eren.missions().history) == 4


@pytest.mark.parametrize("text, says", [
    ("mute and open notepad and unmute and mute and unmute and mute", web_steps.TOO_MANY),
    ("shut down and mute", web_steps.NOT_LAST), ("mute, put the pc to sleep, unmute", web_steps.NOT_LAST),
    ("open notepad and delete budget.pdf", "This step is not possible: \"delete budget.pdf\". I cannot delete"),
    ("mute and set volume to 150", "This step is not possible: \"set volume to 150\". The volume can only be"),
    ("open notepad and tell me a joke", "I do not understand this step: \"tell me a joke\". Nothing was started."),
    ("mute and open the pod bay doors", "I do not understand this step: \"open the pod bay doors\"."),
    ("mute and restart my pc", "This step is not possible: \"restart my pc\".")])
def test_nothing_starts_if_one_step_is_not_possible(made, text, says):
    answer = made.say(text)
    assert says in answer.message and "Nothing was started." in answer.message and answer.status is ResultStatus.UNSUPPORTED
    assert set(made.done().values()) == {0} and made.eren.missions().history == ()


@pytest.mark.parametrize("text", ["I like cats and dogs", "volume and mass are different", "find salt and pepper",
                                  "tell me about files and folders", "write a poem and a song"])
def test_conversation_with_and_stays_conversation(made, text):
    assert made.say(text).kind not in ("steps", "control") and set(made.done().values()) == {0}


def test_the_first_failure_ends_the_rest(made):
    made.speakers.device.obeys = False
    answer = made.say("show recent files and mute and open notepad")
    assert answer.status is ResultStatus.UNSUPPORTED and "1 later step was not started." not in answer.message  # nothing to list
    made.space.add("c/plan.txt")
    answer = made.say("show recent files, mute, open notepad and type hello")
    assert "Step 2: " in answer.message and "read something else afterwards" in answer.message and "2 later steps were not started." in answer.message
    assert answer.status is ResultStatus.ERROR and made.programs.started == [] and texts(made) == []


# -- questions in the middle ---------------------------------------------------------------------------------------------


def test_a_yes_goes_on_with_the_remaining_steps(made):
    made.eren.set_app("notepad", False)
    question = made.say("mute, open notepad and type hello")
    assert "Step 2: Notepad is OFF for me. Shall I turn it ON" in question.message and "(After that: 1 more step.)" in question.message
    assert made.done()["sound"] == 1 and made.programs.started == []
    answer = made.say("yes")
    assert answer.kind == "steps" and "Step 1: " in answer.message and "Step 3: Typed" in answer.message
    assert texts(made) == ["hello"] and made.done()["sound"] == 1  # the first step was not done again
    assert made.say("yes").kind != "steps" and texts(made) == ["hello"]


@pytest.mark.parametrize("reply", ["no", "good night", "unmute", "show recent files", "stop"])
def test_anything_else_drops_the_remaining_steps(made, reply):
    made.eren.set_app("notepad", False)
    made.say("open notepad and type hello")
    answer = made.say(reply)
    assert reply != "no" or "1 later step was not started." in answer.message
    made.say("yes")
    assert texts(made) == [] and made.programs.started == [] and not made.apps.is_on("notepad")


@pytest.mark.parametrize("other", ["show recent files", "unmute", "show my windows", "find plan"])
def test_another_command_is_no_answer_and_starts_none_of_the_remaining_steps(made, other):
    made.space.add("c/plan.txt")
    made.desk.add("brave", "Mail - Brave")
    made.say("close brave and set volume to 7")
    assert made.say(other).kind != "steps" and made.speakers.device.level != 7
    made.say("yes")
    assert made.speakers.device.level != 7 and made.desk.asked == []


def test_questions_of_files_and_windows(made):
    made.space.add("c/letter.docx")
    made.desk.add("brave", "Mail - Brave")
    assert "Windows would open" in made.say("open letter.docx, close brave and mute").message
    assert "closes all its tabs" in made.say("yes").message and made.space.opening.started and made.done()["sound"] == 0
    assert made.say("yes").status is ResultStatus.COMPLETED and made.done()["sound"] == 1


def test_shutdown_only_after_its_own_yes(made):
    question = made.say("mute and shut down my pc")
    assert "Shall the PC shut down now?" in question.message and made.pc.asked == [] and made.done()["sound"] == 1
    assert "I asked Windows to shut down." in made.say("yes").message and made.pc.asked == ["shut down"]
    made.say("unmute and put the pc to sleep")
    made.say("no")
    made.say("yes")
    assert made.pc.asked == ["shut down"]


# -- the typed stop ------------------------------------------------------------------------------------------------------


def endless(made: Everything, monkeypatch) -> threading.Event:
    """Typing waits for its new tab for ever; return the sign that it waits."""
    waits = threading.Event()
    made.notes.window()
    made.notes.adds = 0
    monkeypatch.setattr(made.pad, "_clock", lambda: 0.0)
    monkeypatch.setattr(made.pad, "_sleep", lambda seconds: (waits.set(), time.sleep(0.01)))
    return waits


def test_stop_ends_the_present_step_and_nothing_later_begins(made, monkeypatch):
    waits, results = endless(made, monkeypatch), Results()
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("mute, type hello in notepad and unmute"))
    assert waits.wait(5) and made.eren.progress() == "Step 2 of 3"
    waiting = [made.eren.submit(ErenRequest(text)) for text in ("volume 20", "show recent files")]
    made.eren.submit(ErenRequest("EREN, stop"))
    assert wait_for(lambda: len(results.results) == 4)
    first, *others, stop = results.results
    assert "You stopped me" in first.message and first.message.endswith("1 later step was not started.")
    assert [(one.request_id, one.message) for one in others] == [(number, web_facade.NOT_BEGUN) for number in waiting]
    assert stop.message == "I stopped what I was doing. 2 waiting messages were not started."
    assert [what for what, _ in made.speakers.device.asked] == ["muted"] and made.eren.progress() == ""
    assert made.say("volume 20").status is ResultStatus.COMPLETED  # and everything works again


def test_stop_also_counts_if_the_present_step_still_succeeds(made, monkeypatch):
    """A step that is too quick to be stopped is done, but no later one begins."""
    results, real = Results(), made.speakers.device.set_muted

    def mute(muted: bool) -> None:
        real(muted)
        made.eren.submit(ErenRequest("stop"))
    monkeypatch.setattr(made.speakers.device, "set_muted", mute)
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("mute and type hello in notepad"))
    assert wait_for(lambda: len(results.results) == 2)
    assert "is muted" in results.results[0].message and "1 later step was not started." in results.results[0].message
    assert made.speakers.device.silent and texts(made) == []


def test_stop_ends_the_countdown(made, monkeypatch):
    runs = threading.Event()
    monkeypatch.setattr(made.power.executor, "_clock", lambda: 0.0)
    monkeypatch.setattr(made.power.executor, "_sleep", lambda seconds: (runs.set(), time.sleep(0.01)))
    for word in ("cancel shutdown", "stop"):
        runs.clear()
        made.say("shut down")
        made.eren.submit(ErenRequest("yes"))
        assert runs.wait(5)
        assert made.say(word).message == web_facade.STOPPED and made.pc.asked == []


def test_stop_ends_a_search(made, monkeypatch):
    made.space.add("c/plan.txt")
    finder, begun, results = made.space.files._finder, threading.Event(), Results()
    real = finder.search

    def search(query, enough):
        begun.set()
        assert wait_for(enough)
        return real(query, enough)
    monkeypatch.setattr(finder, "search", search)
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("show recent files"))
    assert begun.wait(5) and made.say("stop").message == web_facade.STOPPED
    assert results.results[0].message == "You stopped the search."


def test_stop_ends_the_models_answer(with_model, fake):  # noqa: F811
    fake.chat_gate = threading.Event()
    results = Results()
    with_model.add_observer(results)
    with_model.submit(ErenRequest("tell me a story"))
    assert wait_for(lambda: len(chats(fake)) == 1)
    with_model.submit(ErenRequest("stop"))
    assert wait_for(lambda: len(results.results) == 2, 5)
    # the model answers on its own thread since M5-H, so either may come first
    assert {one.message for one in results.results} == {"I stopped this answer.", web_facade.STOPPED} and len(chats(fake)) == 1


def test_work_that_cannot_be_stopped_in_its_first_moment_is_stopped_soon(made, monkeypatch):
    waits, tries = endless(made, monkeypatch), []
    real = made.eren.cancel_answer

    def cancel(number: int) -> bool:
        tries.append(number)
        return len(tries) > 3 and real(number)
    monkeypatch.setattr(made.eren, "cancel_answer", cancel)
    made.eren.submit(ErenRequest("type hello in notepad"))
    assert waits.wait(5) and made.say("stop").message == web_facade.STOPPED and len(tries) > 3


def test_stop_while_nothing_runs(made):
    assert made.say("stop").message == web_facade.NOTHING_RUNNING
    made.eren.set_app("notepad", False)
    made.say("open notepad")
    assert "nothing" in made.say("stop").message.lower() and made.say("yes").kind != "app" and made.programs.started == []


# -- help, hints and what does not exist ----------------------------------------------------------------------------------------


def test_help_and_what_does_not_exist_do_not_reach_the_model(made):
    assert (made.say("What can you do?").message, made.say("what can you do").kind) == (HELP, "control")
    for command in ("open notepad", "show my windows", "minimise brave", "switch to notepad", "close this window", "increase volume",
                    "set volume to 40", "mute", "find budget", "show recent files", "open 2", "open my C workspace",
                    "type hello in Notepad", "scroll down in Notepad", "shut down my PC", "put the PC to sleep", "open youtube",
                    "search google for blender", "gaming mode", "creation mode", "normal mode", "how is my PC doing",
                    "is a game running", "this is a game", "show my games", "remove 1 from my games"):
        assert f"\"{command}\"" in HELP and web_steps.judge(command) in ("yes", "last"), command
    answer = made.say("delete budget.pdf")
    assert answer.message.startswith("I cannot delete") and answer.status is ResultStatus.UNSUPPORTED


def test_a_hint_is_done_only_after_yes(made):
    made.speakers.device.level = 40
    for words, reply in (("turn it up", "no"), ("its too quiet", "good night"), ("i cannot hear it", "mute")):
        assert made.say(words).message == "Did you mean: increase volume? Please answer yes or no."
        made.say(reply)
        made.say("yes")
        assert made.speakers.device.level == 40
    assert made.say("it is too loud").message == "Did you mean: decrease volume? Please answer yes or no."
    assert made.speakers.device.level == 40 and "30%" in made.say("yes").message
    made.say("yes")
    assert made.speakers.device.level == 30


def test_a_typing_mistake_is_asked_and_done_only_after_yes(made):
    assert made.say("opne notepad").message == "Did you mean: open notepad? Please answer yes or no."
    assert made.programs.started == []
    assert made.say("no").message == web_steps.DECLINED and made.say("yes").kind != "app" and made.programs.started == []
    for reply in ("good night", "mute"):
        made.say("opne notepad")
        made.say(reply)
        made.say("yes")
        assert made.programs.started == []
    assert "Did you mean" in made.say("opne notepad please").message or "Did you mean" in made.say("open notpad").message  # after a no, these words are not asked again
    assert made.say("yes").kind == "app" and len(made.programs.started) == 1


def test_a_mistake_in_several_steps_is_asked_for_all_of_them(made):
    answer = made.say("opne notepad and type helo wrld")
    assert answer.message == "Did you mean: open notepad and type helo wrld? Please answer yes or no." and answer.kind == "control"
    assert made.programs.started == [] and texts(made) == []
    done = made.say("yes")
    assert done.kind == "steps" and "Step 2: Typed" in done.message and texts(made) == ["helo wrld"]


def test_what_is_typed_and_searched_stays_as_it_is(made):
    assert "type Helo  Wrld in notepad" in made.say("type Helo  Wrld in notpad").message
    made.say("yes")
    assert texts(made) == ["Helo  Wrld"]
    assert "Did you mean" not in made.say("find budgt").message


def test_a_mistake_in_shutdown_still_leads_to_the_normal_question(made):
    assert made.say("shut dwon my pc").message.startswith("Did you mean: shut down my pc?") and made.done()["power"] == 0
    after = made.say("yes")
    assert after.kind == "power" and after.reason.startswith("question") and made.done()["power"] == 0
    made.say("no")


def test_an_open_window_with_that_name_comes_first(made):
    made.programs.open("notepad")
    assert "Did you mean: close brave?" in made.say("close brvae").message
    assert "Did you mean" not in made.say("close notepad").message


# -- privacy, errors and the end ------------------------------------------------------------------------------------------------


def test_steps_are_saved_and_logged_nowhere(made, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    made.space.add("c/zebrafinch.txt")
    made.say("open zebrafinch.txt and type zebrafinch words in notepad")
    made.say("open notepad and fly to zebrafinch")
    made.say("open zebrafinch")
    made.say("type zebrafinch in notpad")
    made.say("no")
    assert "zebrafinch" not in paths.missions.read_text(encoding="utf-8").lower()
    assert "zebrafinch" not in caplog.text.lower() and texts(made) == ["zebrafinch words"]


def test_an_error_in_a_step_is_honest_and_ends_everything(made, monkeypatch):
    def broken(text: str) -> int:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.typing, "keep", broken)
    answer = made.say("type hello in notepad and mute")
    assert answer.status is ResultStatus.ERROR and "zebrafinch" not in answer.message and made.done()["sound"] == 0
    assert made.eren.progress() == "" and made.say("mute").status is ResultStatus.COMPLETED


def test_the_end_of_kyron_during_a_step(made, monkeypatch):
    waits = endless(made, monkeypatch)
    made.eren.submit(ErenRequest("type hello in notepad and mute"))
    assert waits.wait(5)
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 3 and made.eren.status().state is FacadeState.STOPPED and made.done()["sound"] == 0
