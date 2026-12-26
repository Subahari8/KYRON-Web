"""Web HC-1: KYRON looks at itself. Everything is a stand-in; all names are invented."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from eren.ai.web import CHAT_MODEL, CODE_MODEL, AILook, Asked
from eren.conversation.control import HELP, health_wanted
from eren.core import web_composition, web_health
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from eren.core.web_health import GB, OK, PROBLEM, SKIPPED, WARNING, Health, Parts, ai_rows
from eren.engines.apps import AppState, AppsView
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

GOOD = AILook("", True, True, Asked.ANSWERED, 0.84)


class FakeAI:
    def __init__(self) -> None:
        self.found, self.gate, self.asked, self.stopped = GOOD, None, 0, threading.Event()

    def look(self, may_ask, limit) -> AILook:
        self.asked += 1
        self.may, self.limit = may_ask(), limit
        while self.gate is not None and not self.gate.wait(0.01):
            if self.stopped.is_set():
                return AILook(asked=Asked.STOPPED)
        return self.found

    def stop_check(self) -> None:
        self.stopped.set()


class Looked:
    """Health over stand-ins that a test can change."""

    def __init__(self, folder: Path) -> None:
        self.ai, self.gaming, self.voice, self.speaking, self.unsaved, self.free = FakeAI(), False, "", "", "", 100 * GB
        self.view = AppsView((AppState("notepad", "Notepad", True, "installed"), AppState("steam", "Steam", False, "missing")))
        self.memory, self.missions = folder / "memory.json", folder / "missions.json"
        self.told = 0
        self.health = Health(Parts(self.ai, lambda: self.gaming, lambda: self.voice, lambda: self.speaking, lambda: self.view, lambda: self.unsaved,
                                   self.memory, self.missions), free=lambda _: self.free)
        self.health.begin(self.tell)
        self.health.open()

    def tell(self) -> None:
        self.told += 1

    def rows(self) -> dict[str, dict]:
        assert self.health.check() and wait_for(lambda: not self.health.view()["running"])
        return {row["name"]: row for row in self.health.view()["rows"]}


@pytest.fixture
def looked(tmp_path: Path):
    one = Looked(tmp_path)
    yield one
    one.health.close()


def test_everything_is_fine(looked):
    assert looked.health.view() == {"running": False, "at": None, "state": "", "rows": []}
    rows = looked.rows()
    assert {row["state"] for row in rows.values()} == {OK} and len(rows) == 12 and looked.ai.may
    view = looked.health.view()
    assert view["state"] == OK and abs(view["at"] - time.time()) < 5 and looked.told >= 7
    assert "0.8 seconds" in rows["AI answer"]["words"] and rows["Applications"]["words"] == "1 of 2 are ON for EREN."


@pytest.mark.parametrize("change, name, state, part", [
    ({"voice": "The voice files are not there."}, "Voice input", WARNING, "not there"),
    ({"speaking": "The voice files have changed."}, "EREN's voice", WARNING, "have changed"),
    ({"unsaved": "Notifications cannot be saved."}, "Notifications", WARNING, "cannot be saved"),
    ({"free": 3 * GB}, "Disk space", WARNING, "Only 3.0 GB"), ({"free": GB // 2}, "Disk space", PROBLEM, "Only 0.5 GB"),
    ({"free": 5 * GB}, "Disk space", OK, "5 GB"),
    ({"view": AppsView((), "damaged", False, True)}, "Applications", PROBLEM, "every application is OFF"),
    ({"view": AppsView((AppState("blender", "Blender", True, "missing"),))}, "Applications", WARNING, "Not found on this PC: Blender")])
def test_what_is_wrong_is_named(looked, change, name, state, part):
    for what, value in change.items():
        setattr(looked, what, value)
    rows = looked.rows()
    assert rows[name]["state"] == state and part in rows[name]["words"] and bool(rows[name]["help"]) == (state != OK)
    assert looked.health.view()["state"] == state
    assert [row["name"] for row in rows.values() if row["state"] != OK] == ([name] if state != OK else [])


@pytest.mark.parametrize("content, state", [(b"{broken", PROBLEM), (b'{"format_version": 999}', PROBLEM)])
def test_saved_data_is_looked_at_and_never_changed(looked, content, state):
    looked.memory.write_bytes(content)
    looked.missions.write_bytes(content)
    rows = looked.rows()
    assert rows["EREN's memory"]["state"] == rows["The missions"]["state"] == state
    assert looked.memory.read_bytes() == looked.missions.read_bytes() == content
    assert sorted(path.name for path in looked.memory.parent.iterdir() if path.is_file()) == ["memory.json", "missions.json"]


def test_what_the_start_had_to_report(looked):
    looked.health.recovered(("The mission list was damaged. zebrafinch",))
    row = looked.rows()["Last start"]
    assert row["state"] == WARNING and "zebrafinch" not in str(row) and "Notifications" in row["help"]


@pytest.mark.parametrize("look, states", [
    (GOOD, [OK] * 4), (AILook("Ollama is not running."), [PROBLEM]),
    (AILook("", False, True), [OK, PROBLEM, OK]), (AILook("", True, False, Asked.ANSWERED, 1), [OK, OK, WARNING, OK]),
    (AILook("", True, True, Asked.LATE), [OK, OK, OK, PROBLEM]), (AILook("", True, True, Asked.NO_ANSWER), [OK, OK, OK, PROBLEM]),
    (AILook("", True, True, Asked.BUSY), [OK] * 4), (AILook("", True, True), [OK, OK, OK, SKIPPED]), (AILook(asked=Asked.STOPPED), [SKIPPED])])
def test_what_the_look_at_the_ai_means(look, states):
    assert [row.state for row in ai_rows(look, True)] == states
    assert (CHAT_MODEL in str(ai_rows(look, True))) == (look.chat is False and not look.problem and look.asked is not Asked.STOPPED)


def test_the_model_is_not_asked_in_gaming_mode(looked):
    looked.gaming, looked.ai.found = True, AILook("", True, True)
    assert "Gaming Mode" in looked.rows()["AI answer"]["words"] and looked.ai.may is False


def test_a_check_that_fails_does_not_hide_the_others(looked, caplog):
    caplog.set_level("INFO")
    looked.health._free = lambda _: 1 / 0
    rows = looked.rows()
    assert rows["Disk"]["words"] == web_health.UNKNOWN and rows["AI answer"]["state"] == OK
    assert "Health check disk failed: ZeroDivisionError." in caplog.text


def test_only_one_check_runs_and_the_lines_come_one_after_the_other(looked):
    looked.ai.gate = threading.Event()
    assert looked.health.check() and wait_for(lambda: len(looked.health.view()["rows"]) == 8)
    view = looked.health.view()
    assert view["running"] and view["state"] == "" and view["at"] is None
    assert looked.health.check() and looked.ai.asked == 1
    looked.ai.gate.set()
    assert wait_for(lambda: not looked.health.view()["running"]) and looked.ai.asked == 1
    assert len(looked.rows()) == 12 and looked.ai.asked == 2


def test_nothing_begins_before_the_start_is_complete_or_after_the_end(tmp_path):
    looked = Looked(tmp_path)
    looked.health._ready = False
    assert not looked.health.check() and looked.health.answer("check your health").message == web_health.NOT_NOW
    looked.health.open()
    looked.ai.gate = threading.Event()
    assert looked.health.check() and wait_for(lambda: looked.ai.asked == 1)
    began = time.monotonic()
    looked.health.close()
    assert time.monotonic() - began < 1 and not any(t.name == web_health.WORKER_NAME for t in threading.enumerate())
    assert not looked.health.check()


def test_the_answer_in_the_conversation(looked, monkeypatch):
    assert looked.health.answer("how are you") is None and looked.ai.asked == 0
    fine = looked.health.answer("check your health")
    assert fine.status is ResultStatus.COMPLETED and fine.message.startswith("I checked myself. All 12 checks are fine.\nAI answer: It answered")
    looked.voice, looked.ai.found = "The voice files are not there.", AILook("", True, True)
    message = looked.health.answer("check yourself").message
    assert message.startswith("I checked myself. 10 of 12 checks are fine.\nVoice input: The voice files are not there.") and "AI answer: Not asked." in message
    monkeypatch.setattr(web_health, "WAIT_SECONDS", 0.05)
    looked.ai.gate = threading.Event()
    assert looked.health.answer("check yourself").message == web_health.STILL and looked.health.view()["running"]


@pytest.mark.parametrize("text", ["check your health", "Check yourself please", "run a health check", "health check", "are you working properly?",
                                  "eren, do a self check", "check kyron"])
def test_what_asks_for_it(text):
    assert health_wanted(text) and "check your health" in HELP


@pytest.mark.parametrize("text", ["check my health", "is running healthy", "are you ok", "how are you", "check my spelling", "what is a health check",
                                  "test my code", "health", "check your answer", "don't check your health"])
def test_what_does_not(text):
    assert not health_wanted(text)


# -- in EREN as it is composed -----------------------------------------------------------------------------------------


@pytest.fixture
def whole(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    from eren.ai import web
    fake = FakeOllama(models=BOTH)
    monkeypatch.setattr(web_composition, "create_ai", lambda: web.create_web_ai(
        web.web_config(fake.base_url), server_factory=FakeServerFactory(fake), **QUICK))
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.fake = fake
    one.eren.start()
    assert wait_for(lambda: one.eren.ai_status().state.value == "available")
    yield one
    stop_all([one.eren])
    fake.stop()


def test_the_whole_eren_checks_itself_and_changes_nothing(whole, paths):  # noqa: F811
    assert not whole.eren.check_health()  # the start is not complete
    whole.eren.start_is_complete()
    whole.say("remember my pet is a zebrafinch")
    before = {path: path.read_bytes() for path in paths.runtime.rglob("*") if path.is_file() and path.suffix == ".json"}
    news = whole.eren.health_news()
    answer = whole.say("check your health")
    assert answer.kind == "control" and answer.message.startswith("I checked myself.") and "zebrafinch" not in answer.message
    rows = {row["name"]: row["state"] for row in whole.eren.health()["rows"]}
    assert len(rows) == 12 and rows["AI answer"] == rows["EREN's memory"] == rows["The missions"] == OK
    assert whole.eren.health_news() > news and not any(whole.done().values())
    assert {path: path.read_bytes() for path in before} == before
    assert len(whole.eren._session.messages()) == 0  # it is no part of the conversation with the model


def test_stop_ends_the_check_and_gaming_mode_ends_the_question(whole):
    whole.eren.start_is_complete()
    whole.fake.chat_gate = threading.Event()
    results = Results()
    whole.eren.add_observer(results)
    whole.eren.submit(ErenRequest("check your health"))
    asked = lambda: any(path == "/api/chat" for _, path, _, _ in whole.fake.requests)  # noqa: E731
    assert wait_for(asked)
    whole.eren.submit(ErenRequest("stop"))
    assert wait_for(lambda: len(results.results) == 2, 5)
    assert results.results[0].message == "I stopped the check." and results.results[1].message.startswith("I stopped what")
    whole.fake.requests.clear()
    assert whole.eren.check_health() and wait_for(asked)
    whole.say("gaming mode")
    assert wait_for(lambda: not whole.eren.health()["running"], 5) and whole.eren.health()["rows"][-1]["state"] == SKIPPED
    whole.fake.chat_gate.set()


def test_the_end_of_kyron_during_a_check(whole):
    whole.eren.start_is_complete()
    whole.fake.chat_gate = threading.Event()
    assert whole.eren.check_health() and wait_for(lambda: any(path == "/api/chat" for _, path, _, _ in whole.fake.requests))
    began = time.monotonic()
    whole.eren.stop()
    assert time.monotonic() - began < 3 and whole.eren.status().state is FacadeState.STOPPED
    assert not any(thread.name == web_health.WORKER_NAME for thread in threading.enumerate())


def test_a_check_in_several_steps_and_with_a_mistake(whole):
    whole.eren.start_is_complete()
    assert whole.say("chek your health").message.startswith("Did you mean: check your health?")
    assert whole.say("yes").message.startswith("I checked myself.")
    answer = whole.say("check your health and increase volume")
    assert "Step 1: I checked myself." in answer.message and whole.done()["sound"] == 1
    assert CODE_MODEL not in answer.message
