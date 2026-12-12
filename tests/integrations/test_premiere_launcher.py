"""PR-003 (M11): the Premiere launcher — configuration, first use, detection, launch and outcome evidence.

Specification v0.1.1: T-05 to T-11, T-13 and the launcher side of T-14. A fake
spawn records the command line and returns a fake process; a fake clock
advances only through ``sleep``. No Premiere is started.
"""

from __future__ import annotations

import ast
import json
import logging
from collections.abc import Sequence
from pathlib import Path

import pytest

from integrations.video_editing import premiere_launcher as launcher_module
from integrations.video_editing.premiere_launcher import (
    CHECK_SECONDS,
    LaunchKind,
    PremiereLauncher,
    PremiereSettings,
    default_config_path,
    detect_executable,
    load_settings,
)

SOURCE = Path(launcher_module.__file__).read_text(encoding="utf-8")


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += max(seconds, 0.001)


class FakeProcess:
    """Exits with ``code`` once ``exit_after`` fake seconds have passed (``None``: keeps running)."""

    def __init__(self, clock: Clock, code: int | None = None, exit_after: float = 0.0) -> None:
        self.clock, self.code, self.exit_after, self.start = clock, code, exit_after, clock.t

    def poll(self) -> int | None:
        if self.code is not None and self.clock.t - self.start >= self.exit_after:
            return self.code
        return None


class Spawner:
    def __init__(self, clock: Clock, code: int | None = None, exit_after: float = 0.0, error: Exception | None = None):
        self.clock, self.code, self.exit_after, self.error = clock, code, exit_after, error
        self.calls: list[tuple[list[str], Path]] = []

    def __call__(self, arguments: Sequence[str], folder: Path) -> FakeProcess:
        self.calls.append((list(arguments), folder))
        if self.error is not None:
            raise self.error
        return FakeProcess(self.clock, self.code, self.exit_after)


def install(root: Path, years: Sequence[int] = (2026,), without_program: Sequence[int] = ()) -> Path:
    adobe = root / "Program Files" / "Adobe"
    for year in years:
        folder = adobe / f"Adobe Premiere Pro {year}"
        folder.mkdir(parents=True)
        if year not in without_program:
            (folder / "Adobe Premiere Pro.exe").write_bytes(b"MZ")
    return adobe


def configure(tmp_path: Path, *, project: bool = True, data: object | None = None) -> tuple[Path, Path, Path]:
    adobe = install(tmp_path)
    exe = adobe / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro.exe"
    edit = tmp_path / "Edits" / "My Edit.prproj"
    edit.parent.mkdir(parents=True)
    edit.write_bytes(b"<prproj/>")
    config = tmp_path / "KYRON" / "premiere.json"
    config.parent.mkdir(parents=True)
    content = data if data is not None else {"executable": str(exe), "project": str(edit) if project else ""}
    config.write_text(json.dumps(content), encoding="utf-8")
    return config, exe, edit


def launcher(config: Path, spawner: Spawner, clock: Clock, adobe: Path | None = None) -> PremiereLauncher:
    return PremiereLauncher(config, adobe_folder=adobe, spawn=spawner, check=CHECK_SECONDS, poll=0.1,
                            clock=clock, sleep=clock.sleep)


def test_default_config_path_is_per_user(isolated_local_app_data: Path) -> None:
    assert default_config_path() == isolated_local_app_data / "KYRON" / "premiere.json"


# -- T-05 launch arguments ---------------------------------------------------------------------


def test_t05_with_project_passes_program_and_project(tmp_path: Path) -> None:
    config, exe, edit = configure(tmp_path)
    clock = Clock()
    spawner = Spawner(clock)
    result = launcher(config, spawner, clock).launch()
    assert spawner.calls == [([str(exe), str(edit)], edit.parent)]
    assert (result.kind, result.with_project) == (LaunchKind.RUNNING, True)


def test_t05_without_project_starts_premiere_alone(tmp_path: Path) -> None:
    config, exe, _ = configure(tmp_path, project=False)
    clock = Clock()
    spawner = Spawner(clock)
    result = launcher(config, spawner, clock).launch()
    assert spawner.calls == [([str(exe)], exe.parent)]
    assert (result.kind, result.with_project) == (LaunchKind.RUNNING, False)


def test_t05_settings_arguments_are_a_list_never_a_shell_string(tmp_path: Path) -> None:
    settings = PremiereSettings(Path("C:/P/Adobe Premiere Pro.exe"), Path("C:/E/x y.prproj"))
    assert settings.arguments() == [str(Path("C:/P/Adobe Premiere Pro.exe")), str(Path("C:/E/x y.prproj"))]
    assert "shell=True" not in SOURCE and "DETACHED_PROCESS" in SOURCE


# -- T-06 invalid configuration refuses --------------------------------------------------------


@pytest.mark.parametrize("data, problem", [
    ("not json", "not valid JSON"),
    ([1], "must hold an object"),
    ({"project": ""}, "no \"executable\""),
    ({"executable": 5, "project": ""}, "no \"executable\""),
    ({"executable": "C:/missing/Adobe Premiere Pro.exe", "project": ""}, "program in premiere.json was not found"),
])
def test_t06_invalid_configuration_starts_nothing(tmp_path: Path, data: object, problem: str) -> None:
    config = tmp_path / "premiere.json"
    config.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    clock = Clock()
    spawner = Spawner(clock)
    result = launcher(config, spawner, clock).launch()
    assert result.kind is LaunchKind.INVALID_CONFIG and problem in result.problem and spawner.calls == []


@pytest.mark.parametrize("project", ["C:/missing/My Edit.prproj", "WRONG_SUFFIX", 7])
def test_t06_bad_project_starts_nothing(tmp_path: Path, project: object) -> None:
    config, exe, edit = configure(tmp_path)
    if project == "WRONG_SUFFIX":
        other = edit.with_suffix(".txt")
        other.write_bytes(b"x")
        project = str(other)
    config.write_text(json.dumps({"executable": str(exe), "project": project}), encoding="utf-8")
    clock = Clock()
    spawner = Spawner(clock)
    assert launcher(config, spawner, clock).launch().kind is LaunchKind.INVALID_CONFIG and spawner.calls == []


def test_t06_project_suffix_is_case_insensitive(tmp_path: Path) -> None:
    config, exe, edit = configure(tmp_path)
    upper = edit.with_name("Loud.PRPROJ")
    upper.write_bytes(b"x")
    config.write_text(json.dumps({"executable": str(exe), "project": str(upper)}), encoding="utf-8")
    settings = load_settings(config)
    assert isinstance(settings, PremiereSettings) and settings.project == upper


# -- T-07 to T-10 first use and detection ------------------------------------------------------


def test_t07_missing_file_is_created_once_with_the_detected_program(tmp_path: Path) -> None:
    adobe = install(tmp_path)
    config = tmp_path / "KYRON" / "premiere.json"
    clock = Clock()
    spawner = Spawner(clock)
    result = launcher(config, spawner, clock, adobe).launch()
    exe = adobe / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro.exe"
    assert json.loads(config.read_text(encoding="utf-8")) == {"executable": str(exe), "project": ""}
    assert not config.with_name("premiere.json.tmp").exists()
    assert spawner.calls == [([str(exe)], exe.parent)] and result.kind is LaunchKind.RUNNING
    before = config.read_bytes()
    launcher(config, spawner, clock, adobe).launch()
    assert config.read_bytes() == before  # created once only


def test_t08_missing_file_and_no_premiere_is_not_configured(tmp_path: Path) -> None:
    config = tmp_path / "KYRON" / "premiere.json"
    clock = Clock()
    spawner = Spawner(clock)
    result = launcher(config, spawner, clock, tmp_path / "No Adobe").launch()
    assert json.loads(config.read_text(encoding="utf-8")) == {"executable": "", "project": ""}
    assert result.kind is LaunchKind.NOT_CONFIGURED and spawner.calls == []


@pytest.mark.parametrize("content", [b'{"executable": "C:/x.exe", "project": ""}', b"{broken", b"\xff\xfe\x00"])
def test_t09_an_existing_file_is_never_modified(tmp_path: Path, content: bytes) -> None:
    adobe = install(tmp_path)
    config = tmp_path / "premiere.json"
    config.write_bytes(content)
    clock = Clock()
    result = launcher(config, Spawner(clock), clock, adobe).launch()
    assert config.read_bytes() == content and result.kind is LaunchKind.INVALID_CONFIG


def test_t09_create_never_replaces_a_file_that_appears_meanwhile(tmp_path: Path) -> None:
    config = tmp_path / "premiere.json"
    config.write_bytes(b"mine")
    with pytest.raises(OSError):
        launcher_module.create_config(config, None)
    assert config.read_bytes() == b"mine" and not config.with_name("premiere.json.tmp").exists()


def test_t10_detection_picks_the_highest_year_that_has_the_program(tmp_path: Path) -> None:
    adobe = install(tmp_path, years=(2023, 2025, 2026, 2027), without_program=(2027,))
    (adobe / "Adobe Premiere Pro Beta").mkdir()
    (adobe / "Adobe After Effects 2026").mkdir()
    assert detect_executable(adobe) == adobe / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro.exe"
    assert detect_executable(tmp_path / "nowhere") is None


# -- T-11 outcome evidence ---------------------------------------------------------------------


@pytest.mark.parametrize("code, exit_after, kind", [
    (None, 0.0, LaunchKind.RUNNING),
    (0, 0.5, LaunchKind.EXITED_OK),
    (1, 0.5, LaunchKind.EXITED_ERROR),
    (0, CHECK_SECONDS + 5, LaunchKind.RUNNING),  # exits only after the check: still counts as running
])
def test_t11_outcome_depends_only_on_the_started_process(tmp_path: Path, code, exit_after, kind) -> None:
    config, _, _ = configure(tmp_path)
    clock = Clock()
    result = launcher(config, Spawner(clock, code, exit_after), clock).launch()
    assert result.kind is kind and result.exit_code == (code if kind is not LaunchKind.RUNNING else None)
    assert clock.t <= CHECK_SECONDS + 0.2


def test_t11_start_error_is_start_failed(tmp_path: Path) -> None:
    config, _, _ = configure(tmp_path)
    clock = Clock()
    result = launcher(config, Spawner(clock, error=OSError("access denied")), clock).launch()
    assert result.kind is LaunchKind.START_FAILED and "Windows could not start" in result.problem


# -- T-13 logs and T-14 placement --------------------------------------------------------------


def test_t13_no_paths_in_logs(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    adobe = install(tmp_path)
    config = tmp_path / "KYRON" / "premiere.json"
    clock = Clock()
    launcher(config, Spawner(clock), clock, adobe).launch()          # first use
    launcher(config, Spawner(clock, 3, 0.1), clock, adobe).launch()  # exit error
    config.write_text("{broken", encoding="utf-8")
    launcher(config, Spawner(clock), clock, adobe).launch()          # invalid
    assert caplog.records
    assert str(tmp_path) not in caplog.text and "Premiere Pro 2026" not in caplog.text and ".prproj" not in caplog.text


def test_t14_launcher_uses_only_the_standard_library() -> None:
    tree = ast.parse(SOURCE)
    modules = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert modules <= {"__future__", "json", "logging", "os", "subprocess", "time", "collections", "dataclasses",
                       "enum", "pathlib", "typing"}
    assert "print(" not in SOURCE
