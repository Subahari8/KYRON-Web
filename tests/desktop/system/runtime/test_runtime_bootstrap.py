"""RuntimeBootstrap tests (RT-001 FR-005, NA-11, NA-12; T-003, T-004, T-005, T-023)."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

import desktop.system.runtime.bootstrap as bootstrap_module
from shared.configuration.config_manager import ConfigManager
from desktop.system.log_manager import LogManager
from desktop.system.runtime.bootstrap import RuntimeBootstrap
from desktop.system.runtime.exceptions import RuntimeDependencyError
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.runtime.runtime import Runtime
from desktop.system.service_container import ServiceContainer
from tests.desktop.system.runtime.factory import build_test_runtime
from tests.desktop.system.runtime.support import ProbeMember


class Recorder:
    """A dependency that records every call made on it."""

    def __init__(self, calls: list[str], label: str) -> None:
        self._calls = calls
        self._label = label

    def __getattr__(self, name: str) -> object:
        def method(*args: object, **kwargs: object) -> object:
            self._calls.append(f"{self._label}.{name}")
            return None

        return method


def _dependencies(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "config_manager": ConfigManager(Path("does-not-exist.json")),
        "log_manager": LogManager(log_directory=Path("unused-log-dir")),
        "service_container": ServiceContainer(),
        "lifecycle_manager": LifecycleManager(),
        "members": [],
    }
    values.update(overrides)
    return values


# Construction with the real shared dependencies.


def test_builds_a_runtime_that_drives_the_injected_lifecycle() -> None:
    lifecycle = LifecycleManager()
    member = ProbeMember("a", [])

    runtime = RuntimeBootstrap(
        **_dependencies(lifecycle_manager=lifecycle, members=[member]),  # type: ignore[arg-type]
    ).build()
    runtime.start()

    assert isinstance(runtime, Runtime)
    assert lifecycle.state is LifecycleState.RUNNING


# T-003: missing or non-conforming dependencies fail before Runtime exists.


@pytest.mark.parametrize(
    "name",
    ["config_manager", "log_manager", "service_container", "lifecycle_manager", "members"],
)
def test_missing_dependency_raises(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    constructed: list[object] = []
    monkeypatch.setattr(
        bootstrap_module,
        "Runtime",
        lambda *args, **kwargs: constructed.append(args),
    )
    bootstrap = RuntimeBootstrap(**_dependencies(**{name: None}))  # type: ignore[arg-type]

    with pytest.raises(RuntimeDependencyError, match=name):
        bootstrap.build()

    assert constructed == []


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("config_manager", object()),
        ("log_manager", object()),
        ("service_container", object()),
        ("lifecycle_manager", object()),
        ("members", "not a member list"),
        ("members", ProbeMember("lonely", [])),
        ("members", [object()]),
    ],
)
def test_non_conforming_dependency_raises(name: str, value: object) -> None:
    bootstrap = RuntimeBootstrap(**_dependencies(**{name: value}))  # type: ignore[arg-type]

    with pytest.raises(RuntimeDependencyError):
        bootstrap.build()


def test_member_with_non_callable_shutdown_is_rejected() -> None:
    member = ProbeMember("a", [])
    member.shutdown = "not callable"  # type: ignore[assignment, method-assign]

    with pytest.raises(RuntimeDependencyError):
        RuntimeBootstrap(**_dependencies(members=[member])).build()  # type: ignore[arg-type]


def test_lifecycle_not_in_created_is_rejected() -> None:
    lifecycle = LifecycleManager()
    lifecycle.transition_to(LifecycleState.INITIALIZING)

    with pytest.raises(RuntimeDependencyError):
        RuntimeBootstrap(**_dependencies(lifecycle_manager=lifecycle)).build()  # type: ignore[arg-type]


def test_duplicate_members_are_rejected_by_the_runtime_constructor() -> None:
    member = ProbeMember("a", [])

    with pytest.raises(RuntimeDependencyError):
        RuntimeBootstrap(**_dependencies(members=[member, member])).build()  # type: ignore[arg-type]


# T-005, T-023: no loading, logging setup, registration, initialization or shutdown.


def test_bootstrap_calls_nothing_on_its_dependencies() -> None:
    calls: list[str] = []
    journal: list[tuple[str, str]] = []
    member = ProbeMember("a", journal)

    class RecordingConfig(Recorder):
        def get(self, key: str, default: object = None) -> object:
            calls.append("config.get")
            return default

        def load(self) -> None:
            calls.append("config.load")

    class RecordingLog(Recorder):
        def configure(self) -> None:
            calls.append("log.configure")

        def apply_settings(self, settings: object) -> None:
            calls.append("log.apply_settings")

        def shutdown(self) -> None:
            calls.append("log.shutdown")

    class RecordingContainer(Recorder):
        def register(self, name: str, service: object) -> None:
            calls.append("container.register")

        def resolve(self, name: str) -> object:
            calls.append("container.resolve")
            return None

    RuntimeBootstrap(
        config_manager=RecordingConfig(calls, "config"),
        log_manager=RecordingLog(calls, "log"),
        service_container=RecordingContainer(calls, "container"),
        lifecycle_manager=LifecycleManager(),
        members=[member],
    ).build()

    assert calls == []
    assert journal == []


# T-004: no production default; the test factory is separate.


def test_bootstrap_has_no_defaults_or_fallback_factories() -> None:
    parameters = inspect.signature(RuntimeBootstrap).parameters.values()

    assert all(parameter.default is inspect.Parameter.empty for parameter in parameters)
    assert {name for name in vars(RuntimeBootstrap) if not name.startswith("_")} == {
        "build",
    }


def test_test_factory_is_scoped_to_tests() -> None:
    runtime = build_test_runtime([ProbeMember("a", [])])

    assert isinstance(runtime, Runtime)
    assert build_test_runtime.__module__ == "tests.desktop.system.runtime.factory"
    production = Path(bootstrap_module.__file__).read_text(encoding="utf-8")
    assert "tests" not in production
