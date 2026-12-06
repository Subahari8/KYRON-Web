"""
Shared QApplication setup for UI tests.
"""

import os
import sys

from PyQt6.QtWidgets import QApplication


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def get_application() -> QApplication:
    """
    Return the active QApplication or create one for tests.
    """

    app = QApplication.instance()

    if app is None:
        app = QApplication(sys.argv)

    return app


APPLICATION = get_application()
