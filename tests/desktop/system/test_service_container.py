"""Tests for ServiceContainer (RT-001 FR-019, contracts SC-1 to SC-5, T-033)."""

from __future__ import annotations

import pytest

from desktop.system.service_container import (
    DuplicateServiceError,
    ServiceContainer,
    ServiceNotFoundError,
)


class _LifecycleProbe:
    """A service that records any lifecycle call made on it."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def initialize(self) -> None:
        self.calls.append("initialize")

    def start(self) -> None:
        self.calls.append("start")

    def shutdown(self) -> None:
        self.calls.append("shutdown")


# SC-2: register(name, service) rejects an empty name and a duplicate name.


def test_empty_name_raises_value_error() -> None:
    container = ServiceContainer()

    with pytest.raises(ValueError):
        container.register("", object())


def test_duplicate_name_raises_and_keeps_the_first_registration() -> None:
    container = ServiceContainer()
    first = object()
    container.register("config", first)

    with pytest.raises(DuplicateServiceError):
        container.register("config", object())

    assert container.resolve("config") is first


def test_rejected_empty_name_registers_nothing() -> None:
    container = ServiceContainer()

    with pytest.raises(ValueError):
        container.register("", object())

    with pytest.raises(ServiceNotFoundError):
        container.resolve("")


# SC-3: resolve(name) returns the exact object; an unknown name raises.


def test_resolve_returns_the_exact_registered_object() -> None:
    container = ServiceContainer()
    service = {"equal": "but distinct"}
    container.register("settings", service)

    assert container.resolve("settings") is service


def test_equal_but_distinct_objects_keep_their_identity() -> None:
    container = ServiceContainer()
    first = ["same"]
    second = ["same"]
    container.register("first", first)
    container.register("second", second)

    assert container.resolve("first") is first
    assert container.resolve("second") is second


def test_unknown_name_raises_service_not_found() -> None:
    container = ServiceContainer()

    with pytest.raises(ServiceNotFoundError):
        container.resolve("missing")


# SC-4: the container never initializes, starts or shuts down a service.


def test_registering_and_resolving_make_no_lifecycle_calls() -> None:
    container = ServiceContainer()
    service = _LifecycleProbe()

    container.register("probe", service)
    container.resolve("probe")

    assert service.calls == []


def test_container_exposes_no_lifecycle_operations() -> None:
    for name in ("initialize", "start", "stop", "shutdown"):
        assert not hasattr(ServiceContainer, name)


# SC-5: the container never registers itself.


def test_new_container_holds_no_registrations() -> None:
    container = ServiceContainer()

    for name in ("container", "service_container", "ServiceContainer"):
        with pytest.raises(ServiceNotFoundError):
            container.resolve(name)


# Error placement (E-1, C4): defined in core/service_container.py.


def test_errors_are_defined_beside_the_container() -> None:
    assert DuplicateServiceError.__module__ == "desktop.system.service_container"
    assert ServiceNotFoundError.__module__ == "desktop.system.service_container"
    assert DuplicateServiceError.__name__ != "RuntimeError"
    assert ServiceNotFoundError.__name__ != "RuntimeError"
