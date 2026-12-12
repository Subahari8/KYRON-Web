"""Premiere executor: the EREN side of M11 / PR-003 (ADR-005 executor for engine ``PREMIERE``).

V1 Premiere support is launch only (A-4 R6 §3 row 12; Owner decisions Q-A4-3,
M11-D1 to M11-D7): **OPEN** starts Adobe Premiere Pro with the one configured
project file, or alone when none is set. Every other action is refused as not
capable; KYRON never closes Premiere (ADR-011 D10).

Outcomes report only what was observed of the started process (M11-D6, the
M7-D4 rule, clarified by the Architecture Authority's AA-P3):

* ``REFUSED`` (nothing was started): Premiere is not configured, the settings
  are not usable, or Windows could not start the program;
* ``COMPLETED``: the started process was still running at the end of the short
  check, or ended normally within it. **This does not establish that the
  project loaded**, and no answer claims that it did;
* ``FAILED`` with ``partial=NO``: the started process ended with an error code.

It never imports ``subprocess`` or starts a process itself: the launcher in
``integrations/video_editing`` does that (ADR-011 D11; AA-P5).
"""

from __future__ import annotations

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
from integrations.video_editing.premiere_launcher import CHECK_SECONDS, LaunchKind, LaunchResult, PremiereLauncher

ENGINE = "PREMIERE"
CONTRACT_VERSION = "1"  # the ADR-005 V1 executor interface; Premiere has no wire protocol
CAPABILITIES = frozenset({"OPEN"})

STARTED_WITH_PROJECT = ("Premiere was started with your project file. KYRON cannot confirm that the project is open; "
                        "please check Premiere.")
STARTED_ALONE = "Premiere was started. To open a project, set its path in premiere.json."
NOT_CONFIGURED = "Premiere is not configured, so nothing was started. Please set the Premiere program in {path}."
NOT_USABLE = "{problem}, so nothing was started. Please check {path}."
EXITED_ERROR = "Premiere stopped with an error (code {code})."


def result_for(launch: LaunchResult, config_path: str) -> ActionResult:
    """Map the launch evidence to an outcome (FR-PR-07, FR-PR-08)."""
    kind = launch.kind
    if kind is LaunchKind.NOT_CONFIGURED:
        return refused(NOT_CONFIGURED.format(path=config_path))
    if kind in (LaunchKind.INVALID_CONFIG, LaunchKind.START_FAILED):
        problem = launch.problem[:1].upper() + launch.problem[1:]
        return refused(NOT_USABLE.format(problem=problem, path=config_path))
    if kind in (LaunchKind.RUNNING, LaunchKind.EXITED_OK):
        return completed(STARTED_WITH_PROJECT if launch.with_project else STARTED_ALONE)
    return ActionResult(ActionOutcome.FAILED, EXITED_ERROR.format(code=launch.exit_code), PartialChanges.NO)


class PremiereExecutor:
    """The executor for Premiere: start it with the one configured project."""

    def __init__(self, launcher: PremiereLauncher | None = None) -> None:
        """Use ``launcher`` (default: the per-user configuration); construction performs no I/O."""
        self._launcher = launcher if launcher is not None else PremiereLauncher()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Premiere", contract_version=CONTRACT_VERSION,
                                action_timeout=CHECK_SECONDS)

    @property
    def capabilities(self) -> frozenset[str]:
        return CAPABILITIES

    def execute(self, action: Action) -> ActionResult:
        """Start Premiere on the mission worker and report what was observed (OPEN only)."""
        if action.action not in CAPABILITIES:
            return refused(not_capable_message(ENGINE, action.action))
        return result_for(self._launcher.launch(), str(self._launcher.config_path))

    def shutdown(self) -> None:
        """Nothing to stop: Premiere runs on its own and is never closed by KYRON (ADR-011 D10; FR-PR-10)."""
