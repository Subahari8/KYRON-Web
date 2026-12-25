"""The volume and the mute state of Windows' default playback device (Web M5-B4).

* **Which device.** The default one for multimedia, looked up again for every request. Never the one for calls, never a
  microphone, never a single program, and no device is ever chosen or changed here.
* **What can be done.** Set the volume to a whole percent, or mute and unmute. Volume and mute are two different states;
  neither is changed because of the other.
* **What counts as done.** Only what is read back afterwards: the volume within one percent, really moved, and the mute
  state exactly. If something else is read, that is what is told.

A percent is the position of Windows' own volume control (0.0 to 1.0). Names and numbers of devices are private: they are
handed to the engine only and never logged. Setting anything is locked in automated tests.
"""

from __future__ import annotations

import ctypes
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from integrations.windows import programs as base

TOLERANCE = 1.0  # percentage points
MOVED = 0.01  # percentage points; less is no change
SEEN_SECONDS = 0.5  # until a change must be read back
POLL_SECONDS = 0.02

_NO_DEVICE = 0x80070490  # nothing found
_LOST = frozenset({0x88890004, 0x80070490, 0x8007001F, 0x800704DF})  # the device was unplugged, disabled or changed


class NoDevice(Exception):
    """Windows has no default playback device now."""


@dataclass(frozen=True)
class State:
    """What a device really says."""

    percent: float
    muted: bool
    device: str  # its name for the user; private

    @property
    def volume(self) -> int:
        """The volume as Windows shows it."""
        return round(self.percent)


class Did(Enum):
    """What was seen after a request; nothing more is claimed."""

    DONE = "done"
    ALREADY = "already"
    NO_DEVICE = "no device"
    LOST = "lost"  # the device disappeared, or Windows chose another one, in the middle
    REFUSED = "refused"  # Windows reported an error
    UNCONFIRMED = "unconfirmed"  # something else was read back
    STOPPED = "stopped"


@dataclass(frozen=True)
class Heard:
    """The outcome, and the state that was read last, if any."""

    did: Did
    state: State | None = None


class Endpoint(Protocol):
    """One playback device, while it is used."""

    number: str
    name: str

    def percent(self) -> float: ...
    def muted(self) -> bool: ...
    def set_percent(self, percent: int) -> None: ...
    def set_muted(self, muted: bool) -> None: ...


class Sound:
    """Read and change the default playback device. May be used from any thread."""

    def __init__(self, windows: WindowsSound | None = None, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read yet. A test hands over a stand-in for ``windows``."""
        self._windows = windows if windows is not None else WindowsSound()
        self._clock, self._sleep = clock, sleep

    def read(self) -> Heard:
        """Return the present state."""
        return self._with_device(lambda device: Heard(Did.DONE, _state(device)))

    def set_volume(self, percent: int, stopped: Callable[[], bool]) -> Heard:
        """Set the volume to ``percent``; the mute state stays as it is.

        Raises:
            ValueError: If ``percent`` is not a whole number from 0 to 100.
        """
        _check(percent, 0, 100)
        return self._with_device(lambda device: self._volume(device, percent, stopped))

    def change_volume(self, by: int, stopped: Callable[[], bool]) -> Heard:
        """Make the volume ``by`` percentage points higher or lower, at most to 0 or 100.

        Raises:
            ValueError: If ``by`` is not a whole number from -100 to 100, or is 0.
        """
        _check(by, -100, 100)
        if by == 0:
            raise ValueError("no change")
        return self._with_device(lambda device: self._volume(
            device, max(0, min(100, round(device.percent()) + by)), stopped))

    def set_muted(self, muted: bool, stopped: Callable[[], bool]) -> Heard:
        """Mute or unmute; the volume stays as it is."""
        def change(device: Endpoint) -> Heard:
            before = _state(device)
            if before.muted is muted:
                return Heard(Did.ALREADY, before)
            if stopped():
                return Heard(Did.STOPPED, before)
            device.set_muted(muted)
            return self._read_back(device, lambda now: now.muted is muted)  # the volume is told as it is read
        return self._with_device(change)

    # -- the parts -----------------------------------------------------------------------------------------------

    def _volume(self, device: Endpoint, percent: int, stopped: Callable[[], bool]) -> Heard:
        before = _state(device)
        if before.volume == percent:
            return Heard(Did.ALREADY, before)
        if stopped():
            return Heard(Did.STOPPED, before)
        device.set_percent(percent)
        # with one percent of tolerance alone, a change by one percent would look right although nothing happened
        return self._read_back(device, lambda now: abs(now.percent - percent) <= TOLERANCE and (
            abs(now.percent - before.percent) > MOVED) and now.muted is before.muted)

    def _read_back(self, device: Endpoint, is_so: Callable[[State], bool]) -> Heard:
        end = self._clock() + SEEN_SECONDS
        while not is_so(now := _state(device)):
            if self._clock() >= end:
                return Heard(Did.UNCONFIRMED, now)
            self._sleep(POLL_SECONDS)
        if self._windows.default_number() != device.number:
            return Heard(Did.LOST)  # what was changed is not what the user hears now
        return Heard(Did.DONE, now)

    def _with_device(self, use: Callable[[Endpoint], Heard]) -> Heard:
        """Look the default device up and use it. If it disappears, no other one is taken in its place."""
        try:
            with self._windows.default() as device:
                return use(device)
        except NoDevice:
            return Heard(Did.NO_DEVICE)
        except OSError as error:
            return Heard(Did.LOST if (error.winerror or 0) & 0xFFFFFFFF in _LOST else Did.REFUSED)


def _state(device: Endpoint) -> State:
    return State(device.percent(), device.muted(), device.name)


def _check(number: object, least: int, most: int) -> None:
    if type(number) is not int or not least <= number <= most:
        raise ValueError("not a possible number")


# -- Windows itself ------------------------------------------------------------------------------------


class WindowsSound:
    """Windows Core Audio, only for the default playback device."""

    @contextmanager
    def default(self) -> Iterator[Endpoint]:
        """Hand out the default device for multimedia. Automated tests never see the real one.

        Raises:
            NoDevice: If there is none.
            OSError: If Windows reports another error, also later, while the device is used.
        """
        if os.environ.get(base.TEST_LOCK):
            raise NoDevice
        with base._com(), _default_device() as device, _activated(device) as control:
            yield _WindowsEndpoint(_number_of(device), _name_of(device), control)

    def default_number(self) -> str:
        """Return Windows' number of the default device now, or an empty text."""
        if os.environ.get(base.TEST_LOCK):
            return ""
        try:
            with base._com(), _default_device() as device:
                return _number_of(device)
        except (NoDevice, OSError):
            return ""


class _WindowsEndpoint:
    """The volume control of one device (``IAudioEndpointVolume``)."""

    def __init__(self, number: str, name: str, control: ctypes.c_void_p) -> None:
        self.number, self.name, self._control = number, name, control

    def percent(self) -> float:
        value = ctypes.c_float()
        base._call(self._control, 9, (_POINTER,), ctypes.byref(value))  # GetMasterVolumeLevelScalar
        return value.value * 100

    def muted(self) -> bool:
        value = wintypes.BOOL()
        base._call(self._control, 15, (_POINTER,), ctypes.byref(value))  # GetMute
        return bool(value.value)

    def set_percent(self, percent: int) -> None:
        base._refuse_in_tests()
        _check(percent, 0, 100)
        base._call(self._control, 7, (ctypes.c_float, _POINTER), percent / 100, None)  # SetMasterVolumeLevelScalar

    def set_muted(self, muted: bool) -> None:
        base._refuse_in_tests()
        base._call(self._control, 14, (wintypes.BOOL, _POINTER), muted, None)  # SetMute


_POINTER = ctypes.c_void_p
_PLAYBACK, _MULTIMEDIA = 0, 1  # not 2, the device for calls
_NAME = base._Key(base._guid("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), 14)  # the name that Windows shows


@contextmanager
def _default_device() -> Iterator[ctypes.c_void_p]:
    devices = base._create("{BCDE0395-E52F-467C-8E3D-C4579291692E}", "{A95664D2-9614-4F35-A746-DE8DB63617E6}", 1)
    device = ctypes.c_void_p()
    try:
        try:
            base._call(devices, 4, (ctypes.c_int, ctypes.c_int, _POINTER), _PLAYBACK, _MULTIMEDIA, ctypes.byref(device))
        except OSError as error:
            if (error.winerror or 0) & 0xFFFFFFFF == _NO_DEVICE:
                raise NoDevice from None
            raise
        yield device
    finally:
        if device:
            base._release(device)
        base._release(devices)


@contextmanager
def _activated(device: ctypes.c_void_p) -> Iterator[ctypes.c_void_p]:
    control = ctypes.c_void_p()
    base._call(device, 3, (_POINTER, wintypes.DWORD, _POINTER, _POINTER),
               ctypes.byref(base._guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")), 1, None, ctypes.byref(control))
    try:
        yield control
    finally:
        base._release(control)


def _number_of(device: ctypes.c_void_p) -> str:
    number = ctypes.c_wchar_p()
    base._call(device, 5, (_POINTER,), ctypes.byref(number))
    try:
        return number.value or ""
    finally:
        base._ole32.CoTaskMemFree(ctypes.cast(number, _POINTER))


def _name_of(device: ctypes.c_void_p) -> str:
    """Return the name of the device; it is only for the answer, so an error here stops nothing."""
    store, value = ctypes.c_void_p(), base._Value()
    try:
        base._call(device, 4, (wintypes.DWORD, _POINTER), 0, ctypes.byref(store))
    except OSError:
        return ""
    try:
        base._call(store, 5, (_POINTER, _POINTER), ctypes.byref(_NAME), ctypes.byref(value))
        return ctypes.wstring_at(value.pointer) if value.kind == 31 and value.pointer else ""  # VT_LPWSTR
    except OSError:
        return ""
    finally:
        base._ole32.PropVariantClear(ctypes.byref(value))
        base._release(store)
