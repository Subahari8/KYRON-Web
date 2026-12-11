"""Blender executor: the EREN side of M6 (ADR-005 executor for engine ``BLENDER``; r9 with r11).

It turns a planned CREATE action into a typed command, hands it to the Queue
Client (``integrations/blender``) and maps the evidence to an outcome
(§4.6 messages, §4.8 rows). It never imports ``bpy`` or the add-on's
Blender-side executors (Owner architecture rule 1; validator rule V-6).

r11 (adopted by the Architecture Authority with CL-1 and CL-2; approved by the
Project Owner on 2026-12-11 for implementation under the experimental bypass):
KYRON's withdrawal backed by its own owner marker is ``REFUSED`` (row B-5),
ending interim rule OD-10. A result whose message carries the undo notice keeps
its outcome; the notice is added to the user message as information only.

Scope (Owner decisions OD-3, OD-7): CREATE only, Blender 5.1.x.
"""

from __future__ import annotations

import logging

from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    not_capable_message,
    outcome_unknown,
    refused,
)
from eren.planning.plan import Action
from integrations.blender.queue_client import WAIT_SECONDS, BlenderQueueClient, Delivery, DeliveryKind
from shared.contracts.blender import CONTRACT_VERSION, UNDO_UNAVAILABLE, create_parameters_problem

_LOGGER = logging.getLogger(__name__)

ENGINE = "BLENDER"
CAPABILITIES = frozenset({"CREATE"})

REASONS = {
    "expired": "it expired before Blender picked it up",
    "unsupported_version": "the KYRON add-on does not support this KYRON version",
    "unsupported_operation": "the KYRON add-on does not support it",
    "invalid_parameters": "the request was not valid",
    "precheck_failed": "Blender could not prepare it",
}
NOT_PUBLISHED = "KYRON could not send the command to Blender, so nothing was changed."
CLOSED = "KYRON is shutting down, so nothing was sent to Blender."
FAILED_NO = "Blender reported an error. No scene changes from this action remain."
FAILED_UNKNOWN = "Blender reported an error; some changes may remain in the scene. Please check it."
INCONSISTENT = "Blender's answer could not be trusted; some changes may remain in the scene. Please check it."
WITHDRAWN = ("Blender did not pick up the command within 15 seconds; nothing was changed. "
             "Is the KYRON add-on running?")  # r11 §4.5 D-2
CLAIM_OBSERVED = ("Blender may have taken the command but did not answer within 15 seconds. It may or may not have "
                  "changed the scene, and it may still finish.")  # r11 §4.5 D-4 with CL-2
UNRESOLVED = "KYRON could not confirm what happened to the command in Blender. Check the scene."


def parameters_from(action: Action) -> tuple[dict[str, object], str | None]:
    """Return the CREATE parameters for ``action`` and the problem with them, if any (r9 PC-6)."""
    details = dict(action.details)
    params: dict[str, object] = {"primitive": details.get("object"), "quantity": details.get("quantity", 1)}
    color, kind = details.get("color"), details.get("material")
    if color is not None or kind is not None:
        params["material"] = "_".join(str(part) for part in (color, kind) if part is not None)
    return params, create_parameters_problem(params)


def _plural(count: int) -> str:
    return f"{count} object{'s' if count != 1 else ''}"


def _with_undo_notice(message: str, result: dict[str, object]) -> str:
    """Add the undo notice when the add-on reported a failed undo push (r11 §4.6 item 2; informational)."""
    return f"{message} {UNDO_UNAVAILABLE}" if UNDO_UNAVAILABLE in str(result.get("message", "")) else message


def result_for(delivery: Delivery, params: dict[str, object]) -> ActionResult:
    """Map Queue Client evidence to an outcome (r11 §4.8 rows; §4.6 messages)."""
    kind = delivery.kind
    if kind is DeliveryKind.NOT_PUBLISHED:
        return refused(NOT_PUBLISHED)  # B-3
    if kind is DeliveryKind.CLOSED:
        return refused(CLOSED)  # B-4
    if kind is DeliveryKind.INCONSISTENT:
        return outcome_unknown(INCONSISTENT)  # B-8
    if kind is DeliveryKind.WITHDRAWN:
        return refused(WITHDRAWN)  # B-5 (r11 M-3): KYRON's own marker, command still in the inbox
    if kind is DeliveryKind.CLAIM_OBSERVED:
        return outcome_unknown(CLAIM_OBSERVED)  # B-6
    if kind is DeliveryKind.UNRESOLVED:
        return outcome_unknown(UNRESOLVED)  # B-7
    result = delivery.result
    applied = tuple(str(name) for name in result.get("applied", ()))  # type: ignore[union-attr]
    if delivery.row == "A-1":
        return completed(_with_undo_notice(f"Blender created {_plural(len(applied))}.", result), applied)
    if delivery.row == "A-2":
        reason = REASONS.get(str(result.get("reason_code")), "it was refused")
        return refused(f"Blender did not run the command ({reason}), so nothing was changed.")
    if delivery.row == "A-3":
        return ActionResult(ActionOutcome.FAILED, _with_undo_notice(FAILED_NO, result), PartialChanges.NO)
    if delivery.row == "A-4":
        return ActionResult(
            ActionOutcome.FAILED,
            _with_undo_notice(f"Blender reported an error after creating {len(applied)} of {params['quantity']} "
                              "objects. These remain in the scene. Undo (Ctrl+Z) in Blender may remove them; please "
                              "check the scene.", result),
            PartialChanges.YES,
            applied,
        )
    if delivery.row == "A-5":
        return ActionResult(ActionOutcome.FAILED, _with_undo_notice(FAILED_UNKNOWN, result), PartialChanges.UNKNOWN,
                            applied)
    return outcome_unknown(UNRESOLVED)  # not reachable: every valid row is handled above


class BlenderExecutor:
    """The r9 executor for Blender: CREATE through the command queue."""

    def __init__(self, client: BlenderQueueClient | None = None) -> None:
        """Use ``client`` (default: the per-user queue folder); construction performs no I/O."""
        self._client = client if client is not None else BlenderQueueClient()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Blender", contract_version=CONTRACT_VERSION,
                                action_timeout=WAIT_SECONDS)

    @property
    def capabilities(self) -> frozenset[str]:
        return CAPABILITIES

    def execute(self, action: Action) -> ActionResult:
        """Run one CREATE action on the mission worker and return what the evidence establishes."""
        if action.action not in CAPABILITIES:
            return refused(not_capable_message(ENGINE, action.action))
        params, problem = parameters_from(action)
        if problem is not None:  # r9 B-2: refused before anything is written
            _LOGGER.info("Blender action refused before sending: %s.", problem)
            return refused(f"Blender cannot do that yet ({problem}), so nothing was changed.")
        return result_for(self._client.submit("CREATE", params), params)

    def shutdown(self) -> None:
        """Stop sending and withdraw this session's pending commands (r9 R-11); never raises."""
        self._client.shutdown()
