"""KYRON Web V1, M2 step 2: handing messages to EREN and its answers to the pages. All text is invented."""

from __future__ import annotations

import logging
import threading
import time
from types import SimpleNamespace

import pytest

from eren.ai.config import AIConfig
from eren.ai.ollama_provider import IDENT_ABSENT, IDENT_OLLAMA
from eren.ai.runtime import FAILURES, PREPARING, AIRuntime, RuntimeState, RuntimeStatus
from eren.conversation.handler import RequestHandler
from eren.core.contracts import (ErenRequest, ErenResult, ErenUnavailableError, FacadeState, FacadeStatus,
                                 InvalidRequestError, ResultStatus)
from eren.core.facade import ErenFacade, _LazyBrain
from eren.core.web_notifications import News, Notifications
from eren.engines.apps import APPS, AppState, AppsView, SettingsProblem
from eren.engines.system import SystemValues
from shared.storage.notifications import History
from tests.webui.test_startup import passes, runtime  # noqa: F401 - the fixture is used by its name
from webui.messages import Messages, ModelState


class FakeEren:
    """Accepts requests; the test decides when it answers."""

    def __init__(self) -> None:
        self.state, self.requests, self.observers = FacadeState.IDLE, [], []
        self.clicks: list[tuple[int, int]] = []
        self.model: RuntimeStatus | None = None  # as in M2: no model service
        self.model_observers: list = []

    def add_observer(self, observer) -> None:
        self.observers.append(observer)

    def remove_observer(self, observer) -> None:
        if observer in self.observers:  # as the real one: unknown observers are ignored
            self.observers.remove(observer)

    def status(self) -> FacadeStatus:
        return FacadeStatus(self.state)

    def ai_status(self) -> RuntimeStatus | None:
        return self.model

    def notifications(self) -> Notifications:
        if "centre" not in self.__dict__:
            self.centre = Notifications(SimpleNamespace(load=lambda: (History(), False), save=lambda _: None))
        return self.centre

    def news(self) -> News:
        return self.notifications().news()

    def progress(self) -> str:
        return getattr(self, "step", "")

    def mode(self) -> str:
        return getattr(self, "now", "normal")

    def system_values(self) -> SystemValues:
        self.looks = getattr(self, "looks", 0) + 1
        return getattr(self, "values", SystemValues())

    def code(self, what: str) -> dict:
        self.asked_code = [*getattr(self, "asked_code", []), what]
        return self.projects.do(what) if hasattr(self, "projects") else {"projects": [], "recent": []}

    def home(self, what: str) -> dict:
        self.asked_home = [*getattr(self, "asked_home", []), what]
        if what.startswith("projects "):
            return self.own_projects(what[9:]) if hasattr(self, "own_projects") else {"projects": [], "present": 0, "chosen": None, "events": [], "month": 0, "told": ""}
        if what.startswith("details "):
            return self.own_details(what[8:]) if hasattr(self, "own_details") else {"told": ""}
        if what.startswith("record "):
            return self.own_recording(what[7:]) if hasattr(self, "own_recording") else {"told": ""}
        if what.startswith("cards "):
            return self.own_cards(what[6:]) if hasattr(self, "own_cards") else {"cards": [], "queue": [], "removed": [], "told": ""}
        if what.startswith("computer "):
            return self.computer(what[9:]) if hasattr(self, "computer") else {"network": None} if what == "computer network" else {"drives": [], "places": [], "apps": [], "network": None, "measuring": False, "told": ""}
        if what.startswith("notes "):
            return self.own_notes(what[6:]) if hasattr(self, "own_notes") else {"notes": [], "collections": [], "removed": [], "told": ""}
        return {"request": getattr(self, "greets", int)() if what == "hello" else 0}

    def card_news(self) -> int:
        return getattr(self, "flash_number", 0)

    def recording_news(self) -> int:
        return getattr(self, "recording_number", 0)

    def computer_news(self) -> int:
        return getattr(self, "computer_number", 0)

    def note_news(self) -> int:
        return getattr(self, "notes_number", 0)

    def project_news(self) -> int:
        return getattr(self, "projects_number", 0)

    def place_to_go(self) -> tuple[int, str]:
        return getattr(self, "goes", (0, ""))

    def go_to(self, place: str) -> None:
        self.goes = (self.place_to_go()[0] + 1, place)
        for observer in list(self.observers):
            observer.on_status(FacadeStatus(self.state))

    def quick(self, what: str) -> dict:
        import json

        from shared.storage.quick import FIRST, filled
        self.buttons = getattr(self, "buttons", {place: filled(first) for place, first in FIRST.items()})
        if what != "show":
            wish = json.loads(what)
            self.buttons[wish["place"]] = wish["messages"] or filled(FIRST[wish["place"]])
        return {"places": self.buttons, "told": getattr(self, "quick_told", "")}

    def options(self) -> dict:
        return getattr(self, "can_choose", {"number": 1, "asks": False, "field": "", "options": [], "back": False, "cancel": False})

    def options_news(self) -> int:
        return self.options()["number"]

    def click(self, number: int, at: int) -> ErenRequest | None:
        self.clicks.append((number, at))
        now = self.options()
        return ErenRequest({-1: "Back", -2: "Cancel"}.get(at) or now["options"][at]["label"]) if number == now["number"] else None

    def offer(self, *labels: str, **more) -> None:
        """Show these options. ``more``: as in ``Choices.view``."""
        self.can_choose = {"number": self.options()["number"] + 1, "asks": True, "field": "", "back": False, "cancel": False, **more,
                           "options": [{"label": one, "hint": hint} for one, _, hint in (label.partition("|") for label in labels)]}
        for observer in list(self.observers):
            observer.on_status(FacadeStatus(self.state))

    def add_ai_observer(self, observer) -> None:
        self.model_observers.append(observer)

    def add_mission_observer(self, observer) -> None:
        self.__dict__.setdefault("mission_observers", []).append(observer)

    def mission_list(self) -> dict:
        return getattr(self, "missions", {"now": None, "waiting": [], "ended": []})

    def knowledge_counts(self) -> dict:
        self.counted = getattr(self, "counted", 0) + 1
        from eren.files.knowledge import STARS
        return getattr(self, "counts", dict.fromkeys(STARS, 0))

    def knowledge(self, place: str = "", key: int = 0) -> dict:
        from eren.core.web_knowledge import NOTHING
        from eren.files.knowledge import INSIDE
        self.opened = [*getattr(self, "opened", []), place or key]
        if (found := getattr(self, "shelves", {}).get(place or key)) is not None:
            return found
        if place not in INSIDE and place != "Folders":
            return dict(NOTHING)
        lines = [{"key": 0, "name": name, "place": f"{place}/{name}", "folder": True, "kind": "", "ending": "", "size": 0, "changed": 0.0,
                  "files": 0} for name in INSIDE.get(place, ())]
        return {"names": place.split("/"), "key": 0, "lines": lines, "total": len(lines), "unreadable": False,
                "incomplete": getattr(self, "incomplete", True)}

    def picture(self, key: int) -> bytes:
        self.pictured = [*getattr(self, "pictured", []), key]
        return getattr(self, "pictures", {}).get(key, b"")

    def open_item(self, key: int, agreed: bool) -> dict:
        self.items = [*getattr(self, "items", []), (key, agreed)]
        return {"told": "", "ask": self.asks} if getattr(self, "asks", "") and not agreed else {"told": "The file is open in Invented now.", "ask": ""}

    def describe_item(self, key: int, words: str) -> dict:
        self.described = [*getattr(self, "described", []), (key, words)]
        return {"told": getattr(self, "refuses_words", "") or ("Saved." if words else "Your description was removed."), "ask": ""}

    def experience(self) -> dict:
        from shared.storage.experience import CATEGORIES
        cards = getattr(self, "cards", [])
        verified = sum(card["state"] == "verified" for card in cards)
        return {"usable": True, "categories": list(CATEGORIES), "cards": cards, "numbers": {
            "cards": len(cards), "verified": verified, "workflows": sum(card["workflow"] for card in cards), "review": len(cards) - verified}}

    def experience_news(self) -> int:
        return getattr(self, "cards_number", 0)

    def learn(self, *cards: dict) -> None:
        self.cards, self.cards_number = list(cards), self.experience_news() + 1
        for observer in list(self.observers):
            observer.on_status(FacadeStatus(self.state))

    def change_experience(self, what: str) -> str:
        verb, _, rest = what.partition(" ")
        if verb not in ("add", "correct", "delete", "worked", "failed", "outdated", "rejected") or not rest:
            raise ValueError
        self.changes = [*getattr(self, "changes", []), what]
        if verb == "delete":
            self.learn(*(card for card in self.cards if card["number"] != int(rest)))
            return "The card was deleted."
        return getattr(self, "refuses_card", "") or {"add": "I have kept this problem and what helps.", "correct": "Saved."}.get(verb, "Noted.")

    def place_to_show(self) -> tuple[int, str]:
        return getattr(self, "wants", (0, ""))

    def show_place(self, place: str) -> None:
        self.wants = (self.place_to_show()[0] + 1, place)
        for observer in list(self.observers):
            observer.on_status(FacadeStatus(self.state))

    def make_folders(self) -> dict:
        self.made = getattr(self, "made", 0) + 1
        self.incomplete = False
        return {"told": "39 folders were made.", "ask": ""}

    def health(self) -> dict:
        return getattr(self, "found", {"running": False, "at": None, "state": "", "rows": []})

    def check_health(self) -> bool:
        self.checks = getattr(self, "checks", 0) + 1
        return True

    def health_news(self) -> int:
        return getattr(self, "health_number", 0)

    def report_health(self, **found) -> None:
        self.found = {"running": False, "at": None, "state": "", "rows": [], **found}
        self.health_number = self.health_news() + 1
        for observer in list(self.observers):
            observer.on_status(FacadeStatus(self.state))

    def report_missions(self, **missions) -> None:
        self.missions = {"now": None, "waiting": [], "ended": [], **missions}
        for observer in self.mission_observers:
            observer.on_missions(None)

    def report_model(self, state: RuntimeState, *, external: bool = False) -> None:
        self.model = RuntimeStatus(state, "invented:1b", external)
        for observer in self.model_observers:
            observer.on_ai_status(self.model)

    def apps(self) -> AppsView:
        on = self.__dict__.setdefault("on", set())
        note, usable, can_reset = getattr(self, "settings", ("", True, False))
        return AppsView(tuple(AppState(app, name, app in on, "missing" if app == "blender" else "installed")
                              for app, name in APPS.items()), note, usable, can_reset)

    def reset_apps(self) -> None:
        if not self.apps().can_reset:
            raise SettingsProblem("The application settings are fine. Nothing was changed.")
        self.on, self.settings = set(), ("", True, False)

    def set_app(self, app: str, on: bool) -> None:
        if app not in APPS:
            raise KeyError(app)
        if getattr(self, "disk_full", False):
            raise SettingsProblem("The setting could not be saved. Nothing was changed.")
        self.apps()
        (self.on.add if on else self.on.discard)(app)

    def cancel_answer(self, number: int) -> bool:
        self.cancelled = [*getattr(self, "cancelled", []), number]
        return number == 1

    def submit(self, request: ErenRequest) -> int:
        if self.state is FacadeState.STOPPED:
            raise ErenUnavailableError("EREN is stopped.")
        self.requests.append(request.text)
        return len(self.requests)


def result(number: int, text: str = "answer", status: ResultStatus = ResultStatus.COMPLETED) -> ErenResult:
    return ErenResult(number, status, "understood", text, "private reason", error="PrivateError")


@pytest.fixture
def eren() -> FakeEren:
    return FakeEren()


@pytest.fixture
def messages(eren: FakeEren) -> Messages:
    return Messages(eren)


def shown(updates) -> list[tuple]:
    return [(event.kind, event.request, event.text) for event in updates.events]


def in_thread(action) -> tuple[threading.Thread, list]:
    got: list = []
    thread = threading.Thread(target=lambda: got.append(action()), daemon=True)
    thread.start()
    return thread, got


# -- order and content -----------------------------------------------------------------------------


def test_a_new_page_gets_the_state_at_once(messages):
    updates = messages.updates(0, timeout=0)
    assert (updates.events, updates.state, updates.missed, updates.closing) == ((), "idle", False, False)


def test_message_and_answer_in_order(messages, eren):
    assert messages.send("  hello  ") == 1
    messages.on_result(result(1, "hi", ResultStatus.UNSUPPORTED))
    updates = messages.updates(0, timeout=0)
    assert shown(updates) == [("message", 1, "hello"), ("answer", 1, "hi")] and eren.requests == ["hello"]
    assert [event.status for event in updates.events] == [None, "unsupported"]
    assert [event.number for event in updates.events] == sorted({event.number for event in updates.events})


def test_only_what_is_new(messages):
    messages.send("one")
    first = messages.updates(0, timeout=0)
    messages.send("two")
    second = messages.updates(first.latest, timeout=0)
    assert shown(second) == [("message", 2, "two")]
    assert messages.updates(second.latest, timeout=0).events == ()


def test_several_pages_see_the_same(messages):
    messages.send("one")
    assert messages.updates(0, timeout=0) == messages.updates(0, timeout=0)


def test_the_answer_never_comes_before_its_message(eren):
    """EREN may answer while ``submit`` has not returned yet."""
    messages, threads = Messages(eren), []
    accept = eren.submit

    def submit(request: ErenRequest) -> int:
        number = accept(request)
        threads.append(in_thread(lambda: messages.on_result(result(number)))[0])
        time.sleep(0.05)
        return number

    eren.submit = submit
    messages.send("one")
    threads[0].join(5)
    assert [kind for kind, *_ in shown(messages.updates(0, timeout=0))] == ["message", "answer"]


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001])
def test_erens_own_limits_hold_and_leave_no_trace(messages, eren, text):
    with pytest.raises(InvalidRequestError):
        messages.send(text)
    assert eren.requests == [] and messages.updates(0, timeout=0).events == ()


def test_what_eren_does_not_accept_is_not_shown_as_sent(messages, eren):
    eren.state = FacadeState.STOPPED
    with pytest.raises(ErenUnavailableError):
        messages.send("one")
    assert messages.updates(0, timeout=0).events == ()


def test_only_the_answer_itself_reaches_the_page(messages):
    messages.on_result(result(1))
    assert "rivate" not in repr(messages.updates(0, timeout=0))


# -- state -----------------------------------------------------------------------------------------


def test_a_new_state_wakes_a_waiting_page(messages):
    latest = messages.updates(0, timeout=0).latest
    thread, got = in_thread(lambda: messages.updates(latest, timeout=10))
    messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    thread.join(5)
    assert got[0].state == "processing" and got[0].events == () and got[0].latest > latest


def test_the_same_state_again_wakes_nobody(messages):
    latest = messages.updates(0, timeout=0).latest
    messages.on_status(FacadeStatus(FacadeState.IDLE, pending=3))
    assert messages.updates(latest, timeout=0).latest == latest


def test_stopped_is_final(messages):
    """A late report of EREN's worker can arrive after the report of the stop."""
    messages.on_status(FacadeStatus(FacadeState.STOPPED))
    messages.on_status(FacadeStatus(FacadeState.IDLE))
    assert messages.updates(0, timeout=0).state == "stopped"


# -- the AI model, apart from EREN's own state ------------------------------------------------------


def test_without_a_model_service_the_model_is_not_connected(messages):
    messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    messages.on_status(FacadeStatus(FacadeState.IDLE))
    updates = messages.updates(0, timeout=0)
    assert (updates.state, updates.model.state, updates.model.problem) == ("idle", ModelState.NOT_CONNECTED, "")


EXPECTED = {
    ModelState.NOT_CONNECTED: {RuntimeState.NOT_STARTED, RuntimeState.STOPPED},
    ModelState.PREPARING: PREPARING - {RuntimeState.NOT_STARTED},
    ModelState.AVAILABLE: {RuntimeState.AVAILABLE},
    ModelState.READY: {RuntimeState.READY},
    ModelState.UNAVAILABLE: FAILURES,
}


@pytest.mark.parametrize("reported", RuntimeState)
@pytest.mark.parametrize("external", [False, True])
def test_every_state_of_the_model_service_has_one_meaning(messages, eren, reported, external):
    eren.report_model(reported, external=external)
    model = messages.updates(0, timeout=0).model
    assert [state for state, group in EXPECTED.items() if reported in group] == [model.state]
    assert model.problem == (eren.model.text if model.state is ModelState.UNAVAILABLE else "")
    assert (model.problem != "") is (model.state is ModelState.UNAVAILABLE)


def test_a_state_unknown_here_is_never_taken_for_ready(messages, eren):
    class Later:
        state, text = type("New", (), {"value": "ready_soon"})(), ""

    eren.model = Later()
    messages.on_ai_status(eren.model)
    model = messages.updates(0, timeout=0).model
    assert model.state is ModelState.UNAVAILABLE and model.problem


def test_a_missing_model_is_named_with_the_way_to_get_it(messages, eren):
    eren.report_model(RuntimeState.MODEL_MISSING)
    assert "ollama pull invented:1b" in messages.updates(0, timeout=0).model.problem


def test_the_status_before_the_page_layer_began_is_known(eren):
    eren.model = RuntimeStatus(RuntimeState.READY, "invented:1b")
    assert Messages(eren).updates(0, timeout=0).model.state is ModelState.READY


def test_a_new_model_status_wakes_a_waiting_page_and_the_same_one_does_not(messages, eren):
    latest = messages.updates(0, timeout=0).latest
    thread, got = in_thread(lambda: messages.updates(latest, timeout=10))
    eren.report_model(RuntimeState.CHECKING)
    thread.join(5)
    assert got[0].model.state is ModelState.PREPARING and got[0].events == ()
    eren.report_model(RuntimeState.LOADING)  # still preparing
    assert messages.updates(0, timeout=0).latest == got[0].latest


def test_a_late_report_never_hides_the_present_status(messages, eren):
    """The service reports from two threads, so an old "ready" can arrive after a failure."""
    eren.report_model(RuntimeState.READY)
    old = eren.model
    eren.report_model(RuntimeState.STOPPED_RUNNING)
    messages.on_ai_status(old)
    assert messages.updates(0, timeout=0).model.state is ModelState.UNAVAILABLE


def test_model_and_eren_do_not_change_each_other(messages, eren):
    eren.report_model(RuntimeState.NOT_INSTALLED)
    assert messages.updates(0, timeout=0).state == "idle" and messages.send("still works") == 1
    messages.on_status(FacadeStatus(FacadeState.STOPPED))
    assert messages.updates(0, timeout=0).model.state is ModelState.UNAVAILABLE


def test_after_closing_the_model_status_stays_as_it_was(messages, eren):
    messages.close()
    latest = messages.updates(0, timeout=0).latest
    eren.report_model(RuntimeState.READY)
    updates = messages.updates(0, timeout=0)
    assert updates.latest == latest and updates.model.state is ModelState.NOT_CONNECTED


class InventedOllama:
    """Stands in for Ollama and its program; nothing is contacted or started."""

    def __init__(self, identity: str, models: bool) -> None:
        self.identity, self.models = identity, models

    def identify(self, _limit: float) -> str:
        return self.identity

    def has_model(self, _model: str, _limit: float) -> bool:
        return self.models

    def unload(self, _model: str, _limit: float) -> bool:
        return False

    def installed(self) -> bool:
        return False


@pytest.mark.parametrize("identity, models, state, problem", [
    (IDENT_OLLAMA, True, ModelState.AVAILABLE, ""), (IDENT_OLLAMA, False, ModelState.UNAVAILABLE, "is not installed"),
    (IDENT_ABSENT, False, ModelState.UNAVAILABLE, "Ollama was not found")])
def test_erens_existing_ollama_manager_fills_the_status_as_it_is(identity, models, state, problem):
    ollama = InventedOllama(identity, models)
    manager = AIRuntime(config_loader=AIConfig, server_factory=lambda: ollama, api_factory=lambda *_: ollama)
    eren = ErenFacade(RequestHandler(_LazyBrain()), runtime=manager)
    messages = Messages(eren)
    assert messages.updates(0, timeout=0).model.state is ModelState.NOT_CONNECTED
    eren.start()
    try:
        updates, end = messages.updates(0, timeout=0), time.monotonic() + 10
        while updates.model.state is not state and time.monotonic() < end:
            updates = messages.updates(updates.latest, timeout=1)
        assert updates.model.state is state and problem in updates.model.problem
    finally:
        eren.stop()
    assert messages.updates(0, timeout=0).model.state is ModelState.NOT_CONNECTED


def test_the_real_core_of_m2_has_no_model_and_never_says_otherwise(runtime):  # noqa: F811
    passes(r'''
import subprocess, socket
from webui.messages import Messages, ModelState
used = []
sys.addaudithook(lambda event, _: used.append(event) if event.startswith(("socket.", "subprocess.")) else None)
core = startup.start()
messages = Messages(core.eren)
seen = [messages.updates(0, timeout=0)]
assert messages.send("What is an invented question?") == 1
while not any(event.kind == "answer" for event in seen[-1].events):
    seen.append(messages.updates(seen[-1].latest, timeout=10))
messages.close()
assert core.stop().eren_finished
seen.append(messages.updates(0, timeout=0))
assert {update.model.state for update in seen} == {ModelState.NOT_CONNECTED}, seen
assert not any("ready" in repr(update).lower() for update in seen), seen
assert used == [], used
''', runtime)


# -- limits ----------------------------------------------------------------------------------------


def test_old_messages_are_dropped_and_the_page_is_told(eren):
    messages = Messages(eren, limit=3)
    for number in range(5):
        messages.send(str(number))
    updates = messages.updates(0, timeout=0)
    assert [event.text for event in updates.events] == ["2", "3", "4"] and updates.missed
    assert not messages.updates(updates.events[0].number, timeout=0).missed
    assert not messages.updates(updates.events[0].number - 1, timeout=0).missed
    assert messages.updates(updates.events[0].number - 2, timeout=0).missed


def test_a_number_from_the_future_starts_again(messages):
    messages.send("one")
    assert shown(messages.updates(999, timeout=0)) == [("message", 1, "one")]


# -- waiting and closing ---------------------------------------------------------------------------


def test_waiting_ends_after_the_time(messages):
    latest, begin = messages.updates(0, timeout=0).latest, time.monotonic()
    assert messages.updates(latest, timeout=0.2).events == ()
    assert 0.15 <= time.monotonic() - begin < 3


def test_all_waiting_pages_get_the_answer(messages):
    latest = messages.updates(0, timeout=0).latest
    pages = [in_thread(lambda: messages.updates(latest, timeout=10)) for _ in range(5)]
    messages.on_result(result(7))
    for thread, _ in pages:
        thread.join(5)
    assert [shown(got[0]) for _, got in pages] == [[("answer", 7, "answer")]] * 5


def test_closing_frees_waiting_pages_and_ends_the_work(messages, eren):
    latest = messages.updates(0, timeout=0).latest
    thread, got = in_thread(lambda: messages.updates(latest, timeout=30))
    messages.close()
    thread.join(5)
    assert got[0].closing and messages.updates(got[0].latest, timeout=30).closing
    with pytest.raises(ErenUnavailableError):
        messages.send("late")
    messages.on_result(result(1))
    messages.close()
    assert eren.requests == [] and eren.observers == [] and messages.updates(0, timeout=0).events == ()


# -- with the real EREN ----------------------------------------------------------------------------


def test_with_the_real_eren_every_message_gets_its_answer_in_order(caplog):
    caplog.set_level(logging.DEBUG)
    eren = ErenFacade(RequestHandler(_LazyBrain()))
    eren.start()
    messages = Messages(eren)
    try:
        senders = [in_thread(lambda n=n: [messages.send(f"PRIVATE-MARK {n} {i}") for i in range(20)]) for n in range(4)]
        for thread, _ in senders:
            thread.join(20)
        events, latest, end = [], 0, time.monotonic() + 20
        while sum(event.kind == "answer" for event in events) < 80 and time.monotonic() < end:
            updates = messages.updates(latest, timeout=1)
            events, latest = [*events, *updates.events], updates.latest
        places = {(event.kind, event.request): place for place, event in enumerate(events)}
        assert len(events) == 160 == len(places)
        assert all(places["message", number] < places["answer", number] for number in range(1, 81))
    finally:
        eren.stop()
    assert messages.updates(0, timeout=0).state == "stopped"
    assert "PRIVATE-MARK" not in caplog.text


def test_stopping_eren_while_messages_arrive_never_blocks():
    eren = ErenFacade(RequestHandler(_LazyBrain()))
    eren.start()
    messages, refused = Messages(eren), []

    def flood() -> None:
        try:
            while True:
                messages.send("again")
        except ErenUnavailableError:
            refused.append(True)

    threads = [in_thread(flood)[0] for _ in range(3)]
    time.sleep(0.1)
    eren.stop()
    messages.close()
    for thread in threads:
        thread.join(5)
    assert refused == [True] * 3 and not any(thread.is_alive() for thread in threads)


def test_the_step_that_eren_does_is_news_and_ends_with_it():
    eren = FakeEren()
    messages = Messages(eren)
    after = messages.updates(0, 0).latest
    for step, state in (("Step 1 of 2", FacadeState.PROCESSING), ("Step 2 of 2", FacadeState.PROCESSING), ("", FacadeState.IDLE)):
        eren.step = step
        messages.on_status(FacadeStatus(state))
        updates = messages.updates(after, 0)
        assert (updates.step, updates.state) == (step, state.value) and updates.latest > after
        after = updates.latest
    messages.on_status(FacadeStatus(FacadeState.IDLE))
    assert messages.updates(after, 0).latest == after  # nothing new
