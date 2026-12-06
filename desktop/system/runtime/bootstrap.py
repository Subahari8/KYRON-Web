"""Injection-only RuntimeBootstrap (RT-001 FR-005; AD-P-4, NA-11, NA-12).

RuntimeBootstrap receives the exact shared dependencies and the member list,
validates them, and constructs Runtime. It never loads configuration,
initializes logging, registers services, initializes members, shuts down
resources or builds fallback objects. It imports only the standard library
and the Runtime package, so dependencies are checked by interface, not by
class.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from desktop.system.runtime.exceptions import RuntimeDependencyError
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.runtime.runtime import Runtime

_REQUIRED_OPERATIONS: dict[str, tuple[str, ...]] = {
    "config_manager": ("load", "get"),
    "log_manager": ("configure", "apply_settings", "shutdown"),
    "service_container": ("register", "resolve"),
}
_MEMBER_OPERATIONS = ("initialize", "shutdown")


class RuntimeBootstrap:
    """Validate injected dependencies and construct Runtime."""

    def __init__(
        self,
        *,
        config_manager: object,
        log_manager: object,
        service_container: object,
        lifecycle_manager: object,
        members: object,
    ) -> None:
        """Hold the injected dependencies; nothing is validated or called yet."""
        self._dependencies: dict[str, object] = {
            "config_manager": config_manager,
            "log_manager": log_manager,
            "service_container": service_container,
            "lifecycle_manager": lifecycle_manager,
            "members": members,
        }

    def build(self) -> Runtime:
        """Validate the dependencies, then construct Runtime in ``Created``.

        Raises:
            RuntimeDependencyError: If a dependency is missing or does not
                conform to its expected interface, if the LifecycleManager is
                not in ``Created``, or (from the Runtime constructor) if the
                same member appears twice.
        """
        for name, value in self._dependencies.items():
            if value is None:
                raise RuntimeDependencyError(f"Missing dependency: {name}.")

        for name, operations in _REQUIRED_OPERATIONS.items():
            self._require_operations(name, self._dependencies[name], operations)

        lifecycle = self._dependencies["lifecycle_manager"]
        if not isinstance(lifecycle, LifecycleManager):
            raise RuntimeDependencyError(
                "lifecycle_manager does not conform: expected a LifecycleManager.",
            )
        if lifecycle.state is not LifecycleState.CREATED:
            raise RuntimeDependencyError(
                f"lifecycle_manager must be in Created; it is in {lifecycle.state}.",
            )

        members = self._dependencies["members"]
        if not isinstance(members, Sequence) or isinstance(
            members,
            (str, bytes, bytearray, Mapping),
        ):
            raise RuntimeDependencyError(
                "members does not conform: expected a sequence of Runtime members.",
            )
        for index, member in enumerate(members):
            self._require_operations(f"members[{index}]", member, _MEMBER_OPERATIONS)

        return Runtime(lifecycle, members)

    @staticmethod
    def _require_operations(
        name: str,
        value: object,
        operations: tuple[str, ...],
    ) -> None:
        for operation in operations:
            if not callable(getattr(value, operation, None)):
                raise RuntimeDependencyError(
                    f"{name} does not conform: no callable {operation}().",
                )
