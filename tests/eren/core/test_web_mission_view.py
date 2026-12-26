"""Web MC-1: what Mission Center shows. All names are invented and none of them may get through."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from eren.core import web_mission_view as view
from eren.execution.mission_manager import CANCELLED_AT_SHUTDOWN, CANCELLED_BEFORE_START, CANCELLED_BY_USER, NOT_STARTED_AT_SHUTDOWN
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionsView, MissionStatus
from eren.planning.plan import Action
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_steps import made  # noqa: F401 - the fixture

BEGAN = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
HIDDEN = "zebrafinch"


def mission(status=MissionStatus.FAILED, failure=None, *records, title="Open a file", engine="FILES", interrupted=False, took=2.4,
            outcome="failed", partial="no") -> MissionSnapshot:
    done = {MissionStatus.COMPLETED: ActionStatus.COMPLETED, MissionStatus.RUNNING: ActionStatus.RUNNING,
            MissionStatus.QUEUED: ActionStatus.PENDING, MissionStatus.CANCELLED: ActionStatus.PENDING}.get(status, ActionStatus.FAILED)
    records = records or (ActionRecord(Action(engine, "OPEN", (("item", HIDDEN),)), done, failure or f"{HIDDEN}.txt is open", outcome, partial),)
    return MissionSnapshot("1", title, status, BEGAN, records, BEGAN, BEGAN + timedelta(seconds=took) if status.terminal else None,
                           failure, interrupted)


def line(one: MissionSnapshot) -> dict:
    return view.shown(MissionsView(history=(one,)))["ended"][0]


def test_a_finished_mission():
    assert line(mission(MissionStatus.COMPLETED, outcome="completed")) == {
        "what": "Open a file", "result": "done", "began": BEGAN.timestamp(), "took": 2.4, "steps": ["done"], "reason": ""}


@pytest.mark.parametrize("one, result, reason", [
    (mission(failure=f"{HIDDEN} went wrong"), "failed", view.DID_NOT_WORK),
    (mission(failure=f"{HIDDEN} is not there any more, or has changed", outcome="refused"), "failed", "It was not there any more."),
    (mission(failure=f"{HIDDEN}", outcome="refused"), "failed", view.NOT_DONE),
    (mission(failure=f"{HIDDEN}", partial="yes"), "failed", view.PARTLY),
    (mission(failure=f"The window {HIDDEN} belongs to a program with administrator rights"), "failed",
     "That program has administrator rights, so Windows does not let KYRON control it."),
    (mission(failure=f"{HIDDEN} was handed over", outcome="outcome_unknown"), "unknown", view.NOT_KNOWN),
    (mission(failure=f"{HIDDEN}; outcome unknown.", interrupted=True), "unknown", view.INTERRUPTED),
    (mission(failure="You stopped it. The PC stays on.", outcome="refused"), "stopped", view.STOPPED_BY_USER),
    (mission(failure=f"{HIDDEN} was not opened: you stopped me first.", outcome="refused"), "stopped", view.STOPPED_BY_USER),
    (mission(MissionStatus.CANCELLED, CANCELLED_BY_USER), "stopped", view.STOPPED_BY_USER),
    (mission(MissionStatus.CANCELLED, CANCELLED_BEFORE_START), "stopped", view.STOPPED_BY_USER),
    (mission(MissionStatus.CANCELLED, CANCELLED_AT_SHUTDOWN), "stopped", view.STOPPED_AT_END),
    (mission(MissionStatus.CANCELLED, NOT_STARTED_AT_SHUTDOWN), "stopped", view.STOPPED_AT_END)])
def test_results_and_reasons_come_from_the_table(one, result, reason):
    found = line(one)
    assert (found["result"], found["reason"]) == (result, reason) and HIDDEN not in json.dumps(found)


def test_the_title_of_other_work_is_not_shown():
    found = line(mission(MissionStatus.COMPLETED, title=f"Rename {HIDDEN}", engine="BLENDER"))
    assert found["what"] == view.OTHER_WORK and HIDDEN not in json.dumps(found)


def test_now_waiting_and_several_steps():
    records = (ActionRecord(Action("WINDOWS", "OPEN"), ActionStatus.COMPLETED, "", "completed", "no"),
               ActionRecord(Action("DOWNLOADS", "SORT"), ActionStatus.FAILED, "You stopped me first", "refused", "no"), ActionRecord(Action("SOUND", "SET")))
    found = view.shown(MissionsView(mission(MissionStatus.RUNNING), (mission(MissionStatus.QUEUED), mission(MissionStatus.PAUSED)),
                                    (mission(MissionStatus.FAILED, "You stopped me first", *records),)))
    assert (found["now"]["result"], found["now"]["took"], found["now"]["steps"]) == ("running", None, ["running"])
    assert [one["result"] for one in found["waiting"]] == ["waiting", "waiting"]
    assert found["ended"][0]["steps"] == ["done", "stopped", "waiting"]


def test_a_clock_that_was_set_back_gives_no_negative_time():
    assert line(mission(MissionStatus.COMPLETED, took=-3600))["took"] == 0


def test_nothing_at_all():
    assert view.shown(MissionsView()) == {"now": None, "waiting": [], "ended": []}


def test_real_work_shows_no_name_and_no_typed_word(made):  # noqa: F811
    made.space.add(f"c/{HIDDEN}.txt")
    made.notes.window(f"{HIDDEN} diary")
    for text in (f"find {HIDDEN}", "open 1", f"type {HIDDEN} in notepad", "minimise notepad", "close notepad", "yes", "increase volume",
                 "set volume to 40", "scroll down in notepad", "open brave", "shut down my pc", "no"):
        made.say(text)
    found = made.eren.mission_list()
    assert len(found["ended"]) >= 6 and HIDDEN not in json.dumps(found).lower()
    assert {"Type a text into Notepad", "Open a file"} <= {one["what"] for one in found["ended"]}
    assert all(set(one) == {"what", "result", "began", "took", "steps", "reason"} for one in found["ended"])


def test_all_that_is_kept_is_there_the_newest_first(made):  # noqa: F811
    for number in range(53):
        made.say(f"set volume to {number + 10}")
    ended = made.eren.mission_list()["ended"]
    assert len(ended) == 50 and ended[0]["what"] == "Set the volume to 62%" and re.search("13%", ended[-1]["what"])
