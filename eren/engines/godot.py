"""Godot executor: the EREN side of M7 (ADR-005 executor for engine ``GODOT``).

V1 Godot support is launch only (A-4 R6 §3 row 10; Owner decision Q-A4-3):
``OPEN`` opens the configured project in the Godot editor, ``RUN`` runs it
(Owner decisions M7-D2, M7-D2b). Any other action, such as ``CLOSE``, is not a
capability, so the registry refuses it before anything is done; KYRON never
closes or kills Godot (ADR-011 D10).

Outcomes follow the launch evidence (Owner decision M7-D4):

* ``REFUSED`` (nothing was started): Godot is not configured, the settings are
  not usable, or Windows could not start the program;
* ``COMPLETED``: Godot was still running at the end of the short check, or
  ended normally (exit code 0) within it;
* ``FAILED`` with ``partial=NO``: Godot ended with an error code within the
  check, so nothing of it remains running.

It never imports ``subprocess`` or starts a process itself: the launcher in
``integrations/godot`` does that (ADR-011 D11).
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
    refused,
)
from eren.planning.plan import Action
from integrations.godot.launcher import CHECK_SECONDS, GodotLauncher, LaunchKind, LaunchMode, LaunchResult

_LOGGER = logging.getLogger(__name__)

ENGINE = "GODOT"
CONTRACT_VERSION = "1"  # the ADR-005 V1 executor interface (r9 §4.2); Godot has no wire protocol
MODES = {"OPEN": LaunchMode.OPEN, "RUN": LaunchMode.RUN}
CAPABILITIES = frozenset(MODES)

NOT_CONFIGURED = ("Godot is not set up yet, so nothing was started. Add the Godot program and your project folder "
                  "to {path} as \"executable\" and \"project\".")
INVALID_CONFIG = "Godot could not be started because {problem}, so nothing was started. Please check {path}."
START_FAILED = "Windows could not start the Godot program, so nothing was started. Please check {path}."
OPENED = "Godot opened your project."
RUNNING = "Your game is running."
OPEN_ENDED = "Godot started and closed again normally."
RUN_ENDED = "Your game ran and closed normally."
EXITED_ERROR = ("Godot stopped with an error right after starting (exit code {code}), so nothing is running. "
                "Please check the Godot program and your project.")


def result_for(mode: LaunchMode, launch: LaunchResult, config_path: str) -> ActionResult:
    """Map the launch evidence to an outcome (M7-D4)."""
    kind = launch.kind
    if kind is LaunchKind.NOT_CONFIGURED:
        return refused(NOT_CONFIGURED.format(path=config_path))
    if kind is LaunchKind.INVALID_CONFIG:
        return refused(INVALID_CONFIG.format(problem=launch.problem, path=config_path))
    if kind is LaunchKind.START_FAILED:
        return refused(START_FAILED.format(path=config_path))
    if kind is LaunchKind.RUNNING:
        return completed(OPENED if mode is LaunchMode.OPEN else RUNNING)
    if kind is LaunchKind.EXITED_OK:
        return completed(OPEN_ENDED if mode is LaunchMode.OPEN else RUN_ENDED)
    return ActionResult(ActionOutcome.FAILED, EXITED_ERROR.format(code=launch.exit_code), PartialChanges.NO)


class GodotExecutor:
    """The executor for Godot: open or run the one configured project."""

    def __init__(self, launcher: GodotLauncher | None = None) -> None:
        """Use ``launcher`` (default: the per-user configuration); construction performs no I/O."""
        self._launcher = launcher if launcher is not None else GodotLauncher()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Godot", contract_version=CONTRACT_VERSION,
                                action_timeout=CHECK_SECONDS)

    @property
    def capabilities(self) -> frozenset[str]:
        return CAPABILITIES

    def execute(self, action: Action) -> ActionResult:
        """Open or run the configured project on the mission worker and report the evidence."""
        mode = MODES.get(action.action)
        if mode is None:
            return refused(not_capable_message(ENGINE, action.action))
        return result_for(mode, self._launcher.launch(mode), str(self._launcher.config_path))

    def shutdown(self) -> None:
        """Nothing to stop: Godot runs on its own and is never closed by KYRON (ADR-011 D10)."""
