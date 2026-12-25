"""KYRON Web V1, M3: the permission scripts and the start check agree, on one disposable folder below C:\\.

The complete tests of the scripts (their own kit) are kept outside the repository. Nothing here opens a real folder of KYRON.
"""

from __future__ import annotations

import re
import secrets
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from shared.configuration import folder_permissions as fp
from shared.configuration.original_guard import PathIsolationError

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "permissions"


def script(name: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / name),
                           *arguments], capture_output=True, text=True, timeout=100)


def effective(folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(TOOLS / "effective_access.py"), str(folder)], capture_output=True,
                          text=True, timeout=60)


@pytest.fixture
def folder() -> Iterator[Path]:
    root = Path(rf"C:\ACL_TEST_DISPOSABLE_{secrets.token_hex(4)}")
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "one.txt").write_text("invented")
    yield root
    shutil.rmtree(root)


def rules_of(folder: Path) -> list[str]:
    return [subprocess.run(["icacls", str(p)], capture_output=True, text=True).stdout for p in (folder, *folder.rglob("*"))]


def test_protecting_a_folder_satisfies_the_start_check_and_can_be_undone(folder, tmp_path):
    records, reference = tmp_path / "records", tmp_path / "reference"
    fp.make_private_folder(records)
    fp.make_private_folder(reference)
    before = rules_of(folder)
    with pytest.raises(PathIsolationError, match="Other accounts"):
        fp.check_private(folder)
    assert effective(folder).returncode == 1

    result = script("Protect-Folder.ps1", str(folder), str(records), str(reference))
    assert result.returncode == 0 and "PROTECTED AND CONFIRMED" in result.stdout, result.stdout
    fp.check_private(folder)
    (folder / "sub" / "new.txt").write_text("invented")
    fp.check_private(folder)  # new files follow the folder
    seen = effective(folder)
    assert seen.returncode == 0 and "AS INTENDED" in seen.stdout, seen.stdout + seen.stderr
    (folder / "sub" / "new.txt").unlink()

    record = next(records.glob("*.record"))
    result = script("Restore-Folder.ps1", "-Record", str(record), "-ReferenceFolder", str(reference))
    assert result.returncode == 0 and "RESTORED EXACTLY" in result.stdout, result.stdout
    assert rules_of(folder) == before
    with pytest.raises(PathIsolationError):
        fp.check_private(folder)


def test_only_disposable_folders_and_kyron_webs_own_folder_are_accepted():
    line = next(s for s in (TOOLS / "AclCommon.ps1").read_text("utf-8").splitlines() if s.startswith("$AllowedTarget"))
    pattern = re.fullmatch(r"\$AllowedTarget = '(.*)'", line)[1].replace(r"\z", r"\Z")
    assert re.search(pattern, r"C:\KYRON_WEB")
    for other in (r"C:\KYRON_WEB\app", r"C:\KYRON_WEB2", r"C:\Dev\KYRON_UNIFIED", "E:\\", r"C:\Windows", "C:\\KYRON_WEB\n"):
        assert not re.search(pattern, other)
