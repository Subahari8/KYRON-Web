"""Web M5-B4: the volume and mute state of the default playback device, on a stand-in. No real sound is changed."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from integrations.windows.sound import Did, NoDevice, Sound, WindowsSound
from tests.eren.fake_sound import FakeDevice, sound

REPO_ROOT = Path(__file__).resolve().parents[2]


def never() -> bool:
    return False


def test_volume_and_mute_are_read_and_nothing_is_changed():
    made, windows = sound()
    windows.device.level, windows.device.silent = 42.4, True
    heard = made.read()
    assert (heard.did, heard.state.volume, heard.state.muted) == (Did.DONE, 42, True) and windows.device.asked == []


@pytest.mark.parametrize("percent", range(101))
def test_every_whole_percent_can_be_set(percent):
    made, windows = sound()
    windows.device.level = 100.0 if percent < 50 else 0.0
    heard = made.set_volume(percent, never)
    assert heard.did is Did.DONE and heard.state.volume == percent and windows.device.asked == [("volume", percent)]


@pytest.mark.parametrize("percent", [-1, 101, 150, 40.5, "40", None, True, 10**9, float("nan")])
def test_an_impossible_volume_never_reaches_windows(percent):
    made, windows = sound()
    with pytest.raises(ValueError):
        made.set_volume(percent, never)
    assert windows.looks == 0 and windows.device.asked == []


@pytest.mark.parametrize("by", [0, 101, -101, 2.5, "5", None, False])
def test_an_impossible_step_never_reaches_windows(by):
    made, windows = sound()
    with pytest.raises(ValueError):
        made.change_volume(by, never)
    assert windows.looks == 0


@pytest.mark.parametrize("before, by, after", [(50, 10, 60), (50, -10, 40), (50, 5, 55), (95, 10, 100), (4, -10, 0),
                                               (33.4, 10, 43), (0, 100, 100), (50, -1, 49), (50, 1, 51)])
def test_a_step_is_exactly_the_step_and_ends_at_the_limits(before, by, after):
    made, windows = sound()
    windows.device.level = before
    heard = made.change_volume(by, never)
    assert heard.did is Did.DONE and heard.state.volume == after and windows.device.asked == [("volume", after)]


@pytest.mark.parametrize("level, by", [(100, 10), (0, -10)])
def test_at_the_limit_nothing_is_asked(level, by):
    made, windows = sound()
    windows.device.level = level
    assert made.change_volume(by, never).did is Did.ALREADY and windows.device.asked == []


def test_repeated_requests_change_nothing_more():
    made, windows = sound()
    assert [made.set_volume(40, never).did for _ in range(3)] == [Did.DONE, Did.ALREADY, Did.ALREADY]
    assert [made.set_muted(True, never).did for _ in range(2)] == [Did.DONE, Did.ALREADY]
    assert [made.set_muted(False, never).did for _ in range(2)] == [Did.DONE, Did.ALREADY]
    assert windows.device.asked == [("volume", 40), ("muted", True), ("muted", False)]


@pytest.mark.parametrize("muted", [True, False])
def test_the_volume_leaves_the_mute_state_and_mute_leaves_the_volume(muted):
    made, windows = sound()
    windows.device.silent = muted
    assert made.set_volume(20, never).state.muted is muted and made.change_volume(10, never).state.muted is muted
    made.set_muted(not muted, never)
    assert windows.device.level == 30 and ("muted", muted) not in windows.device.asked


def test_zero_is_not_mute():
    made, windows = sound()
    heard = made.set_volume(0, never)
    assert (heard.state.volume, heard.state.muted) == (0, False)


# -- only what is read back counts ---------------------------------------------------------------------------------


@pytest.mark.parametrize("off_by, did", [(0.0, Did.DONE), (0.9, Did.DONE), (-0.9, Did.DONE), (1.5, Did.UNCONFIRMED),
                                         (-20.0, Did.UNCONFIRMED)])
def test_one_percent_of_tolerance(off_by, did):
    made, windows = sound()
    windows.device.off_by = off_by
    heard = made.set_volume(30, never)
    assert heard.did is did and heard.state.percent == 30 + off_by  # what was really read


@pytest.mark.parametrize("by", [1, -1, 10])
def test_a_request_that_changes_nothing_is_not_confirmed_even_within_the_tolerance(by):
    made, windows = sound()
    windows.device.obeys = False
    heard = made.change_volume(by, never)
    assert heard.did is Did.UNCONFIRMED and heard.state.volume == 50


def test_mute_that_does_not_happen_and_a_driver_that_unmutes():
    made, windows = sound()
    windows.device.obeys = False
    assert made.set_muted(True, never).did is Did.UNCONFIRMED
    windows.device.obeys, windows.device.silent, windows.device.unmutes = True, True, True
    heard = made.set_volume(20, never)
    assert heard.did is Did.UNCONFIRMED and heard.state.muted is False


# -- devices ---------------------------------------------------------------------------------------------------------


def actions(made: Sound):
    return (made.read, lambda: made.set_volume(20, never), lambda: made.change_volume(10, never),
            lambda: made.set_muted(True, never))


def test_without_a_playback_device():
    made, windows = sound()
    windows.device = None
    assert [action().did for action in actions(made)] == [Did.NO_DEVICE] * 4


def test_a_device_that_disappears_is_not_replaced_by_another():
    made, windows = sound()
    windows.device.lost_after_change = True
    assert made.set_volume(20, never).did is Did.LOST
    other = FakeDevice("other-3", "Other")
    made, windows = sound()
    first, windows.switches_to = windows.device, other
    assert made.set_volume(20, never).did is Did.LOST  # Windows chose another one in the middle
    assert first.asked == [("volume", 20)] and other.asked == []
    assert made.set_volume(20, never).did is Did.DONE and other.asked == [("volume", 20)]  # looked up again


@pytest.mark.parametrize("code, did", [(5, Did.REFUSED), (-2147024891, Did.REFUSED), (-2004287484, Did.LOST),
                                       (-2147023728, Did.LOST)])
def test_an_error_of_windows(code, did):
    made, windows = sound()
    windows.device.error = code
    assert made.set_volume(20, never).did is did and made.set_muted(True, never).did is did
    assert (windows.device.level, windows.device.silent) == (50.0, False)


def test_the_device_for_calls_is_never_used():
    made, windows = sound()
    for action in actions(made):
        action()
    assert (windows.calls.asked, windows.calls.level, windows.calls.silent) == ([], 80.0, False)
    source = (REPO_ROOT / "integrations" / "windows" / "sound.py").read_text(encoding="utf-8")
    assert "_PLAYBACK, _MULTIMEDIA = 0, 1" in source and source.count("_PLAYBACK, _MULTIMEDIA, ctypes") == 1


def test_stopped_first():
    made, windows = sound()
    assert made.set_volume(20, lambda: True).did is Did.STOPPED is made.set_muted(True, lambda: True).did
    assert windows.device.asked == []


# -- the real functions -----------------------------------------------------------------------------------------------


def test_the_source_sets_only_volume_and_mute_and_both_are_locked():
    source = (REPO_ROOT / "integrations" / "windows" / "sound.py").read_text(encoding="utf-8")
    changing = [line.strip() for line in source.splitlines() if "self._control, " in line]
    assert [line.split("self._control, ")[1].split(",")[0] for line in changing] == ["9", "15", "7", "14"]
    for name in ("set_percent", "set_muted"):
        body = source.split("class _WindowsEndpoint")[1].split(f"def {name}(")[1].split("def ")[0]
        assert body.index("base._refuse_in_tests()") < body.index("base._call(")
    for word in ("subprocess", "SetDefaultEndpoint", "IPolicyConfig", "ISimpleAudioVolume", "SendInput", "keybd_event"):
        assert word not in source


def test_a_test_and_its_child_processes_see_no_real_device():
    with pytest.raises(NoDevice):
        with WindowsSound().default():
            pass
    assert Sound().read().did is Did.NO_DEVICE and WindowsSound().default_number() == ""
    script = ("from integrations.windows.sound import Sound, _WindowsEndpoint\n"
              "assert Sound().set_volume(1, lambda: False).did.value == 'no device'\n"
              "for change in (lambda e: e.set_percent(1), lambda e: e.set_muted(True)):\n"
              "    try:\n        change(_WindowsEndpoint('', '', None))\n    except RuntimeError:\n        continue\n"
              "    raise SystemExit('open')\nprint('LOCKED')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.strip() == "LOCKED", result.stderr


@pytest.mark.skipif(not os.environ.get("KYRON_REAL_WINDOWS"), reason="reads from the real Windows, only on request")
def test_the_real_volume_can_be_read(monkeypatch):
    """Reads only: twice the same, and nothing is set."""
    monkeypatch.delenv("KYRON_TEST_NO_PROGRAMS")
    first, second = Sound().read(), Sound().read()
    assert first.did in (Did.DONE, Did.NO_DEVICE) and first == second
    assert first.state is None or 0 <= first.state.volume <= 100
