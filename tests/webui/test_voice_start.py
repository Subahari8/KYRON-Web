"""Web VO2 and VO3: KYRON's whole command starts and stays, with every voice switch on.

On 2026-12-26 it stopped itself: the short thread that loads the voice was taken for a lost part of EREN, because it began
during the start. The Owner found it; no test had started the whole command with the voice on.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.execution.history import MissionStore
from eren.execution.models import ActionRecord, MissionSnapshot, MissionStatus
from eren.planning.plan import Action
from tests.webui.test_shutdown import in_console, log, runtime  # noqa: F401 - the fixture is used by its name

SCRIPT = r'''
from shared.storage.voice import VoiceSettingStore
from eren.voice.speaking import Speaking
from tests.eren.voice.fake_speech import FakeSpeaker

class Slow(FakeSpeaker):
    def start(self):  # as the real one, it needs a moment
        time.sleep(0.4)
        super().start()

voice = Slow()
web_composition.create_speaking = lambda folder, setting, gaming: Speaking(folder, VoiceSettingStore(setting), gaming=gaming, speaker=voice)

def later(core):
    def end():
        time.sleep(2.0)
        print("RUNNING", voice.running, "STARTS", voice.starts)
        core.request_stop()
    threading.Thread(target=end, daemon=True).start()

when_started(later)
command()
'''


@pytest.mark.parametrize("crashed", [False, True], ids=["normal", "after a crash"])
@pytest.mark.parametrize("answers, alerts", [(True, False), (False, True), (True, True), (False, False)])
def test_kyron_stays_open_with_the_voice_on(runtime: Path, answers, alerts, crashed):  # noqa: F811
    assert in_console("when_started(lambda core: core.request_stop())\ncommand()", runtime).returncode == 0  # makes the folders
    for name, on in (("voice", answers), ("alerts", alerts)):
        (runtime / "config" / f"{name}.json").write_text(f'{{"format": 1, "speaks": {str(on).lower()}}}', encoding="utf-8")
    if crashed:  # then there are alerts already during the start
        MissionStore(runtime / "data" / "missions.json").save([MissionSnapshot("1", "Invented", MissionStatus.RUNNING, datetime.now(timezone.utc), (
            ActionRecord(Action("SOUND", "MUTE")),))], [])
    ended = in_console(SCRIPT, runtime)
    needed = answers or (alerts and crashed)
    assert ended.returncode == 0, ended.stdout + ended.stderr
    assert f"RUNNING {needed} STARTS {int(needed)}" in ended.stdout and "must stop" not in log(runtime)
