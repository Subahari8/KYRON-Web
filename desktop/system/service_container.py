"""The application's single service container (RT-001 FR-019, SC-1 to SC-5).

ApplicationContext owns exactly one ServiceContainer and is the only place
where registrations happen. The container stores already-created services by
name and returns them unchanged. It never initializes, starts or shuts down a
service, and registration order is never used for the Runtime lifecycle.
Dependency declarations are excluded from V1 (SC-6, NA-6).
"""

from __future__ import annotations


class DuplicateServiceError(RuntimeError):
    """Raised when a service name is registered a second time (SC-2)."""


class ServiceNotFoundError(LookupError):
    """Raised when no service is registered under the requested name (SC-3)."""


class ServiceContainer:
    """Store and resolve services created by ApplicationContext."""

    def __init__(self) -> None:
        """Create an empty container; it registers nothing, not even itself."""
        self._services: dict[str, object] = {}

    def register(self, name: str, service: object) -> None:
        """Register one already-created service under a unique name.

        Raises:
            ValueError: If the name is empty.
            DuplicateServiceError: If the name is already registered.
        """
        if not name:
            raise ValueError("Service name cannot be empty.")
        if name in self._services:
            raise DuplicateServiceError(f"Service '{name}' is already registered.")
        self._services[name] = service

    def resolve(self, name: str) -> object:
        """Return the exact object registered under the name.

        Raises:
            ServiceNotFoundError: If no service is registered under the name.
        """
        try:
            return self._services[name]
        except KeyError:
            raise ServiceNotFoundError(
                f"Service '{name}' is not registered.",
            ) from None
