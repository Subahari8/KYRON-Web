"""Test-only Runtime factory (RT-001 FR-005, T-004).

Explicitly scoped to tests: it lives under ``tests/`` and is never imported by
production code. It builds lightweight stand-ins for the shared dependencies
and goes through the production RuntimeBootstrap, which has no defaults.
"""

from __future__ import annotations

from collections.abc import Sequence

from desktop.system.runtime.bootstrap import RuntimeBootstrap
from desktop.system.runtime.interfaces import RuntimeMember
from desktop.system.runtime.lifecycle import LifecycleManager
from desktop.system.runtime.runtime import Runtime


class StubConfig:
    def load(self) -> dict[str, object]:
        return {}

    def get(self, key: str, default: object = None) -> object:
        return default


class StubLog:
    def configure(self) -> None:
        pass

    def apply_settings(self, settings: object) -> None:
        pass

    def shutdown(self) -> None:
        pass


class StubContainer:
    def register(self, name: str, service: object) -> None:
        pass

    def resolve(self, name: str) -> object:
        raise LookupError(name)


def build_test_runtime(
    members: Sequence[RuntimeMember] = (),
    lifecycle: LifecycleManager | None = None,
) -> Runtime:
    """Build a Runtime for tests through the production Bootstrap."""
    return RuntimeBootstrap(
        config_manager=StubConfig(),
        log_manager=StubLog(),
        service_container=StubContainer(),
        lifecycle_manager=lifecycle if lifecycle is not None else LifecycleManager(),
        members=members,
    ).build()
