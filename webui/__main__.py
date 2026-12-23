"""``python -m webui``: start the KYRON Web core, report it, and stop again (M1 step 3).

It ends by itself, because there is nothing to serve yet. Staying open and the controlled stop belong to
M1 step 4. KYRON Desktop's ``main.py`` is separate.
"""

from __future__ import annotations

import sys

from webui.startup import ExitCode, StartupError, start


def main() -> int:
    """Start, report and stop; return the exit code."""
    try:
        core = start()
    except StartupError as error:
        print(error, file=sys.stderr)
        return int(error.code)
    try:
        print("KYRON Web core started. EREN is ready.")
    finally:
        core.stop()
    print("KYRON Web core stopped. Staying open comes with the next step.")
    return int(ExitCode.OK)


if __name__ == "__main__":
    sys.exit(main())
