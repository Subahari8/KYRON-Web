"""M7: the Godot launcher (launch only; Owner decisions Q-A4-3, M7-D2b, M7-D3, M7-D4).

A fake spawn records the command line and returns a fake process; a fake clock
advances only through ``sleep``. No Godot is started.
"""

from __future__ import annotations

import ast
import json
import logging
from collections.abc import Sequence
from pathlib import Path

import pytest

from integrations.godot import launcher as launcher_module
from integrations.godot.launcher import (
    CHECK_SECONDS,
    GodotLauncher,
    LaunchKind,
    LaunchMode,
    default_config_path,
    load_settings,
)

SOURCE = Path(launcher_module.__file__).read_text(encoding="utf-8")


class FakeProcess:
    """Exits with ``code`` once ``exit_after`` seconds of fake time have passed (``None``: keeps running)."""

    def __init__(self, clock: "Clock", code: int | None = None, exit_after: float = 0.0) -> None:
        self.clock, self.code, self.exit_after, self.start = clock, code, exit_after, clock.t

    def poll(self) -> int | None:
        if self.code is not None and self.clock.t - self.start >= self.exit_after:
            return self.code
        return None


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += max(seconds, 0.001)


def setup(tmp_path: Path, *, executable: bool = True, project: bool = True, extra: dict | None = None) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    exe = tmp_path / "Godot_v4.7-stable_win64.exe"
    game = tmp_path / "My Game"
    if executable:
        exe.write_bytes(b"MZ")
    if project:
        game.mkdir()
        (game / "project.godot").write_text("[application]\n", encoding="utf-8")
    config = tmp_path / "godot.json"
    config.write_text(json.dumps({"executable": str(exe), "project": str(game), **(extra or {})}), encoding="utf-8")
    return config


def make(config: Path, process_factory=None, *, raises: Exception | None = None):
    clock = Clock()
    calls: list[tuple[list[str], Path]] = []

    def spawn(arguments: Sequence[str], folder: Path):
        calls.append((list(arguments), folder))
        if raises is not None:
            raise raises
        return (process_factory or (lambda c: FakeProcess(c)))(clock)

    return GodotLauncher(config, spawn=spawn, clock=clock, sleep=clock.sleep), calls, clock


# -- command lines (finding T-1: the source had open and run swapped) --------------------------


def test_open_starts_the_editor_on_the_configured_project(tmp_path: Path) -> None:
    config = setup(tmp_path)
    launcher, calls, _ = make(config)
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.RUNNING
    [(arguments, folder)] = calls
    assert arguments == [str(tmp_path / "Godot_v4.7-stable_win64.exe"), "--editor", "--path", str(tmp_path / "My Game")]
    assert folder == tmp_path / "My Game"


def test_run_starts_the_game_without_the_editor(tmp_path: Path) -> None:
    config = setup(tmp_path)
    launcher, calls, _ = make(config)
    assert launcher.launch(LaunchMode.RUN).kind is LaunchKind.RUNNING
    [(arguments, _)] = calls
    assert arguments == [str(tmp_path / "Godot_v4.7-stable_win64.exe"), "--path", str(tmp_path / "My Game")]
    assert "--editor" not in arguments


def test_paths_with_spaces_stay_single_arguments(tmp_path: Path) -> None:
    config = setup(tmp_path)
    launcher, calls, _ = make(config)
    launcher.launch(LaunchMode.RUN)
    assert calls[0][0][-1].endswith("My Game")  # one argument, no shell splitting


# -- the short check after starting (M7-D4) ----------------------------------------------------


def test_still_running_after_the_check_is_running(tmp_path: Path) -> None:
    launcher, _, clock = make(setup(tmp_path))
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.RUNNING
    assert CHECK_SECONDS <= clock.t < CHECK_SECONDS + 0.2


def test_normal_exit_within_the_check_is_exited_ok(tmp_path: Path) -> None:
    launcher, _, clock = make(setup(tmp_path), lambda c: FakeProcess(c, code=0, exit_after=0.5))
    result = launcher.launch(LaunchMode.RUN)
    assert (result.kind, result.exit_code) == (LaunchKind.EXITED_OK, 0)
    assert clock.t < 1.0  # returns as soon as the process has ended


def test_error_exit_within_the_check_is_exited_error(tmp_path: Path) -> None:
    launcher, _, _ = make(setup(tmp_path), lambda c: FakeProcess(c, code=255, exit_after=0.3))
    result = launcher.launch(LaunchMode.OPEN)
    assert (result.kind, result.exit_code) == (LaunchKind.EXITED_ERROR, 255)


def test_exit_after_the_check_is_still_reported_running(tmp_path: Path) -> None:
    launcher, _, _ = make(setup(tmp_path), lambda c: FakeProcess(c, code=1, exit_after=CHECK_SECONDS + 5))
    assert launcher.launch(LaunchMode.RUN).kind is LaunchKind.RUNNING


def test_windows_could_not_start_the_program(tmp_path: Path) -> None:
    launcher, _, _ = make(setup(tmp_path), raises=OSError("bad exe"))
    result = launcher.launch(LaunchMode.OPEN)
    assert result.kind is LaunchKind.START_FAILED and "could not start" in result.problem


# -- configuration (M7-D3) ---------------------------------------------------------------------


def test_default_config_is_the_per_user_godot_json(isolated_local_app_data: Path) -> None:
    assert default_config_path() == isolated_local_app_data / "KYRON" / "godot.json"
    assert GodotLauncher().config_path == default_config_path()


def test_missing_config_is_not_configured_and_starts_nothing(tmp_path: Path) -> None:
    launcher, calls, _ = make(tmp_path / "godot.json")
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.NOT_CONFIGURED
    assert calls == []


@pytest.mark.parametrize("text, problem", [
    ("{broken", "not valid JSON"),
    ("[1, 2]", "must hold an object"),
    ('{"project": "x"}', "no \"executable\""),
    ('{"executable": "  ", "project": "x"}', "no \"executable\""),
    ('{"executable": "x.exe"}', "no \"project\""),
])
def test_unusable_config_is_invalid_and_starts_nothing(tmp_path: Path, text: str, problem: str) -> None:
    config = tmp_path / "godot.json"
    config.write_text(text, encoding="utf-8")
    launcher, calls, _ = make(config)
    result = launcher.launch(LaunchMode.RUN)
    assert result.kind is LaunchKind.INVALID_CONFIG and problem in result.problem and calls == []


def test_missing_program_or_project_file_is_invalid(tmp_path: Path) -> None:
    assert "program" in load_settings(setup(tmp_path / "a", executable=False)).problem  # type: ignore[union-attr]
    assert "project.godot" in load_settings(setup(tmp_path / "b", project=False)).problem  # type: ignore[union-attr]


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    launcher, _, _ = make(setup(tmp_path, extra={"comment": "my game"}))
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.RUNNING


def test_config_is_read_at_every_launch(tmp_path: Path) -> None:
    config = tmp_path / "godot.json"
    launcher, calls, _ = make(config)
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.NOT_CONFIGURED
    setup(tmp_path)  # the user adds the file while KYRON runs
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.RUNNING and len(calls) == 1


def test_a_path_the_file_system_rejects_is_invalid_not_a_crash(tmp_path: Path) -> None:
    config = tmp_path / "godot.json"
    config.write_text(json.dumps({"executable": "bad\x00name.exe", "project": "x"}), encoding="utf-8")
    launcher, calls, _ = make(config)
    assert launcher.launch(LaunchMode.OPEN).kind is LaunchKind.INVALID_CONFIG and calls == []


# -- safety and logging ------------------------------------------------------------------------


def test_launcher_never_uses_a_shell_kill_or_terminate() -> None:
    for word in ("shell=True", "os.system", ".kill(", ".terminate(", "taskkill", "os.startfile"):
        assert word not in SOURCE, word


def test_launcher_imports_only_the_standard_library() -> None:
    roots = set()
    for node in ast.walk(ast.parse(SOURCE)):
        if isinstance(node, ast.Import):
            roots |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    assert roots <= {"__future__", "json", "logging", "os", "subprocess", "time", "collections", "dataclasses",
                     "enum", "pathlib", "typing"}, roots


def test_logs_never_contain_paths(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="integrations.godot.launcher")
    for factory in (None, lambda c: FakeProcess(c, code=3)):
        launcher, _, _ = make(setup(tmp_path / str(id(factory))), factory)
        launcher.launch(LaunchMode.RUN)
    make(tmp_path / "missing.json")[0].launch(LaunchMode.OPEN)
    text = caplog.text
    assert "Godot run" in text and str(tmp_path) not in text and "My Game" not in text and ".exe" not in text


def test_spawn_detached_uses_an_argument_list_and_no_console(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen: dict = {}

    class Popen:
        def __init__(self, arguments, **options):
            seen.update(options, arguments=arguments)

    monkeypatch.setattr(launcher_module.subprocess, "Popen", Popen)
    launcher_module.spawn_detached(["godot.exe", "--path", "My Game"], tmp_path)
    assert seen["arguments"] == ["godot.exe", "--path", "My Game"] and "shell" not in seen
    assert seen["stdin"] is seen["stdout"] is seen["stderr"] is launcher_module.subprocess.DEVNULL
    assert seen["cwd"] == tmp_path
