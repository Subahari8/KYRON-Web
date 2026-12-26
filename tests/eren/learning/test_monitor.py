"""Web L2: the closed loop, with an invented video editor that is built like the later connection to a real one."""

from __future__ import annotations

from pathlib import Path

import pytest

from eren.execution.registry import ActionOutcome, ActionResult, ExecutorMetadata, ExecutorRegistry, PartialChanges, completed, refused
from eren.learning.extract import Learner
from eren.learning.memory import Memory
from eren.learning.monitor import Monitor
from eren.learning.operations import Need, Operation, Step
from eren.planning.plan import Action
from shared.storage.experience import ExperienceStore

CAPTIONS = Action("EDITOR", "ADD_CAPTIONS", ())


def failed(problem: str, text: str = "It did not work.") -> ActionResult:
    return ActionResult(ActionOutcome.FAILED, text, PartialChanges.NO, problem=problem)


class Editor:
    """Adds captions only if there is a transcript. ``asked`` is everything that was really done."""

    def __init__(self) -> None:
        self.transcript, self.captions, self.asked, self.version = False, False, [], "1.7.0"
        self.can_transcribe, self.results, self.steps, self.needs_transcript = True, [], (), True

    metadata = ExecutorMetadata("EDITOR", "Invented editor", "1", 10.0)
    capabilities = frozenset({"ADD_CAPTIONS"})

    def shutdown(self) -> None: ...

    def execute(self, action: Action) -> ActionResult:
        self.asked.append("captions")
        if self.results:
            return self.results.pop(0)
        if self.needs_transcript and not self.transcript:
            return failed("no captions", "The captions are not on the timeline.")
        self.captions = True
        return completed("The captions are on the timeline.")

    def _transcribe(self) -> ActionResult:
        self.asked.append("transcribe")
        self.transcript = self.can_transcribe
        return completed("There is a transcript.") if self.can_transcribe else failed("no speech")

    def operation(self, action: Action) -> Operation:
        need = Need("transcript", "transcribe the clip first", "The clip had no transcript", lambda: self.transcript, self._transcribe)
        return Operation("editor", "Invented Editor", "Video editing", {"no captions": "Captions cannot be added", "slow": "The editor is slow", "odd": "Something odd happens"},
                         {"slow": self.steps, "odd": self.steps}, (need,) if self.needs_transcript else (), lambda: self.version)


class World:
    def __init__(self, folder: Path) -> None:
        self.days, self.clock, self.path = 0.0, 0.0, folder / "e.sqlite3"
        self.editor = Editor()
        self.start()

    def start(self) -> None:
        self.memory = Memory(ExperienceStore(self.path), now=lambda: 1_790_000_000.0 + self.days * 86400)
        assert self.memory.begin(lambda: None)
        self.learner = Learner(self.memory)
        registry = ExecutorRegistry(watch=Monitor(self.learner, clock=lambda: self.clock).watch)
        registry.add(self.editor)
        self.executor = registry.executor_for("EDITOR")

    def do(self) -> ActionResult:
        self.editor.asked.clear()
        return self.executor.execute(CAPTIONS)

    def step(self, name: str, *results: ActionResult, lasting: bool = True, seconds: float = 0, cause: str = "Not proven") -> Step:
        left = list(results)

        def do(known: float) -> ActionResult:
            self.editor.asked.append(name if not known else f"{name} {known:.0f}")
            self.clock += seconds
            return left.pop(0) if len(left) > 1 else left[0]
        return Step(name, f"{name} it", do, lasting, cause)


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def test_the_owners_example_fails_once_is_solved_proven_kept_and_avoided(world):
    result = world.do()
    assert result.completed and world.editor.asked == ["captions", "transcribe", "captions"] and world.editor.captions
    assert "transcribe the clip first" in result.message and "I have learned that" in result.message
    card, = world.memory.cards()
    assert (card.said, card.cause, card.solution, card.state, card.about, card.version, card.worked) == (
        "Captions cannot be added", "The clip had no transcript", "Transcribe the clip first", "verified", "Invented Editor", "1.7.0", 1)
    assert card.events[-1].what == "worked" and "I measured it" in card.events[-1].note
    world.start()  # KYRON is restarted
    world.editor.transcript = False  # another clip
    result = world.do()
    assert result.completed and world.editor.asked == ["transcribe", "captions"]  # the failure did not happen again
    assert "I used my experience: transcribe the clip first" in result.message
    assert len(world.memory.cards()) == 1 and world.memory.cards()[0].worked == 2
    assert world.do().message == "The captions are on the timeline." and world.editor.asked == ["captions"]  # nothing is missing, so nothing is done first


def test_what_was_missing_and_cannot_be_provided_is_unresolved(world):
    world.editor.can_transcribe = False
    result = world.do()
    assert not result.completed and world.editor.asked == ["captions", "transcribe"]  # without it the action is not repeated
    card, = world.memory.cards()
    assert (card.state, card.solution, card.failed) == ("unresolved", "", 1) and [event.what for event in card.events] == ["made", "attempt"]
    assert "What I tried: transcribe the clip first" in result.message and "The cause is not known" in result.message and world.learner.take_unsolved() == card.number
    assert "no solution yet" in world.do().message and len(world.memory.cards()) == 1 and world.learner.take_unsolved() == card.number and world.learner.take_unsolved() == 0
    world.editor.can_transcribe = True
    world.do()  # it had failed twice, so it is not tried again for this version
    assert world.editor.asked == ["captions"]
    world.editor.version = "1.8.0"
    assert world.do().completed and world.memory.cards()[0].state == "verified"


def slow(world: World, *steps: Step) -> None:
    world.editor.needs_transcript, world.editor.steps = False, steps
    world.editor.results = [failed("slow")] * 50


def test_at_most_two_steps_and_the_proven_one_comes_first(world):
    no, yes = failed("slow"), completed("Done.")
    slow(world, world.step("a", no), world.step("b", no), world.step("c", yes))
    assert not world.do().completed and world.editor.asked == ["captions", "a", "b"]
    slow(world, world.step("a", no), world.step("c", yes, seconds=70, cause="It came after {seconds} seconds"))
    result = world.do()
    assert result.completed and world.editor.asked == ["captions", "a", "c"] and "It took 70 seconds" in result.message
    card, = world.memory.cards()
    assert (card.state, card.cause, card.seconds, card.remedy) == ("verified", "It came after 70 seconds", 70, "c") and world.memory.attempts(card) == ("a it", "b it")
    slow(world, world.step("a", no), world.step("c", yes))
    assert "I used my experience: c it" in world.do().message and world.editor.asked == ["captions", "c 70"]


def test_a_repetition_that_helps_needs_three_times_in_thirty_days(world):
    again = world.step("once more", completed("Done."), lasting=False)
    slow(world, again)
    for days, cards in ((0, 0), (1, 0), (40, 0), (41, 0), (42, 1)):  # the first two are too old by then
        world.days = days
        result = world.do()
        assert result.completed and len(world.memory.cards()) == cards, days
        assert ("second try" in result.message) is (cards == 0)
    assert world.memory.cards()[0].state == "verified"


def test_a_proven_step_that_fails_is_proven_no_more_and_twice_in_a_row_it_is_left_out(world):
    slow(world, world.step("a", completed("Done.")))
    world.do()
    slow(world, world.step("a", failed("slow")))
    for asked in (["captions", "a"], ["captions", "a"], ["captions"], ["captions"]):
        world.do()
        assert [one.split()[0] for one in world.editor.asked] == asked
        assert world.memory.cards()[0].state == "unverified"
    world.editor.version = "2.0"
    world.do()
    assert [one.split()[0] for one in world.editor.asked] == ["captions", "a"]


def test_another_version_makes_a_card_outdated_until_it_works_again(world):
    slow(world, world.step("a", completed("Done.")))
    world.do()
    world.editor.version = "2.0"
    slow(world, world.step("a", failed("slow"), completed("Done.")))
    world.do()
    assert world.memory.cards()[0].state == "outdated"
    world.do()
    card, = world.memory.cards()
    assert (card.state, card.version) == ("verified", "2.0")


def test_a_stop_ends_it_at_once_and_teaches_nothing(world):
    slow(world, world.step("a", refused("You stopped me.")), world.step("b", completed("Done.")))
    assert world.do().message == "You stopped me." and world.editor.asked == ["captions", "a"] and world.memory.cards() == ()
    world.editor.results = [refused("It is OFF for EREN.")]
    assert world.do().message == "It is OFF for EREN." and world.memory.cards() == ()


def test_a_rejected_card_is_left_alone(world):
    slow(world, world.step("a", completed("Done.")))
    world.do()
    from dataclasses import replace
    world.memory.put(replace(world.memory.cards()[0], state="rejected"))
    before = world.memory.cards()
    assert world.do().message == "Done." and world.memory.cards() == before


def test_an_error_in_here_changes_no_result(world, monkeypatch):
    monkeypatch.setattr(Memory, "put", lambda *_, **__: 1 / 0)
    assert world.do().completed and world.editor.asked == ["captions", "transcribe", "captions"]
    monkeypatch.setattr(Editor, "operation", lambda *_: 1 / 0)
    assert world.do().completed


def test_without_a_memory_or_a_description_everything_goes_as_before(tmp_path):
    world = World(tmp_path)
    world.memory._usable = False
    assert not world.do().completed and world.editor.asked == ["captions"]


def test_measurements_are_kept_ninety_days(world):
    world.editor.transcript = True
    world.do()
    world.days = 91
    world.do()
    found = world.memory.measured("EDITOR|ADD_CAPTIONS|editor", 1e9)
    assert [(one.outcome, one.version) for one in found] == [("completed", "1.7.0")]
