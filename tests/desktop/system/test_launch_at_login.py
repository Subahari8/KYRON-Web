"""SY-003 (M14): launch at login against a fake registry (FR-ST-07, -08, -12, -13; T-05, T-06, T-09, T-10)."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from desktop.system import launch_at_login as module
from desktop.system.launch_at_login import AT_LOGIN_ARGUMENT, LaunchAtLogin, LoginState, start_command

COMMAND = '"C:\\My Apps\\KYRON\\.venv\\Scripts\\pythonw.exe" "C:\\My Apps\\KYRON\\main.py" --at-login'


class FakeRegistry:
    """HKCU as ``{key: {name: value}}`` behind the few winreg calls the module uses."""

    def __init__(self) -> None:
        self.keys = {module.RUN_KEY: {"Steam": "steam.exe", "Other": "x"}, module.APPROVED_KEY: {"Steam": b"\x03" + b"\0" * 11}}
        self.error: OSError | None = None

    class _Handle:
        def __init__(self, values: dict) -> None:
            self.values = values

        def __enter__(self):
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def open(self, root: object, key: str, *args: object):
        if self.error is not None:
            raise self.error
        assert root == module.winreg.HKEY_CURRENT_USER
        if key not in self.keys:
            raise FileNotFoundError(key)
        return self._Handle(self.keys[key])

    def create(self, root: object, key: str, *args: object):
        if self.error is None:
            self.keys.setdefault(key, {})
        return self.open(root, key)

    def query(self, handle, name: str):
        if name not in handle.values:
            raise FileNotFoundError(name)
        return handle.values[name], 1

    def set(self, handle, name: str, reserved: int, kind: int, value: object) -> None:
        assert kind == module.winreg.REG_SZ
        handle.values[name] = value

    def delete(self, handle, name: str) -> None:
        if name not in handle.values:
            raise FileNotFoundError(name)
        del handle.values[name]


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> FakeRegistry:
    fake = FakeRegistry()
    for name, call in (("OpenKey", fake.open), ("CreateKeyEx", fake.create), ("QueryValueEx", fake.query),
                       ("SetValueEx", fake.set), ("DeleteValue", fake.delete)):
        monkeypatch.setattr(module.winreg, name, call)
    return fake


def run_values(registry: FakeRegistry) -> dict:
    return registry.keys[module.RUN_KEY]


def test_t05_off_by_default_and_reading_creates_nothing(registry: FakeRegistry) -> None:
    before = {key: dict(values) for key, values in registry.keys.items()}
    assert LaunchAtLogin(COMMAND).state() is LoginState.OFF
    assert registry.keys == before


def test_t05_on_writes_one_entry_and_off_removes_only_it(registry: FakeRegistry) -> None:
    login, before = LaunchAtLogin(COMMAND), dict(run_values(registry))
    assert login.switch_on() is LoginState.ON
    assert run_values(registry) == {**before, "KYRON": COMMAND}
    assert login.switch_on() is LoginState.ON and len(run_values(registry)) == len(before) + 1
    assert login.switch_off() is LoginState.OFF
    assert run_values(registry) == before
    assert login.switch_off() is LoginState.OFF  # already off


def test_t05_command_names_this_installation_with_quotes(tmp_path: Path) -> None:
    python, main = tmp_path / "with space" / "python.exe", tmp_path / "with space" / "main.py"
    python.parent.mkdir()
    python.with_name("pythonw.exe").write_bytes(b"")
    assert start_command(python, main) == f'"{python.with_name("pythonw.exe")}" "{main}" {AT_LOGIN_ARGUMENT}'
    real = start_command()
    assert real.endswith('main.py" --at-login') and "pythonw.exe" in real and Path(real.split('"')[3]).is_file()


def test_t05_a_missing_pythonw_is_refused(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        start_command(tmp_path / "python.exe", tmp_path / "main.py")


def test_t06_true_states(registry: FakeRegistry) -> None:
    login = LaunchAtLogin(COMMAND)
    run_values(registry)["KYRON"] = '"C:\\Old\\pythonw.exe" "C:\\Old\\main.py" --at-login'
    assert login.state() is LoginState.OTHER
    assert run_values(registry)["KYRON"].startswith('"C:\\Old')  # never silently changed
    assert login.switch_on() is LoginState.ON and run_values(registry)["KYRON"] == COMMAND
    approved = registry.keys[module.APPROVED_KEY]
    for value, state in ((b"\x02" + b"\0" * 11, LoginState.ON), (b"\x03" + b"\1" * 11, LoginState.SWITCHED_OFF_IN_WINDOWS),
                         (b"\x06", LoginState.ON), (b"\x07", LoginState.SWITCHED_OFF_IN_WINDOWS), (b"", LoginState.ON)):
        approved["KYRON"] = value
        assert login.state() is state
    approved["KYRON"] = b"\x03"
    assert login.switch_on() is LoginState.SWITCHED_OFF_IN_WINDOWS
    assert approved["KYRON"] == b"\x03"  # Task Manager's choice is never overridden


def test_t06_t10_errors_are_unknown_and_logged_by_type(registry: FakeRegistry, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    login = LaunchAtLogin(COMMAND)
    login.switch_on()
    login.switch_off()
    registry.error = PermissionError("C:\\My Apps secret")
    assert [login.state(), login.switch_on(), login.switch_off()] == [LoginState.UNKNOWN] * 3
    assert "PermissionError" in caplog.text and "Start with Windows switched on" in caplog.text
    assert "My Apps" not in caplog.text and "main.py" not in caplog.text
