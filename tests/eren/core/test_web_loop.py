"""Web L2: EREN solves problems of its own actions and goes on, in the real composition over stand-ins for Windows."""

from __future__ import annotations

import logging
from collections.abc import Iterator

import pytest

from eren.core.contracts import ResultStatus
from eren.core.web_steps import KEPT_SECONDS
from integrations.windows.programs import Look
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    for app in ("notepad", "brave"):
        one.eren.set_app(app, True)
    yield one
    stop_all([one.eren])


def cards(made: Everything) -> list[dict]:
    return made.eren.experience()["cards"]


def test_a_window_that_comes_late_is_awaited_learned_and_known_the_next_time(made):
    made.programs.background.append(made.programs.install("brave"))  # it runs all the time
    made.programs.shows_late = 260  # looks at the windows: more than one start waits for
    answer = made.say("open brave and mute")
    assert answer.status is ResultStatus.COMPLETED and "Step 2" in answer.message and "longer than usual. I have learned that" in answer.message
    assert len(made.programs.started) == 1  # never a second start
    card, = cards(made)
    assert (card["title"], card["state"], card["category"]) == ("Brave shows no window after it was started", "verified", "Windows")
    assert any(name == "Cause" and "The window came only after" in text for name, text in card["rows"]) and any(name == "Evidence" and "I measured it" in text for name, text in card["rows"])
    made.programs.shown.clear()
    made.programs.shows_late = 260
    assert "I used my experience: look longer for its window" in made.say("open brave").message
    assert len(cards(made)) == 1 and len(made.programs.started) == 2


def test_without_a_window_eren_reports_keeps_it_unresolved_and_takes_the_solution(made):
    made.programs.shows = False
    answer = made.say("open brave")
    assert answer.status is ResultStatus.ERROR and "What I tried: look longer for its window" in answer.message and "I solved it by" in answer.message
    card, = cards(made)
    assert card["state"] == "unresolved" and ("Solution", "None yet") in card["rows"] and made.eren.experience()["numbers"]["review"] == 1
    assert "no solution yet" in made.eren.change_experience(f"worked {card['number']}") and cards(made)[0]["state"] == "unresolved"
    assert "Brave shows no window" in made.say("I solved it by updating Brave").message
    made.say("yes")
    card, = cards(made)
    assert card["state"] == "verified" and card["fields"]["solution"] == "updating Brave"


def test_a_message_window_is_looked_at_longer(made):
    made.programs.next_look = Look.MESSAGE
    made.say("open brave")
    card, = cards(made)
    assert (card["title"], card["state"]) == ("Brave shows only a message or start window", "unresolved") and len(made.programs.started) == 1


def test_an_older_window_is_never_taken_for_the_new_one(made):
    made.programs.open("brave")
    made.programs.shows = False
    made.say("open brave")
    answer = made.say("new window")
    assert answer.status is ResultStatus.ERROR and "is open" not in answer.message and len(made.programs.started) == 1
    assert "What I tried" not in answer.message  # nothing here could prove it


def test_what_cannot_be_undone_has_no_step():
    from eren.engines.sound import CHANGE_VOLUME, SoundExecutor
    from eren.engines.typing import TypingExecutor
    from eren.engines.windows import CLOSE, WindowExecutor
    from eren.planning.plan import Action
    assert WindowExecutor(None, None, None).operation(Action("DESK", CLOSE, ())) is None
    assert not SoundExecutor(None, None).operation(Action("SOUND", CHANGE_VOLUME, ())).steps
    assert not hasattr(TypingExecutor, "operation")


def test_a_stop_while_looking_longer_teaches_nothing(made):
    made.programs.shows = False
    looked = made.eren._apps._applications._programs.look_again

    def stopped(name, seconds, stop=None):
        stop.set()
        return looked(name, seconds, stop)
    made.eren._apps._applications._programs.look_again = stopped
    made.say("open brave")
    assert cards(made) == []


@pytest.mark.parametrize("text", ["open blender", "maximise blender", "type hello in notepad", "set volume to 300", "find nothing", "undo that"])
def test_what_eren_can_explain_itself_is_no_card(made, text):
    made.say(text)
    made.say("no")
    assert cards(made) == []


@pytest.mark.parametrize("text, times", [("maximise brave", 2), ("minimise brave", 2), ("close brave", 1)])
def test_a_window_that_does_not_change_is_asked_once_more_but_closing_never_is(made, text, times):
    made.desk.add("brave", "Mail - Brave")
    made.desk.add("notepad", "in front")
    asked: list[str] = []
    made.desk.ask = lambda window, what: asked.append(what) or 0  # Windows takes every request and does nothing
    made.say(text)
    made.say("yes")
    assert len(set(asked)) == 1 and len(asked) == times
    assert [card["state"] for card in cards(made)] == (["unresolved"] if times == 2 else [])


def test_the_front_is_asked_for_once_more(made):
    made.desk.add("brave", "Mail - Brave")
    made.desk.add("notepad", "in front")
    made.desk.keeps_front = True
    made.say("switch to brave")
    assert [what for _, what in made.desk.asked] == ["bring", "show again"] * 2  # each time in both ways
    assert cards(made)[0]["title"] == "A window does not come to the front"


@pytest.mark.parametrize("text, times", [("set volume to 30", 2), ("mute", 2), ("increase volume by 10", 1)])
def test_a_value_is_set_once_more_but_louder_never_happens_twice(made, text, times):
    device = made.speakers.device
    writes = []
    for name in [one for one in dir(device) if one.startswith("set")]:
        monkey = getattr(device, name)
        setattr(device, name, lambda *a, monkey=monkey: writes.append(a))  # it is taken, but nothing changes
    made.say(text)
    assert len(writes) == times, writes


# -- going on -------------------------------------------------------------------------------------------------------------


def test_go_on_begins_with_the_failed_step_and_repeats_none_that_was_done(made):
    made.eren.set_app("notepad", False)
    assert "OFF" in made.say("mute, open notepad and open brave").message
    answer = made.say("no")
    assert 'Say "go on" to try again from step 2, or "skip it"' in answer.message and not made.programs.started
    made.eren.set_app("notepad", True)
    sounds = len(made.speakers.device.asked)
    answer = made.say("Go on!")
    assert answer.kind == "steps" and answer.message.startswith("Step 2: Notepad is open") and "Step 3: Brave is open" in answer.message
    assert len(made.programs.started) == 2 and len(made.speakers.device.asked) == sounds
    assert made.say("go on").kind != "steps"  # there is nothing left


def test_skip_it_goes_on_without_the_step(made):
    made.programs.shows = False
    assert "1 later step was not started" in made.say("open brave and mute").message
    answer = made.say("skip it")
    assert answer.message.startswith("Step 2:") and "Step 1" not in answer.message and len(made.programs.started) == 1


def test_try_again_after_one_command_alone(made):
    made.programs.shows = False
    made.say("open brave")
    made.programs.shows = True
    assert "Brave is open" in made.say("try again").message and len(made.programs.started) == 2
    assert made.say("try again").kind != "app"


def test_a_plain_go_on_after_a_conversation_belongs_to_it(made):
    made.programs.shows = False
    made.say("open brave and mute")
    made.say("tell me about rivers")
    assert made.say("go on").kind != "steps"
    assert made.say("go on with the steps").kind == "steps"


@pytest.mark.parametrize("end", ["stop", "late"])
def test_a_stop_or_half_an_hour_forgets_them(made, end):
    clock = [0.0]
    made.eren._steps._clock = lambda: clock[0]
    made.programs.shows = False
    made.say("open brave and mute")
    if end == "stop":
        made.say("stop")
    else:
        clock[0] = KEPT_SECONDS
    assert made.say("skip it").kind != "steps" and made.say("try again").kind != "steps"


def test_no_name_or_text_gets_into_the_memory(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.space.add("c/zebrafinch.txt")
    made.space.opening.shows = False
    made.say("open zebrafinch.txt")
    made.say("yes")
    made.eren.stop()
    path = made.eren._experience.experience._store._path
    assert b"zebra" not in path.read_bytes().lower() and "zebra" not in caplog.text.lower()
    assert any(card["category"] == "Files" for card in cards(made))
