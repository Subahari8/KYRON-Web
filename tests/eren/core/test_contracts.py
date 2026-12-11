"""Request and result contract tests."""

from __future__ import annotations

import dataclasses

import pytest

from eren.core.contracts import (
    MAX_REQUEST_LENGTH,
    ErenRequest,
    ErenResult,
    FacadeState,
    FacadeStatus,
    InvalidRequestError,
    RequestSource,
    ResultStatus,
)


def test_request_strips_text_and_defaults_to_typed() -> None:
    request = ErenRequest("  open blender \n")

    assert request.text == "open blender"
    assert request.source is RequestSource.TYPED


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_empty_request_is_rejected(text: str) -> None:
    with pytest.raises(InvalidRequestError, match="empty"):
        ErenRequest(text)


@pytest.mark.parametrize("text", [None, 42, b"open"])
def test_non_text_request_is_rejected(text: object) -> None:
    with pytest.raises(InvalidRequestError):
        ErenRequest(text)  # type: ignore[arg-type]


def test_overlong_request_is_rejected() -> None:
    ErenRequest("x" * MAX_REQUEST_LENGTH)
    with pytest.raises(InvalidRequestError, match="longer"):
        ErenRequest("x" * (MAX_REQUEST_LENGTH + 1))


def test_contracts_are_immutable_snapshots() -> None:
    result = ErenResult(1, ResultStatus.COMPLETED, "understood", "m", "r")
    status = FacadeStatus(FacadeState.IDLE)

    for value in (ErenRequest("open"), result, status):
        with pytest.raises(dataclasses.FrozenInstanceError):
            value.text = "x"  # type: ignore[union-attr]


def test_invalid_request_error_is_a_value_error() -> None:
    assert issubclass(InvalidRequestError, ValueError)
    assert [s.value for s in ResultStatus] == ["completed", "unsupported", "error"]
    assert [s.value for s in FacadeState] == ["not_started", "idle", "processing", "stopped"]
