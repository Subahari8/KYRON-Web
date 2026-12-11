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
"""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from desktop.system.application_context import ApplicationContext
from desktop.system.startup_manager import ApplicationStartupError, StartupManager


def main(argv: list[str] | None = None) -> int:
    """Run KYRON and return the process exit code."""
    app = QApplication(sys.argv if argv is None else argv)
    context = ApplicationContext(app)
    try:
        startup = StartupManager(context)
        try:
            startup.start()
        except ApplicationStartupError:
            return 1
        return app.exec()
    finally:
        context.shutdown_manager.shutdown()


if __name__ == "__main__":
    sys.exit(main())
