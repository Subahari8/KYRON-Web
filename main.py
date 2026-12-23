"""
====================================================
KYRON
Application Entry Point

Developer : Hari & Maki
Python    : 3.12.10
====================================================

Contract MP-1 to MP-4 (RT-001 FR-021): create the QApplication,
ApplicationContext and StartupManager in that order; run the event loop on
success and return its exit code; return 1 on a startup error (NA-9); always
run the ShutdownManager through ApplicationContext in ``finally``.

MP-1 clarification (M14 / SY-003): the one-instance check runs between
QApplication and ApplicationContext. If KYRON is already running, it is asked
to show its window and nothing is composed here.
"""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from desktop.system.application_context import ApplicationContext
from desktop.system.single_instance import SingleInstance
from desktop.system.startup_manager import ApplicationStartupError, StartupManager
from desktop.system.tray import tell_user

NO_ANSWER = "KYRON is already running but does not answer. Please wait a moment and try again."
EXPERIMENTAL_COPY = (
    "This is the experimental copy of KYRON, so main.py does not start it: it would use the original KYRON's "
    "data. Start the original from its own folder."
)
NO_LOCK = "KYRON could not check whether it is already running, so it was not started."


def main(argv: list[str] | None = None) -> int:
    """Run KYRON and return the process exit code."""
    arguments = sys.argv if argv is None else argv
    app = QApplication(arguments)
    instance = SingleInstance()
    try:
        if not instance.acquire():
            if instance.ask_running_to_show():
                return 0
            tell_user(NO_ANSWER)
            return 1
    except OSError:
        tell_user(NO_LOCK)
        return 1
    try:
        return _run(app, instance)
    finally:
        instance.release()


def _run(app: QApplication, instance: SingleInstance) -> int:
    """Compose and run KYRON (MP-1 to MP-4)."""
    context = ApplicationContext(app)
    try:
        startup = StartupManager(context)
        try:
            startup.start()
        except ApplicationStartupError:
            return 1
        instance.serve(lambda: startup.show_window())
        startup.show_briefing()  # SY-004: every start is reported; EREN briefs once a day
        return app.exec()
    finally:
        context.shutdown_manager.shutdown()


if __name__ == "__main__":
    sys.exit(EXPERIMENTAL_COPY)  # printed to stderr, exit code 1 (KYRON Web Experimental, Phase 1)
