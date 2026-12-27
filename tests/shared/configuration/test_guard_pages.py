"""Web SY-2, SY-3: with the real guard on, six fixed pages of Windows' settings may be opened, and nothing like them (the Owner's finding of 2026-12-27)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from integrations.windows import computer, details
from shared.configuration.original_guard import WINDOWS_PAGES

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = r"""
import sys
from shared.configuration.original_guard import ORIGINAL_REPOSITORY, WINDOWS_PAGES, PathIsolationError, install_original_guard
install_original_guard()
for page in WINDOWS_PAGES:
    sys.audit("os.startfile", page, "open")  # what Python announces before it opens something
for other in ("ms-settings:privacy", "MS-SETTINGS:startupapps", "ms-settings:startupapps ", "ms-settings:display", "https://example.org", "shell:startup", str(ORIGINAL_REPOSITORY / "main.py")):
    try:
        sys.audit("os.startfile", other, "open")
    except PathIsolationError:
        continue
    raise SystemExit("allowed: " + other)
import os
for tool in ("control.exe", "Taskmgr.exe", "devmgmt.msc", "rstrui.exe", r"WindowsPowerShell\v1.0\powershell.exe"):  # real files of Windows pass as they are
    sys.audit("os.startfile", os.path.join(os.environ["SystemRoot"], "System32", tool), "open")
for event in ("open", "os.remove", "os.listdir"):  # only opening, nothing else
    try:
        sys.audit(event, "ms-settings:startupapps", None, None)
    except PathIsolationError:
        continue
    raise SystemExit("allowed for " + event)
print("OK")
"""


def test_exactly_the_fixed_pages_pass_the_real_guard() -> None:
    result = subprocess.run([sys.executable, "-B", "-c", SCRIPT], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0 and result.stdout.strip() == "OK", result.stdout + result.stderr


def test_these_are_the_pages_that_are_opened() -> None:
    assert {*computer.PAGES.values(), *details.PAGES.values()} == WINDOWS_PAGES
