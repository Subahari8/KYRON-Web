"""Blender executor: the EREN side of M6 (ADR-005 r9 executor for engine ``BLENDER``).

It turns a planned CREATE action into a typed command, hands it to the Queue
Client (``integrations/blender``) and maps the evidence to an r9 outcome
(§4.6 messages, §4.8 rows). It never imports ``bpy`` or the add-on's
Blender-side executors (Owner architecture rule 1; validator rule V-6).

Interim rule (Owner decision OD-10, pending the Architecture Authority's
review of the claim/withdraw correction): KYRON's own successful withdrawal is
reported as ``OUTCOME_UNKNOWN``, never ``REFUSED``.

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
from shared.contracts.blender import CONTRACT_VERSION, create_parameters_problem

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
WITHDRAWN = ("Blender did not pick up the command within 15 seconds. KYRON withdrew it, but cannot yet confirm "
             "that nothing changed. Is the KYRON add-on running in Blender?")
CLAIM_OBSERVED = ("Blender took the command but did not answer within 15 seconds. It may or may not have changed "
                  "the scene, and it may still finish.")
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


def result_for(delivery: Delivery, params: dict[str, object]) -> ActionResult:
    """Map Queue Client evidence to an r9 outcome (§4.8 rows; §4.6 messages)."""
    kind = delivery.kind
    if kind is DeliveryKind.NOT_PUBLISHED:
        return refused(NOT_PUBLISHED)  # B-3
    if kind is DeliveryKind.CLOSED:
        return refused(CLOSED)  # B-4
    if kind is DeliveryKind.INCONSISTENT:
        return outcome_unknown(INCONSISTENT)  # B-8
    if kind is DeliveryKind.WITHDRAWN:
        return outcome_unknown(WITHDRAWN)  # B-5 under the interim rule (OD-10)
    if kind is DeliveryKind.CLAIM_OBSERVED:
        return outcome_unknown(CLAIM_OBSERVED)  # B-6
    if kind is DeliveryKind.UNRESOLVED:
        return outcome_unknown(UNRESOLVED)  # B-7
    result = delivery.result
    applied = tuple(str(name) for name in result.get("applied", ()))  # type: ignore[union-attr]
    if delivery.row == "A-1":
        return completed(f"Blender created {_plural(len(applied))}.", applied)
    if delivery.row == "A-2":
        reason = REASONS.get(str(result.get("reason_code")), "it was refused")
        return refused(f"Blender did not run the command ({reason}), so nothing was changed.")
    if delivery.row == "A-3":
        return ActionResult(ActionOutcome.FAILED, FAILED_NO, PartialChanges.NO)
    if delivery.row == "A-4":
        return ActionResult(
            ActionOutcome.FAILED,
            f"Blender reported an error after creating {len(applied)} of {params['quantity']} objects. These remain "
            "in the scene. Undo (Ctrl+Z) in Blender may remove them; please check the scene.",
            PartialChanges.YES,
            applied,
        )
    if delivery.row == "A-5":
        return ActionResult(ActionOutcome.FAILED, FAILED_UNKNOWN, PartialChanges.UNKNOWN, applied)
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
